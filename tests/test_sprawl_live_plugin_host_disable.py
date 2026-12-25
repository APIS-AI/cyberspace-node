"""A plugin host disable is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_host_disable as live  # noqa: E402
import sprawl_plugin_host_events as host_events  # noqa: E402


class _Text(str):
    pass


class _Count(int):
    pass


def _row(
    *,
    reason: str = "host_disable",
    deadline_ms: int = 1000,
) -> tuple[object, ...]:
    return (
        "plugin_host_event",
        "plugin.on_disable",
        reason,
        deadline_ms,
        1,
        1,
        1,
        0,
        1,
        1,
    )


DISABLE = _row()
ZERO = _row(deadline_ms=0)
LATER = _row(deadline_ms=2000)
ARCHIVED = _row(reason="room_archived")
SPACED = _row(reason=" host_disable ")
QUIET = _row(reason="maintenance", deadline_ms=50)

_COLUMNS = """
    kind, event_kind, reason, deadline_ms, stops_new_work,
    local_state_closed, may_terminate_after_window, emitted,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-host-disable-")
    return sqlite3.connect(Path(directory) / "live.sqlite")


def _dump(conn: sqlite3.Connection) -> str:
    return "\n".join(conn.iterdump())


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        name
        for (name,) in conn.execute(
            """
            SELECT name FROM sqlite_master
            WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
            ORDER BY name
            """
        )
    ]


def _named(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "reason": "host_disable",
        "deadline_ms": 1000,
    }
    fields.update(overrides)
    return fields


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_on_disable(conn, **_named(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_host_disable
            ORDER BY reason, deadline_ms
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _save(conn, **overrides)
    except host_events.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    reason: str = "host_disable",
    deadline_ms: int = 1000,
) -> None:
    assert result["kind"] == "plugin_host_event"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert "flushes" not in result
    assert "closes" not in result
    assert "terminates_before_window" not in result
    assert "requires_termination" not in result
    assert "emits" not in result
    assert "stores" not in result
    assert result["joins"] is False
    assert result["emitted"] is False
    assert result["stops_new_work"] is True
    assert result["local_state_closed"] is True
    assert result["may_terminate_after_window"] is True
    assert result["event_kind"] == "plugin.on_disable"
    assert type(result["event_kind"]) is str
    assert result["reason"] == reason
    assert type(result["reason"]) is str
    assert result["deadline_ms"] == deadline_ms
    assert type(result["deadline_ms"]) is int
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False


def _stays_off(dumped: str) -> None:
    assert "flushes" not in dumped
    assert "closes" not in dumped
    assert "terminates_before_window" not in dumped
    assert "requires_termination" not in dumped
    assert "emits" not in dumped
    assert "joins" not in dumped
    assert "stores" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "stored" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "fee INTEGER" not in dumped
    assert ", fee " not in dumped


def _with(
    conn: sqlite3.Connection,
    change,
    save=_save,
) -> dict[str, object]:
    original = live.check_plugin_on_disable

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_on_disable = wrapped
    try:
        return save(conn)
    finally:
        live.check_plugin_on_disable = original


def _mutate(conn: sqlite3.Connection, change, save=_save) -> None:
    original = live.check_plugin_on_disable

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_on_disable = wrapped
    try:
        try:
            save(conn)
        except host_events.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_on_disable = original


def test_a_disable_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(conn)
    _reading(created)
    assert _rows(conn) == [DISABLE]
    assert _tables(conn) == ["live_plugin_host_disable"]
    _stays_off(_dump(conn))


def test_a_flush_and_a_close_are_the_same_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    changes = conn.total_changes
    closed = _save(conn, flushes=False, closes=True)
    _reading(closed)
    both = _save(conn, flushes=True, closes=True)
    _reading(both)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _stays_off(_dump(conn))


def test_another_reason_and_another_deadline_are_other_rows() -> None:
    conn = _private()
    _save(conn)
    zero = _save(conn, deadline_ms=0)
    _reading(zero, deadline_ms=0)
    assert zero["may_terminate_after_window"] is True
    later = _save(conn, deadline_ms=2000)
    _reading(later, deadline_ms=2000)
    archived = _save(conn, reason="room_archived")
    _reading(archived, reason="room_archived")
    spaced = _save(conn, reason=" host_disable ")
    _reading(spaced, reason=" host_disable ")
    quiet = live.store_plugin_on_disable(
        conn,
        reason="maintenance",
        deadline_ms=50,
    )
    _reading(quiet, reason="maintenance", deadline_ms=50)
    assert quiet["emitted"] is False
    assert quiet["joins"] is False
    assert _rows(conn) == [SPACED, ZERO, DISABLE, LATER, QUIET, ARCHIVED]
    _stays_off(_dump(conn))


def test_the_quiet_flags_are_checked_before_the_reason() -> None:
    conn = _private()
    _refuses(conn, "emits", emits="yes", reason="")
    _refuses(conn, "does_not_emit", emits=True, reason="")
    _refuses(conn, "joins", joins="yes", reason="")
    _refuses(conn, "does_not_join", joins=True, reason="   ")
    _refuses(conn, "stores", stores="yes", reason="")
    _refuses(conn, "does_not_store", stores=True)
    _refuses(conn, "holds_sol", holds_sol="yes")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance="yes")
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol="yes")
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_blank_reason_is_checked_before_the_deadline() -> None:
    conn = _private()
    _refuses(conn, "bad_reason", reason="", deadline_ms=True)
    _refuses(conn, "bad_reason", reason="   ", deadline_ms=-1)
    _refuses(conn, "bad_reason", reason=None, deadline_ms=0)
    _refuses(conn, "bad_reason", reason=_Text("host_disable"))


