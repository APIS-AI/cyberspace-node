"""A bouncer storage claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_bouncer_storage as storage  # noqa: E402
import sprawl_live_bouncer_storage as live  # noqa: E402


class _Text(str):
    pass


class _Tuple(tuple):
    pass


_DIR = "plugins/installed/sprawl.executable_bouncer/data"
_RULES = "room_id\ndefault_mode\ncapacity_limit\nupdated_at"
_ALLOW = "room_id\nidentity_id\nnote\ncreated_at"
_DENYLIST = "room_id\nidentity_id\nreason\ncreated_at"
_LOG = (
    "join_request_id\nroom_id\nidentity_id\ndecision\nreason\n"
    "decided_at\nconfirmed_join_at"
)


def _row(
    *,
    table: str = "room_rules",
    default_mode: str | None = None,
    capacity_limit: int | None = None,
    decision: str | None = None,
    reason: str | None = None,
    columns: str = _RULES,
    capacity_nullable: int = 1,
) -> tuple[object, ...]:
    return (
        "bouncer_storage",
        table,
        default_mode,
        capacity_limit,
        decision,
        reason,
        "sprawl.executable_bouncer",
        "state.sqlite",
        columns,
        capacity_nullable,
        0,
        0,
        0,
        0,
        1,
        1,
    )


RULES = _row()
DENY = _row(default_mode="deny", capacity_limit=4)
ALLOW = _row(default_mode="allow")
ZERO = _row(default_mode="deny", capacity_limit=0)
ALLOWLIST = _row(
    table="identity_allowlist",
    columns=_ALLOW,
    capacity_nullable=0,
)
DENYLIST = _row(
    table="identity_denylist",
    columns=_DENYLIST,
    capacity_nullable=0,
)
QUIET = _row(table="admission_log", columns=_LOG, capacity_nullable=0)
LISTED = _row(
    table="admission_log",
    decision="deny",
    reason="denylist_match",
    columns=_LOG,
    capacity_nullable=0,
)
OPENED = _row(
    table="admission_log",
    decision="allow",
    reason="default_allow",
    columns=_LOG,
    capacity_nullable=0,
)

_COLUMNS = """
    kind, "table", default_mode, capacity_limit, decision, reason,
    plugin_id, file, columns, capacity_nullable, opened, created,
    host_audit, confirmation_delivered, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "table": "room_rules",
        "plugin_id": "sprawl.executable_bouncer",
        "data_dir": _DIR,
    }
    fields.update(overrides)
    return live.store_bouncer_storage(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_bouncer_storage'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_bouncer_storage
            ORDER BY "table", default_mode, capacity_limit, decision, reason
            """
        )
    ]


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[0])
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
    ]


def _mutate(conn: sqlite3.Connection, edit, **overrides: object) -> None:
    original = live.check_bouncer_storage

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_bouncer_storage = wrapped
    try:
        with pytest.raises(storage.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_bouncer_storage = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_bouncer_storage

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_bouncer_storage = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_bouncer_storage = original


def test_room_rules_stay_closed() -> None:
    conn = _private()
    created = _save(conn, default_mode="deny", capacity_limit=4)
    assert created["kind"] == "bouncer_storage"
    assert created["table"] == "room_rules"
    assert created["default_mode"] == "deny"
    assert created["capacity_limit"] == 4
    assert created["opened"] is False
    assert created["created"] is False
    assert created["joins"] is False
    assert created["stored"] is False
    assert created["capacity_nullable"] is True
    assert "data_dir" not in created
    assert _rows(conn) == [DENY]
    names = [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_bouncer_storage)")
    ]
    assert "joins" not in names
    assert "data_dir" not in names
    assert "balance" not in names
    assert "fee" not in names
    assert "room_rules" not in _tables(conn)
    assert "admission_log" not in _tables(conn)


def test_null_mode_and_capacity_are_one_row() -> None:
    conn = _private()
    created = _save(conn)
    assert created["default_mode"] is None
    assert created["capacity_limit"] is None
    again = _save(conn, capacity_limit=None)
    assert again["stored"] is False
    assert _rows(conn) == [RULES]


def test_allow_deny_and_capacity_are_other_rows() -> None:
    conn = _private()
    _save(conn)
    _save(conn, default_mode="deny", capacity_limit=4)
    _save(conn, default_mode="allow")
    _save(conn, default_mode="deny", capacity_limit=0)
    _save(conn, table="identity_allowlist")
    _save(conn, table="identity_denylist")
    _save(conn, table="admission_log")
    _save(
        conn,
        table="admission_log",
        decision="deny",
        reason="denylist_match",
    )
    _save(
        conn,
        table="admission_log",
        decision="allow",
        reason="default_allow",
    )
    assert _rows(conn) == [
        QUIET,
        OPENED,
        LISTED,
        ALLOWLIST,
        DENYLIST,
        RULES,
        ALLOW,
        ZERO,
        DENY,
    ]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"table": "core.users"}, "bad_table"),
        ({"table": ""}, "bad_table"),
        ({"plugin_id": "bouncer-storage-secret"}, "bad_plugin"),
        ({"file_name": "core.sqlite"}, "bad_file"),
        ({"data_dir": "bouncer-dir-secret"}, "bad_dir"),
        ({"data_dir": _DIR + "/../../core"}, "bad_dir"),
        ({"default_mode": "maybe"}, "bad_mode"),
        ({"default_mode": ""}, "bad_mode"),
        ({"capacity_limit": True}, "bad_capacity"),
        ({"capacity_limit": 1.5}, "bad_capacity"),
        (
            {"table": "identity_allowlist", "default_mode": "allow"},
            "not_this_table",
        ),
        (
            {"table": "identity_allowlist", "capacity_limit": None},
            "not_this_table",
        ),
        (
            {"table": "identity_denylist", "decision": "deny"},
            "not_this_table",
        ),
        (
            {
                "table": "admission_log",
                "decision": "allow",
                "reason": "denylist_match",
            },
            "reason_mismatch",
        ),
        ({"host_audit": True}, "not_host_audit"),
        ({"opens": True}, "does_not_open"),
        ({"creates": True}, "does_not_create"),
        ({"confirms_join": True}, "unsupported_signal"),
        ({"joins": True}, "does_not_join"),
        ({"joins": 1}, "joins"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
    )
    for overrides, code in refusals:
        with pytest.raises(storage.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    assert _tables(conn) == []
    assert "bouncer-storage-secret" not in repr(_rows(conn))
    assert "bouncer-dir-secret" not in repr(_rows(conn))


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [RULES]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    _with(conn, drop)
    assert _rows(conn) == [RULES]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    _with(conn, drop)
    assert _rows(conn) == [RULES]


def test_a_missing_plugin_id_still_records_the_claim() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["plugin_id"]

    _with(conn, drop)
    assert _rows(conn) == [RULES]


def test_a_missing_columns_still_records_the_claim() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["columns"]

    _with(conn, drop)
    assert _rows(conn) == [RULES]


def test_a_missing_capacity_nullable_still_records_the_claim() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["capacity_nullable"]

    _with(conn, drop)
    assert _rows(conn) == [RULES]


def test_a_missing_opened_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["opened"]

    _with(conn, drop)
    assert _rows(conn) == [RULES]


def test_a_missing_joins_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["joins"]

    created = _with(conn, drop)
    assert "joins" not in created
    assert _rows(conn) == [RULES]
    assert "joins" not in repr(_rows(conn))


def test_a_null_data_dir_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["data_dir"] = None

    created = _with(conn, named)
    assert created["data_dir"] is None
    assert _rows(conn) == [RULES]
    assert "data_dir" not in repr(_rows(conn))


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "bouncer_contract"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("bouncer_storage")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_string_subclass_table_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["table"] = _Text("room_rules")

    _mutate(conn, named)

    def empty(result: dict[str, object]) -> None:
        result["table"] = ""

    _mutate(conn, empty)
    assert _tables(conn) == []


def test_a_bad_mode_on_the_return_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["default_mode"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["default_mode"] = _Text("allow")

    _mutate(conn, subclass)

    def missing(result: dict[str, object]) -> None:
        del result["default_mode"]

    _mutate(conn, missing)
    assert _tables(conn) == []


def test_a_bool_capacity_on_the_return_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["capacity_limit"] = True

    _mutate(conn, named)

    def fractional(result: dict[str, object]) -> None:
        result["capacity_limit"] = 1.5

    _mutate(conn, fractional)

    def missing(result: dict[str, object]) -> None:
        del result["capacity_limit"]

    _mutate(conn, missing)
    assert _tables(conn) == []


def test_an_empty_decision_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["decision"] = ""

    _mutate(conn, named, table="admission_log")

    def subclass(result: dict[str, object]) -> None:
        result["reason"] = _Text("denylist_match")

    _mutate(conn, subclass, table="admission_log", decision="deny", reason="denylist_match")
    assert _tables(conn) == []


def test_a_true_opened_bit_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["opened"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["created"] = 0

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_joins_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["joins"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["joins"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_planted_data_dir_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["data_dir"] = _DIR

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_list_of_columns_is_history_rewrite() -> None:
    conn = _private()

    def listed(result: dict[str, object]) -> None:
        result["columns"] = list(result["columns"])

    _mutate(conn, listed)

    def subclass(result: dict[str, object]) -> None:
        result["columns"] = _Tuple(result["columns"])

    _mutate(conn, subclass)

    def marked(result: dict[str, object]) -> None:
        result["columns"] = (_Text("room_id"),) + result["columns"][1:]

    _mutate(conn, marked)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = 0

    created = _with(conn, named)
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_true_stored_bit_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["closed"] = False

    created = _with(conn, named)
    assert created["closed"] is False
    assert _rows(conn) == [RULES]
    assert "closed" not in repr(_rows(conn))


def test_a_true_stores_flag_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stores"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_false_stores_flag_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stores"] = False

    created = _with(conn, named)
    assert created["stores"] is False
    assert _rows(conn) == [RULES]
    assert "stores" not in repr(_rows(conn))


def _plant(conn: sqlite3.Connection, planted: list[object]) -> str:
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_bouncer_storage ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_plugin_for_the_same_five_is_history_rewrite() -> None:
    conn = _private()
    planted = list(RULES)
    planted[6] = "other"
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())

    def named(result: dict[str, object]) -> None:
        result["readable"] = False

    _mutate(conn, named)
    assert "\n".join(conn.iterdump()) == before


def test_the_same_five_do_not_write_again() -> None:
    conn = _private()
    _save(conn, default_mode="deny", capacity_limit=4)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn, default_mode="deny", capacity_limit=4)
    assert again["stored"] is False
    assert again["opened"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_bouncer_storage SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_bouncer_storage")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
