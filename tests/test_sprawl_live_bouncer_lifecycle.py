"""A bouncer lifecycle claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_bouncer_flow as flow  # noqa: E402
import sprawl_live_bouncer_lifecycle as live  # noqa: E402


class _Text(str):
    pass


_REVOKED = "plugin.on_permission_revoked"
_TERMINATED = "plugin.on_subscription_terminated"
_DISABLE = "plugin.on_disable"
_WARNING = "plugin.on_sandbox_warning"


def _row(
    event_kind: str,
    resubscribed: int,
    idle: int,
    exited: int,
    reduced: int,
    flushed: int,
    sqlite_closed: int,
) -> tuple[object, ...]:
    return (
        "bouncer_lifecycle",
        event_kind,
        resubscribed,
        idle,
        exited,
        reduced,
        flushed,
        sqlite_closed,
        0,
        0,
        1,
        1,
    )


REVOKED = _row(_REVOKED, 0, 1, 0, 0, 0, 0)
STOPPED = _row(_TERMINATED, 0, 1, 0, 0, 0, 0)
AGAIN = _row(_TERMINATED, 1, 1, 0, 0, 0, 0)
DISABLED = _row(_DISABLE, 0, 0, 1, 0, 1, 1)
WARNED = _row(_WARNING, 0, 0, 0, 1, 0, 0)

_COLUMNS = """
    kind, event_kind, resubscribed, idle, exited, reduced, flushed,
    sqlite_closed, acting, unsandboxed, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {"event_kind": _REVOKED}
    fields.update(overrides)
    return live.store_bouncer_lifecycle(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_bouncer_lifecycle'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_bouncer_lifecycle
            ORDER BY event_kind, resubscribed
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
    original = live.check_bouncer_lifecycle

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_bouncer_lifecycle = wrapped
    try:
        with pytest.raises(flow.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_bouncer_lifecycle = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_bouncer_lifecycle

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_bouncer_lifecycle = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_bouncer_lifecycle = original


def test_a_revoked_permission_is_idle() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "bouncer_lifecycle"
    assert created["event_kind"] == _REVOKED
    assert created["idle"] is True
    assert created["acting"] is False
    assert created["resubscribed"] is False
    assert created["exited"] is False
    assert created["reduced"] is False
    assert created["flushed"] is False
    assert created["sqlite_closed"] is False
    assert created["unsandboxed"] is False
    assert created["joins"] is False
    assert created["stored"] is False
    assert "permission_ready" not in created
    assert _rows(conn) == [REVOKED]
    names = [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_bouncer_lifecycle)")
    ]
    assert names == [
        "kind",
        "event_kind",
        "resubscribed",
        "idle",
        "exited",
        "reduced",
        "flushed",
        "sqlite_closed",
        "acting",
        "unsandboxed",
        "accepted",
        "readable",
    ]
    assert "joins" not in names
    assert "permission_ready" not in names
    assert "holds_sol" not in names
    assert "balance" not in names
    assert "fee" not in names
    assert _tables(conn) == ["live_bouncer_lifecycle"]


def test_the_four_reactions_are_different_rows() -> None:
    conn = _private()
    _save(conn)
    stopped = _save(conn, event_kind=_TERMINATED)
    assert stopped["idle"] is True
    assert stopped["resubscribed"] is False
    again = _save(
        conn,
        event_kind=_TERMINATED,
        resubscribes=True,
        permission_ready=True,
    )
    assert again["resubscribed"] is True
    assert again["idle"] is True
    assert again["exited"] is False
    disabled = _save(
        conn,
        event_kind=_DISABLE,
        flushes=True,
        closes_sqlite=True,
        exits_in_window=True,
    )
    assert disabled["exited"] is True
    assert disabled["flushed"] is True
    assert disabled["sqlite_closed"] is True
    assert disabled["idle"] is False
    assert disabled["resubscribed"] is False
    warned = _save(
        conn,
        event_kind=_WARNING,
        reduces=True,
        finishes_current=True,
    )
    assert warned["reduced"] is True
    assert warned["idle"] is False
    assert warned["exited"] is False
    assert warned["acting"] is False
    assert warned["joins"] is False
    assert _rows(conn) == [DISABLED, REVOKED, WARNED, STOPPED, AGAIN]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"event_kind": "lifecycle-event-secret"}, "bad_event"),
        ({"event_kind": ""}, "bad_event"),
        ({"event_kind": _Text(_REVOKED)}, "bad_event"),
        ({"keeps_acting": True}, "still_acting"),
        ({"resubscribes": True}, "resubscribe"),
        ({"flushes": True}, "not_this_event"),
        ({"permission_ready": True}, "not_this_event"),
        ({"expensive": True}, "not_this_event"),
        (
            {"event_kind": _TERMINATED, "resubscribes": True},
            "resubscribe",
        ),
        ({"event_kind": _DISABLE}, "not_flushed"),
        (
            {"event_kind": _DISABLE, "flushes": True},
            "sqlite_open",
        ),
        (
            {
                "event_kind": _DISABLE,
                "flushes": True,
                "closes_sqlite": True,
            },
            "cleanup_window",
        ),
        (
            {
                "event_kind": _DISABLE,
                "flushes": True,
                "closes_sqlite": True,
                "exits_in_window": True,
                "resubscribes": True,
            },
            "resubscribe",
        ),
        ({"event_kind": _WARNING}, "not_reduced"),
        (
            {"event_kind": _WARNING, "reduces": True},
            "drop_current",
        ),
        (
            {
                "event_kind": _WARNING,
                "reduces": True,
                "finishes_current": True,
                "expensive": True,
            },
            "reduce_work",
        ),
        ({"runs_unsandboxed": True}, "unsandboxed"),
        ({"joins": True}, "does_not_join"),
        ({"joins": 1}, "joins"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
    )
    for overrides, code in refusals:
        with pytest.raises(flow.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    assert _tables(conn) == []
    assert "lifecycle-event-secret" not in repr(_rows(conn))


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    _with(conn, drop)
    assert _rows(conn) == [REVOKED]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    _with(conn, drop)
    assert _rows(conn) == [REVOKED]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    _with(conn, drop)
    assert _rows(conn) == [REVOKED]


def test_a_missing_idle_still_records_as_true() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["idle"]

    created = _with(conn, drop)
    assert "idle" not in created
    assert _rows(conn) == [REVOKED]


def test_a_missing_flushed_on_disable_still_records_as_true() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["flushed"]
        del result["sqlite_closed"]

    created = _with(
        conn,
        drop,
        event_kind=_DISABLE,
        flushes=True,
        closes_sqlite=True,
        exits_in_window=True,
    )
    assert "flushed" not in created
    assert _rows(conn) == [DISABLED]


def test_a_missing_reduced_on_a_warning_still_records_as_true() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["reduced"]

    _with(
        conn,
        drop,
        event_kind=_WARNING,
        reduces=True,
        finishes_current=True,
    )
    assert _rows(conn) == [WARNED]


def test_a_missing_joins_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["joins"]

    created = _with(conn, drop)
    assert "joins" not in created
    assert _rows(conn) == [REVOKED]
    assert "joins" not in repr(_rows(conn))


def test_a_missing_event_is_history_rewrite() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["event_kind"]

    _mutate(conn, drop)
    assert _tables(conn) == []


def test_a_missing_resubscribed_is_history_rewrite() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["resubscribed"]

    _mutate(conn, drop)
    assert _tables(conn) == []


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "bouncer_flow"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("bouncer_lifecycle")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_string_subclass_event_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["event_kind"] = _Text(_REVOKED)

    _mutate(conn, named)

    def empty(result: dict[str, object]) -> None:
        result["event_kind"] = ""

    _mutate(conn, empty)

    def other(result: dict[str, object]) -> None:
        result["event_kind"] = "room.on_join"

    _mutate(conn, other)
    assert _tables(conn) == []


def test_a_resubscribed_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def counted(result: dict[str, object]) -> None:
        result["resubscribed"] = 0

    _mutate(conn, counted)

    def empty(result: dict[str, object]) -> None:
        result["resubscribed"] = None

    _mutate(conn, empty)
    assert _tables(conn) == []


def test_resubscribed_true_on_another_event_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["resubscribed"] = True

    _mutate(conn, named)
    _mutate(
        conn,
        named,
        event_kind=_WARNING,
        reduces=True,
        finishes_current=True,
    )
    _mutate(
        conn,
        named,
        event_kind=_DISABLE,
        flushes=True,
        closes_sqlite=True,
        exits_in_window=True,
    )
    assert _tables(conn) == []


def test_a_different_idle_bit_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["idle"] = False

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["idle"] = 1

    _mutate(conn, counted)

    def reduced(result: dict[str, object]) -> None:
        result["reduced"] = True

    _mutate(conn, reduced)
    assert _tables(conn) == []


def test_a_warning_that_is_not_reduced_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["reduced"] = False

    _mutate(
        conn,
        named,
        event_kind=_WARNING,
        reduces=True,
        finishes_current=True,
    )
    assert _tables(conn) == []


def test_a_disable_that_is_not_flushed_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["flushed"] = False

    _mutate(
        conn,
        named,
        event_kind=_DISABLE,
        flushes=True,
        closes_sqlite=True,
        exits_in_window=True,
    )

    def closed(result: dict[str, object]) -> None:
        result["sqlite_closed"] = 1

    _mutate(
        conn,
        closed,
        event_kind=_DISABLE,
        flushes=True,
        closes_sqlite=True,
        exits_in_window=True,
    )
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


def test_a_planted_permission_ready_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["permission_ready"] = True

    _mutate(conn, named)

    def closed(result: dict[str, object]) -> None:
        result["flushes"] = False

    _mutate(conn, closed)

    def heavy(result: dict[str, object]) -> None:
        result["expensive"] = "lifecycle-event-secret"

    _mutate(conn, heavy)
    assert _tables(conn) == []
    assert "lifecycle-event-secret" not in repr(_rows(conn))


def test_a_null_permission_ready_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["permission_ready"] = None
        result["keeps_acting"] = None
        result["flushes"] = None
        result["closes_sqlite"] = None
        result["exits_in_window"] = None
        result["reduces"] = None
        result["finishes_current"] = None
        result["expensive"] = None
        result["runs_unsandboxed"] = None

    created = _with(conn, named)
    assert created["permission_ready"] is None
    assert _rows(conn) == [REVOKED]
    names = [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_bouncer_lifecycle)")
    ]
    assert "permission_ready" not in names
    assert "flushes" not in names
    assert "expensive" not in names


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
    assert _rows(conn) == [REVOKED]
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
    assert _rows(conn) == [REVOKED]
    assert "stores" not in repr(_rows(conn))


def _plant(conn: sqlite3.Connection, planted: list[object]) -> str:
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_bouncer_lifecycle ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_bit_for_the_same_pair_is_history_rewrite() -> None:
    conn = _private()
    planted = list(REVOKED)
    planted[3] = 0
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


def test_the_same_pair_does_not_write_again() -> None:
    conn = _private()
    _save(
        conn,
        event_kind=_TERMINATED,
        resubscribes=True,
        permission_ready=True,
    )
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(
        conn,
        event_kind=_TERMINATED,
        resubscribes=True,
        permission_ready=True,
    )
    assert again["stored"] is False
    assert again["resubscribed"] is True
    assert again["idle"] is True
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [AGAIN]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_bouncer_lifecycle SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_bouncer_lifecycle")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