def test_a_bad_deadline_is_checked_before_stops_new_work() -> None:
    conn = _private()
    _refuses(conn, "bad_deadline", deadline_ms=True, stops_new_work=False)
    _refuses(conn, "bad_deadline", deadline_ms=False, stops_new_work=False)
    _refuses(conn, "bad_deadline", deadline_ms=-1, stops_new_work=False)
    _refuses(conn, "bad_deadline", deadline_ms=1.5)
    _refuses(conn, "bad_deadline", deadline_ms=_Count(0), stops_new_work=False)
    _refuses(conn, "bad_deadline", deadline_ms="1000")


def test_the_window_claims_are_checked_in_order() -> None:
    conn = _private()
    _refuses(
        conn,
        "stops_new_work",
        stops_new_work="yes",
        flushes=False,
        closes=False,
    )
    _refuses(
        conn,
        "still_working",
        stops_new_work=False,
        flushes=False,
        closes=False,
    )
    _refuses(conn, "flushes", flushes="yes", closes=False)
    _refuses(conn, "closes", closes="yes")
    _refuses(conn, "not_closed", flushes=False, closes=False)
    _refuses(
        conn,
        "terminates_before_window",
        terminates_before_window="yes",
        requires_termination=True,
    )
    _refuses(conn, "early_terminate", terminates_before_window=True)
    _refuses(conn, "requires_termination", requires_termination="yes")
    _refuses(conn, "must_terminate", requires_termination=True)


def test_a_missing_or_blank_reason_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("reason"))
    _mutate(conn, lambda result: result.__setitem__("reason", ""))
    _mutate(conn, lambda result: result.__setitem__("reason", "   "))
    _mutate(conn, lambda result: result.__setitem__("reason", _Text("host_disable")))
    _mutate(conn, lambda result: result.__setitem__("reason", 1))
    assert _tables(conn) == []


def test_a_bad_deadline_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("deadline_ms"))
    _mutate(conn, lambda result: result.__setitem__("deadline_ms", -1))
    _mutate(conn, lambda result: result.__setitem__("deadline_ms", True))
    _mutate(conn, lambda result: result.__setitem__("deadline_ms", False))
    _mutate(conn, lambda result: result.__setitem__("deadline_ms", 1.5))
    _mutate(conn, lambda result: result.__setitem__("deadline_ms", _Count(0)))
    assert _tables(conn) == []


def test_a_bad_event_kind_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(
        conn,
        lambda result: result.__setitem__("event_kind", "plugin.on_permission_revoked"),
    )
    _mutate(
        conn,
        lambda result: result.__setitem__("event_kind", _Text("plugin.on_disable")),
    )
    _mutate(conn, lambda result: result.__setitem__("event_kind", ""))
    assert _tables(conn) == []


def test_a_missing_event_kind_records_plugin_on_disable() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("event_kind"))
    assert "event_kind" not in created
    assert _rows(conn) == [DISABLE]


def test_a_true_bit_that_is_not_true_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("stops_new_work", False))
    _mutate(conn, lambda result: result.__setitem__("stops_new_work", 1))
    _mutate(conn, lambda result: result.__setitem__("stops_new_work", _Text("yes")))
    _mutate(conn, lambda result: result.__setitem__("local_state_closed", False))
    _mutate(
        conn,
        lambda result: result.__setitem__("may_terminate_after_window", "yes"),
    )
    assert _tables(conn) == []


