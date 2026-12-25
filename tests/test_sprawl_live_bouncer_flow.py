"""A bouncer flow claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_bouncer_flow as flow  # noqa: E402
import sprawl_live_bouncer_flow as live  # noqa: E402


class _Text(str):
    pass


class _Tuple(tuple):
    pass


_STEPS = (
    "sandbox",
    "host.get_context",
    "host.get_permissions",
    "state.sqlite",
    "room.on_join_request",
    "signal.event",
    "evaluate",
    "host_action",
    "admission_log",
    "event.ack",
)
_TEXT = "\n".join(_STEPS)
_TAIL = _STEPS + ("room.on_join",)


def _row(
    *,
    action_id: str = "room.allow_join",
    confirmation: str = "",
) -> tuple[object, ...]:
    return (
        "bouncer_flow",
        action_id,
        confirmation,
        _TEXT,
        0,
        0,
        1,
        1,
    )


ALLOW = _row()
DENY = _row(action_id="room.deny_join")
TAIL = _row(confirmation="room.on_join")
DENY_TAIL = _row(action_id="room.deny_join", confirmation="room.on_join")

_COLUMNS = """
    kind, action_id, confirmation, steps, executed,
    confirmation_delivered, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "steps": _STEPS,
        "action_id": "room.allow_join",
    }
    fields.update(overrides)
    return live.store_bouncer_flow(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_bouncer_flow'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_bouncer_flow
            ORDER BY action_id, confirmation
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
    original = live.check_bouncer_flow

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_bouncer_flow = wrapped
    try:
        with pytest.raises(flow.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_bouncer_flow = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_bouncer_flow

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_bouncer_flow = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_bouncer_flow = original


def test_the_path_does_not_run() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "bouncer_flow"
    assert created["action_id"] == "room.allow_join"
    assert created["confirmation"] == ""
    assert created["steps"] == _STEPS
    assert created["executed"] is False
    assert created["confirmation_delivered"] is False
    assert created["joins"] is False
    assert created["stored"] is False
    assert _rows(conn) == [ALLOW]
    names = [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_bouncer_flow)")
    ]
    assert "joins" not in names
    assert "holds_sol" not in names
    assert "balance" not in names
    assert "fee" not in names
    assert "\n".join(created["steps"]).count("\n") == 9


def test_deny_and_a_confirmation_tail_are_other_rows() -> None:
    conn = _private()
    _save(conn)
    _save(conn, action_id="room.deny_join")
    tailed = _save(conn, steps=_TAIL, confirmation=True)
    assert tailed["confirmation"] == "room.on_join"
    assert tailed["steps"] == _STEPS
    assert tailed["confirmation_delivered"] is False
    assert tailed["executed"] is False
    denied = _save(
        conn,
        steps=_TAIL,
        action_id="room.deny_join",
        confirmation=True,
    )
    assert denied["action_id"] == "room.deny_join"
    assert denied["confirmation"] == "room.on_join"
    assert denied["joins"] is False
    assert _rows(conn) == [ALLOW, TAIL, DENY, DENY_TAIL]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"steps": _STEPS[:-1]}, "step_skipped"),
        ({"steps": _STEPS[1:] + _STEPS[:1]}, "step_order"),
        ({"steps": _TAIL}, "confirmation_order"),
        ({"steps": _STEPS, "confirmation": True}, "confirmation_order"),
        ({"steps": ("room.on_join",) + _STEPS, "confirmation": True}, "confirmation_order"),
        ({"delivered": True}, "unsupported_signal"),
        ({"steps": _STEPS + ("inspect.get",)}, "unsupported_op"),
        ({"steps": _STEPS + ("flow-step-secret",)}, "bad_step"),
        ({"steps": ()}, "bad_steps"),
        ({"action_id": "flow-action-secret"}, "bad_action"),
        ({"action_id": ""}, "bad_action"),
        ({"executes": True}, "does_not_run"),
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
    assert "flow-action-secret" not in repr(_rows(conn))
    assert "flow-step-secret" not in repr(_rows(conn))


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    _with(conn, drop)
    assert _rows(conn) == [ALLOW]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    _with(conn, drop)
    assert _rows(conn) == [ALLOW]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    _with(conn, drop)
    assert _rows(conn) == [ALLOW]


def test_a_missing_steps_still_records_the_ten() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["steps"]

    created = _with(conn, drop)
    assert "steps" not in created
    assert _rows(conn) == [ALLOW]


def test_a_missing_executed_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["executed"]

    created = _with(conn, drop)
    assert "executed" not in created
    assert _rows(conn) == [ALLOW]


def test_a_missing_confirmation_delivered_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["confirmation_delivered"]

    _with(conn, drop)
    assert _rows(conn) == [ALLOW]


def test_a_missing_joins_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["joins"]

    created = _with(conn, drop)
    assert "joins" not in created
    assert _rows(conn) == [ALLOW]
    assert "joins" not in repr(_rows(conn))


def test_a_missing_action_is_history_rewrite() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["action_id"]

    _mutate(conn, drop)
    assert _tables(conn) == []


def test_a_missing_confirmation_is_history_rewrite() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["confirmation"]

    _mutate(conn, drop)
    assert _tables(conn) == []


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "bouncer_storage"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("bouncer_flow")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_string_subclass_action_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["action_id"] = _Text("room.allow_join")

    _mutate(conn, named)

    def empty(result: dict[str, object]) -> None:
        result["action_id"] = ""

    _mutate(conn, empty)
    assert _tables(conn) == []


def test_a_bad_confirmation_on_the_return_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["confirmation"] = "because"

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["confirmation"] = None

    _mutate(conn, counted)

    def marked(result: dict[str, object]) -> None:
        result["confirmation"] = _Text("room.on_join")

    _mutate(conn, marked)
    assert _tables(conn) == []


def test_a_true_executed_bit_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["executed"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["executed"] = 0

    _mutate(conn, counted)

    def delivered(result: dict[str, object]) -> None:
        result["confirmation_delivered"] = True

    _mutate(conn, delivered)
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


def test_a_list_of_steps_is_history_rewrite() -> None:
    conn = _private()

    def listed(result: dict[str, object]) -> None:
        result["steps"] = list(result["steps"])

    _mutate(conn, listed)

    def subclass(result: dict[str, object]) -> None:
        result["steps"] = _Tuple(result["steps"])

    _mutate(conn, subclass)

    def marked(result: dict[str, object]) -> None:
        result["steps"] = (_Text("sandbox"),) + result["steps"][1:]

    _mutate(conn, marked)

    def shorter(result: dict[str, object]) -> None:
        result["steps"] = result["steps"][:-1]

    _mutate(conn, shorter)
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
    assert _rows(conn) == [ALLOW]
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
    assert _rows(conn) == [ALLOW]
    assert "stores" not in repr(_rows(conn))


def _plant(conn: sqlite3.Connection, planted: list[object]) -> str:
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_bouncer_flow ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_steps_for_the_same_pair_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ALLOW)
    planted[3] = "other"
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_executed_bit_for_the_same_pair_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ALLOW)
    planted[4] = 1
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before


def test_a_different_delivery_bit_for_the_same_pair_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ALLOW)
    planted[5] = 1
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before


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
    _save(conn, steps=_TAIL, confirmation=True)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn, steps=_TAIL, confirmation=True)
    assert again["stored"] is False
    assert again["executed"] is False
    assert again["confirmation"] == "room.on_join"
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [TAIL]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_bouncer_flow SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_bouncer_flow")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
