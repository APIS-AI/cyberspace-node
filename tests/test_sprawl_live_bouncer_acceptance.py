"""A bouncer acceptance claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_bouncer_flow as flow  # noqa: E402
import sprawl_live_bouncer_acceptance as live  # noqa: E402


class _Text(str):
    pass


class _Tuple(tuple):
    pass


_NEXT = ("manifest", "skeleton", "host_tasks")
_TEXT = "\n".join(_NEXT)

ROW = (
    "bouncer_acceptance",
    1,
    0,
    0,
    _TEXT,
    0,
    0,
    0,
    0,
    0,
    1,
    1,
)

_COLUMNS = """
    kind, sufficient, implemented, built, next, hidden_call,
    undocumented_signal, core_database, unsandboxed, side_channel,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_bouncer_acceptance(conn, **overrides)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_bouncer_acceptance'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_bouncer_acceptance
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
    original = live.check_bouncer_acceptance

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_bouncer_acceptance = wrapped
    try:
        with pytest.raises(flow.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_bouncer_acceptance = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_bouncer_acceptance

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_bouncer_acceptance = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_bouncer_acceptance = original


def test_the_bar_is_not_built() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "bouncer_acceptance"
    assert created["sufficient"] is True
    assert created["implemented"] is False
    assert created["built"] is False
    assert created["next"] == _NEXT
    assert created["hidden_call"] is False
    assert created["undocumented_signal"] is False
    assert created["core_database"] is False
    assert created["unsandboxed"] is False
    assert created["side_channel"] is False
    assert created["joins"] is False
    assert created["stored"] is False
    assert "builds" not in created
    assert _rows(conn) == [ROW]
    names = [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_bouncer_acceptance)")
    ]
    assert names == [
        "kind",
        "sufficient",
        "implemented",
        "built",
        "next",
        "hidden_call",
        "undocumented_signal",
        "core_database",
        "unsandboxed",
        "side_channel",
        "accepted",
        "readable",
    ]
    assert "joins" not in names
    assert "builds" not in names
    assert "holds_sol" not in names
    assert "balance" not in names
    assert "fee" not in names
    assert _TEXT.count("\n") == 2
    assert not _TEXT.endswith("\n")
    assert _tables(conn) == ["live_bouncer_acceptance"]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"hidden_call": True}, "hidden_call"),
        ({"undocumented_signal": True}, "undocumented_signal"),
        ({"core_database": True}, "core_database"),
        ({"unsandboxed": True}, "unsandboxed"),
        ({"side_channel": True}, "side_channel"),
        ({"implemented": True}, "not_implemented"),
        ({"builds": True}, "does_not_build"),
        ({"joins": True}, "does_not_join"),
        ({"joins": 1}, "joins"),
        ({"hidden_call": "acceptance-secret"}, "hidden_call"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
    )
    for overrides, code in refusals:
        with pytest.raises(flow.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    assert _tables(conn) == []
    assert "acceptance-secret" not in repr(_rows(conn))


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    _with(conn, drop)
    assert _rows(conn) == [ROW]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    _with(conn, drop)
    assert _rows(conn) == [ROW]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    _with(conn, drop)
    assert _rows(conn) == [ROW]


def test_a_missing_sufficient_still_records_as_true() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["sufficient"]

    created = _with(conn, drop)
    assert "sufficient" not in created
    assert _rows(conn) == [ROW]


def test_a_missing_implemented_and_built_still_record_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["implemented"]
        del result["built"]

    created = _with(conn, drop)
    assert "implemented" not in created
    assert "built" not in created
    assert _rows(conn) == [ROW]


def test_a_missing_next_still_records_the_three() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["next"]

    created = _with(conn, drop)
    assert "next" not in created
    assert _rows(conn) == [ROW]


def test_a_missing_flag_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["hidden_call"]
        del result["undocumented_signal"]
        del result["core_database"]
        del result["unsandboxed"]
        del result["side_channel"]

    created = _with(conn, drop)
    assert "hidden_call" not in created
    assert "side_channel" not in created
    assert _rows(conn) == [ROW]


def test_a_missing_joins_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["joins"]

    created = _with(conn, drop)
    assert "joins" not in created
    assert _rows(conn) == [ROW]
    assert "joins" not in repr(_rows(conn))


def test_a_non_bool_joins_the_check_accepts_still_records() -> None:
    conn = _private()
    original = live.check_bouncer_acceptance

    def wrapped(**kwargs: object) -> dict[str, object]:
        fields = dict(kwargs)
        fields["joins"] = False
        return original(**fields)

    live.check_bouncer_acceptance = wrapped
    try:
        created = _save(conn, joins=1)
    finally:
        live.check_bouncer_acceptance = original
    assert created["joins"] is False
    assert _rows(conn) == [ROW]
    assert "joins" not in repr(_rows(conn))


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "bouncer_lifecycle"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("bouncer_acceptance")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_sufficient_that_is_not_true_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["sufficient"] = False

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["sufficient"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_true_implemented_or_built_is_history_rewrite() -> None:
    conn = _private()

    def built(result: dict[str, object]) -> None:
        result["implemented"] = True

    _mutate(conn, built)

    def counted(result: dict[str, object]) -> None:
        result["built"] = 0

    _mutate(conn, counted)

    def marked(result: dict[str, object]) -> None:
        result["built"] = True

    _mutate(conn, marked)
    assert _tables(conn) == []


def test_a_bad_next_is_history_rewrite() -> None:
    conn = _private()

    def listed(result: dict[str, object]) -> None:
        result["next"] = list(_NEXT)

    _mutate(conn, listed)

    def subclass(result: dict[str, object]) -> None:
        result["next"] = _Tuple(_NEXT)

    _mutate(conn, subclass)

    def marked(result: dict[str, object]) -> None:
        result["next"] = (_Text("manifest"),) + _NEXT[1:]

    _mutate(conn, marked)

    def shorter(result: dict[str, object]) -> None:
        result["next"] = _NEXT[:-1]

    _mutate(conn, shorter)

    def other(result: dict[str, object]) -> None:
        result["next"] = ("manifest", "skeleton", "acceptance-secret")

    _mutate(conn, other)
    assert _tables(conn) == []
    assert "acceptance-secret" not in repr(_rows(conn))


def test_a_true_flag_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["hidden_call"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["side_channel"] = 0

    _mutate(conn, counted)

    def marked(result: dict[str, object]) -> None:
        result["core_database"] = True

    _mutate(conn, marked)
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


def test_a_planted_builds_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["builds"] = True

    _mutate(conn, named)

    def closed(result: dict[str, object]) -> None:
        result["builds"] = False

    _mutate(conn, closed)

    def heavy(result: dict[str, object]) -> None:
        result["builds"] = "acceptance-secret"

    _mutate(conn, heavy)
    assert _tables(conn) == []
    assert "acceptance-secret" not in repr(_rows(conn))


def test_a_null_builds_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["builds"] = None

    created = _with(conn, named)
    assert created["builds"] is None
    assert _rows(conn) == [ROW]
    names = [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_bouncer_acceptance)")
    ]
    assert "builds" not in names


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
    assert _rows(conn) == [ROW]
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
    assert _rows(conn) == [ROW]
    assert "stores" not in repr(_rows(conn))


def _plant(conn: sqlite3.Connection, planted: list[object]) -> str:
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_bouncer_acceptance ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_row_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ROW)
    planted[1] = 0
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_next_for_the_one_row_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ROW)
    planted[4] = "other"
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_second_row_is_not_keyed() -> None:
    conn = _private()
    _plant(conn, list(ROW))
    conn.execute(
        f"""
        INSERT INTO live_bouncer_acceptance ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        ROW,
    )
    before = "\n".join(conn.iterdump())
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert len(_rows(conn)) == 2


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())

    def named(result: dict[str, object]) -> None:
        result["readable"] = False

    _mutate(conn, named)
    assert "\n".join(conn.iterdump()) == before
    assert len(_rows(conn)) == 1


def test_the_same_claim_does_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["stored"] is False
    assert again["sufficient"] is True
    assert again["implemented"] is False
    assert again["built"] is False
    assert again["next"] == _NEXT
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_bouncer_acceptance SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_bouncer_acceptance")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