def test_a_false_bit_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("emitted", True))
    _mutate(conn, lambda result: result.__setitem__("emitted", 0))
    _mutate(conn, lambda result: result.__setitem__("emitted", _Text("no")))
    assert _tables(conn) == []


def test_a_missing_bit_records_the_row_default() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("stops_new_work")
        result.pop("local_state_closed")
        result.pop("may_terminate_after_window")
        result.pop("emitted")

    created = _with(conn, dropped)
    assert "stops_new_work" not in created
    assert "local_state_closed" not in created
    assert "may_terminate_after_window" not in created
    assert "emitted" not in created
    assert _rows(conn) == [DISABLE]


def test_a_kind_that_is_not_plugin_host_event_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_signal_event"))
    assert _tables(conn) == []


def test_a_kind_subclass_of_plugin_host_event_is_history_rewrite() -> None:
    conn = _private()
    _mutate(
        conn,
        lambda result: result.__setitem__("kind", _Text("plugin_host_event")),
    )
    assert _tables(conn) == []


def test_a_kind_subclass_of_another_word_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("other")))
    assert _tables(conn) == []


def test_a_missing_kind_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("kind"))
    assert "kind" not in created
    assert _rows(conn) == [DISABLE]


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", False))
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", 1))
    assert _tables(conn) == []


def test_a_missing_readable_bit_records_true() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("readable"))
    assert "readable" not in created
    assert _rows(conn) == [DISABLE]


def test_a_stored_bit_that_is_true_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("stored", True))
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("disable-unstored")

    created = _with(conn, named)
    assert created["stored"] == "disable-unstored"
    assert _tables(conn) == []
    assert "disable-unstored" not in _dump(conn)


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("joins", True))
    _mutate(conn, lambda result: result.__setitem__("joins", _Text("no")))
    _mutate(conn, lambda result: result.__setitem__("flushes", True))
    _mutate(conn, lambda result: result.__setitem__("closes", True))
    _mutate(conn, lambda result: result.__setitem__("emits", True))
    _mutate(conn, lambda result: result.__setitem__("holds_sol", _Text("no")))
    _mutate(conn, lambda result: result.__setitem__("fee", _Text("disable-secret")))
    _mutate(conn, lambda result: result.__setitem__("balance", True))
    _mutate(conn, lambda result: result.__setitem__("internal_economy", True))
    _mutate(conn, lambda result: result.__setitem__("plugin_object_semantics", True))
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["flushes"] = False
        result["closes"] = False
        result["terminates_before_window"] = False
        result["requires_termination"] = False
        result["emits"] = False
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False

    created = _with(conn, marked)
    assert created["flushes"] is False
    assert created["fee"] is False
    assert created["kind"] == "plugin_host_event"
    assert _rows(conn) == [DISABLE]
    _stays_off(_dump(conn))


def test_a_missing_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("joins")
        result.pop("holds_sol")
        result.pop("writes_balance")
        result.pop("routes_sol")
        result.pop("stored")

    created = _with(conn, dropped)
    assert "joins" not in created
    assert "stored" not in created
    assert _rows(conn) == [DISABLE]


def test_a_present_accepted_bit_that_is_true_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.__setitem__("accepted", True))
    assert created["accepted"] is True
    assert _rows(conn) == [DISABLE]


def test_a_false_accepted_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    _mutate(conn, lambda result: result.__setitem__("accepted", 1))
    assert _tables(conn) == []


def test_a_different_emitted_bit_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    _mutate(conn, lambda result: result.__setitem__("emitted", True))
    assert _dump(conn) == before
    assert _rows(conn) == [DISABLE]


def test_a_planted_stops_new_work_bit_that_differs_leaves_the_row() -> None:
    conn = _private()
    planted = list(DISABLE)
    planted[4] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_host_disable ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_planted_emitted_bit_that_differs_leaves_the_row() -> None:
    conn = _private()
    planted = list(DISABLE)
    planted[7] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_host_disable ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_same_planted_key_does_not_write_again() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_host_disable ({_COLUMNS})
        VALUES ({', '.join('?' for _ in DISABLE)})
        """,
        DISABLE,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn, flushes=False, closes=True)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(DISABLE)
    planted[8] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_host_disable ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_host_disable SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_host_disable")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before


def test_positional_arguments_are_refused() -> None:
    conn = _private()
    try:
        live.store_plugin_on_disable(conn, "host_disable", 1000)
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_revocation_field_is_not_this_store() -> None:
    conn = _private()
    try:
        live.store_plugin_on_disable(
            conn,
            reason="host_disable",
            deadline_ms=1000,
            permission_id="room.join",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("permission")
    assert _tables(conn) == []
