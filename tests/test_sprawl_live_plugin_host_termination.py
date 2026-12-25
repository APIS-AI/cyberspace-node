"""A plugin subscription termination is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_host_termination as live  # noqa: E402
import sprawl_plugin_host_events as host_events  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    subscription_id: str = "sub-1",
    reason: str = "permission_removed",
    reason_listed: int = 1,
) -> tuple[object, ...]:
    return (
        "plugin_host_event",
        "plugin.on_subscription_terminated",
        subscription_id,
        reason,
        reason_listed,
        1,
        0,
        0,
        0,
        1,
        1,
    )


ENDED = _row()
SIGNAL = _row(reason="signal_unavailable")
TARGET = _row(reason="target_inaccessible")
POLICY = _row(reason="policy_change")
OTHER = _row(reason="host_left", reason_listed=0)
PADDED_SUB = _row(subscription_id=" sub-1 ")
PADDED_REASON = _row(reason=" policy_change ", reason_listed=0)
QUIET = _row(subscription_id="sub-quiet", reason="left", reason_listed=0)
SECOND = _row(subscription_id="sub-2")

_COLUMNS = """
    kind, event_kind, subscription_id, reason, reason_listed, reasons_open,
    signal_required, valid, emitted, accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-host-termination-")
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
        "subscription_id": "sub-1",
        "reason": "permission_removed",
    }
    fields.update(overrides)
    return fields


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_on_subscription_terminated(
        conn,
        **_named(**overrides),
    )


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_host_termination
            ORDER BY subscription_id, reason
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
    subscription_id: str = "sub-1",
    reason: str = "permission_removed",
    reason_listed: bool = True,
) -> None:
    assert result["kind"] == "plugin_host_event"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert "closed" not in result
    assert "stays_valid" not in result
    assert "emits" not in result
    assert "stores" not in result
    assert result["joins"] is False
    assert result["emitted"] is False
    assert result["reasons_open"] is True
    assert result["signal_required"] is False
    assert result["valid"] is False
    assert result["reason_listed"] is reason_listed
    assert result["event_kind"] == "plugin.on_subscription_terminated"
    assert type(result["event_kind"]) is str
    assert result["subscription_id"] == subscription_id
    assert type(result["subscription_id"]) is str
    assert result["reason"] == reason
    assert type(result["reason"]) is str
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "terminate-secret" not in repr(result)


def _stays_off(dumped: str) -> None:
    assert "terminate-secret" not in dumped
    assert "closed" not in dumped
    assert "stays_valid" not in dumped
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
    original = live.check_plugin_on_subscription_terminated

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_on_subscription_terminated = wrapped
    try:
        return save(conn)
    finally:
        live.check_plugin_on_subscription_terminated = original


def _mutate(conn: sqlite3.Connection, change, save=_save) -> None:
    original = live.check_plugin_on_subscription_terminated

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_on_subscription_terminated = wrapped
    try:
        try:
            save(conn)
        except host_events.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_on_subscription_terminated = original


def test_a_termination_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(conn)
    _reading(created)
    assert _rows(conn) == [ENDED]
    assert _tables(conn) == ["live_plugin_host_termination"]
    _stays_off(_dump(conn))


def test_the_same_pair_does_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn, closed=False, signal_required=False, stays_valid=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_another_reason_is_another_row() -> None:
    conn = _private()
    _save(conn)
    other = _save(conn, reason="host_left")
    _reading(other, reason="host_left", reason_listed=False)
    assert _rows(conn) == [OTHER, ENDED]


def test_another_subscription_is_another_row() -> None:
    conn = _private()
    _save(conn)
    second = _save(conn, subscription_id="sub-2")
    _reading(second, subscription_id="sub-2")
    assert _rows(conn) == [ENDED, SECOND]


def test_a_listed_reason_records_reason_listed_true() -> None:
    conn = _private()
    _save(conn)
    signal = _save(conn, reason="signal_unavailable")
    target = _save(conn, reason="target_inaccessible")
    policy = _save(conn, reason="policy_change")
    _reading(signal, reason="signal_unavailable")
    _reading(target, reason="target_inaccessible")
    _reading(policy, reason="policy_change")
    assert _rows(conn) == [ENDED, POLICY, SIGNAL, TARGET]


def test_an_unlisted_reason_still_records() -> None:
    conn = _private()
    created = _save(conn, reason="host_left")
    _reading(created, reason="host_left", reason_listed=False)
    assert created["reasons_open"] is True
    assert _rows(conn) == [OTHER]


def test_surrounding_spaces_record_as_that_text() -> None:
    conn = _private()
    padded_sub = _save(conn, subscription_id=" sub-1 ")
    _reading(padded_sub, subscription_id=" sub-1 ")
    padded_reason = _save(conn, reason=" policy_change ")
    _reading(
        padded_reason,
        reason=" policy_change ",
        reason_listed=False,
    )
    assert _rows(conn) == [PADDED_SUB, PADDED_REASON]


def test_the_quiet_defaults_still_record_the_row() -> None:
    conn = _private()
    created = live.store_plugin_on_subscription_terminated(
        conn,
        subscription_id="sub-quiet",
        reason="left",
    )
    _reading(
        created,
        subscription_id="sub-quiet",
        reason="left",
        reason_listed=False,
    )
    assert _rows(conn) == [QUIET]


def test_the_quiet_flags_are_checked_before_the_subscription() -> None:
    conn = _private()
    _refuses(conn, "emits", emits="yes", subscription_id="")
    _refuses(conn, "does_not_emit", emits=True, subscription_id="")
    _refuses(conn, "joins", joins="yes", subscription_id="")
    _refuses(conn, "does_not_join", joins=True, subscription_id="")
    _refuses(conn, "stores", stores="yes", subscription_id="")
    _refuses(conn, "does_not_store", stores=True, subscription_id="")
    _refuses(conn, "holds_sol", holds_sol="yes", subscription_id="")
    _refuses(conn, "holds_sol", holds_sol=True, subscription_id="")
    _refuses(conn, "writes_balance", writes_balance="yes", subscription_id="")
    _refuses(conn, "writes_balance", writes_balance=True, subscription_id="")
    _refuses(conn, "routes_sol", routes_sol="yes", subscription_id="")
    _refuses(conn, "routes_sol", routes_sol=True, subscription_id="")


def test_a_blank_subscription_is_bad_subscription_before_the_reason() -> None:
    conn = _private()
    _refuses(conn, "bad_subscription", subscription_id="", reason="")
    _refuses(conn, "bad_subscription", subscription_id="   ", reason="")
    _refuses(
        conn,
        "bad_subscription",
        subscription_id=_Text("sub-1"),
        reason="",
    )


def test_a_blank_reason_is_bad_reason_before_closed() -> None:
    conn = _private()
    _refuses(conn, "bad_reason", reason="", closed=True)
    _refuses(conn, "bad_reason", reason="   ", closed=True)
    _refuses(conn, "bad_reason", reason=_Text("permission_removed"), closed=True)


def test_closed_is_checked_before_signal_required() -> None:
    conn = _private()
    _refuses(conn, "closed", closed="yes", signal_required=True)
    _refuses(conn, "reasons_closed", closed=True, signal_required=True)


def test_signal_required_is_checked_before_stays_valid() -> None:
    conn = _private()
    _refuses(conn, "signal_required", signal_required="yes", stays_valid=True)
    _refuses(conn, "signal_not_required", signal_required=True, stays_valid=True)


def test_stays_valid_true_is_still_valid() -> None:
    conn = _private()
    _refuses(conn, "stays_valid", stays_valid="yes")
    _refuses(conn, "still_valid", stays_valid=True)


def test_a_missing_kind_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("kind"))
    assert "kind" not in created
    assert _rows(conn) == [ENDED]


def test_a_kind_that_is_not_plugin_host_event_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_host_error"))
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("plugin_host_event")))
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("other")))
    assert _tables(conn) == []


def test_a_missing_event_kind_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("event_kind"))
    assert "event_kind" not in created
    assert _rows(conn) == [ENDED]


def test_a_bad_event_kind_is_history_rewrite() -> None:
    conn = _private()
    _mutate(
        conn,
        lambda result: result.__setitem__("event_kind", "plugin.on_disable"),
    )
    _mutate(
        conn,
        lambda result: result.__setitem__(
            "event_kind",
            _Text("plugin.on_subscription_terminated"),
        ),
    )
    assert _tables(conn) == []


def test_a_bad_subscription_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("subscription_id"))
    _mutate(conn, lambda result: result.__setitem__("subscription_id", ""))
    _mutate(conn, lambda result: result.__setitem__("subscription_id", "   "))
    _mutate(conn, lambda result: result.__setitem__("subscription_id", 1))
    _mutate(
        conn,
        lambda result: result.__setitem__("subscription_id", _Text("sub-1")),
    )
    assert _tables(conn) == []


def test_a_bad_reason_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("reason"))
    _mutate(conn, lambda result: result.__setitem__("reason", ""))
    _mutate(conn, lambda result: result.__setitem__("reason", "   "))
    _mutate(conn, lambda result: result.__setitem__("reason", 1))
    _mutate(
        conn,
        lambda result: result.__setitem__("reason", _Text("permission_removed")),
    )
    assert _tables(conn) == []


def test_a_missing_reason_listed_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("reason_listed"))
    _mutate(conn, lambda result: result.__setitem__("reason_listed", 1))
    _mutate(conn, lambda result: result.__setitem__("reason_listed", "yes"))
    _mutate(
        conn,
        lambda result: result.__setitem__("reason_listed", _Text("yes")),
    )
    assert _tables(conn) == []


def test_reason_listed_false_records_as_zero() -> None:
    conn = _private()
    created = _save(conn, reason="host_left")
    _reading(created, reason="host_left", reason_listed=False)
    assert _rows(conn) == [OTHER]


def test_a_missing_reasons_open_records_true() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("reasons_open"))
    assert "reasons_open" not in created
    assert _rows(conn) == [ENDED]


def test_reasons_open_false_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("reasons_open", False))
    _mutate(conn, lambda result: result.__setitem__("reasons_open", 1))
    _mutate(conn, lambda result: result.__setitem__("reasons_open", _Text("yes")))
    assert _tables(conn) == []


def test_a_missing_false_bit_records_zero() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("signal_required")
        result.pop("valid")
        result.pop("emitted")

    created = _with(conn, dropped)
    assert "signal_required" not in created
    assert "valid" not in created
    assert "emitted" not in created
    assert _rows(conn) == [ENDED]


def test_a_true_false_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("signal_required", True))
    _mutate(conn, lambda result: result.__setitem__("valid", True))
    _mutate(conn, lambda result: result.__setitem__("emitted", True))
    _mutate(conn, lambda result: result.__setitem__("emitted", 0))
    _mutate(conn, lambda result: result.__setitem__("valid", _Text("no")))
    assert _tables(conn) == []


def test_a_missing_readable_bit_records_true() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("readable"))
    assert "readable" not in created
    assert _rows(conn) == [ENDED]


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", False))
    _mutate(conn, lambda result: result.__setitem__("readable", 1))
    assert _tables(conn) == []


def test_a_present_accepted_bit_that_is_true_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.__setitem__("accepted", True))
    assert created["accepted"] is True
    assert _rows(conn) == [ENDED]


def test_a_false_accepted_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    _mutate(conn, lambda result: result.__setitem__("accepted", 1))
    assert _tables(conn) == []


def test_a_stored_bit_that_is_true_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("stored", True))
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("terminate-secret")

    created = _with(conn, named)
    assert created["stored"] == "terminate-secret"
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("joins", True))
    _mutate(conn, lambda result: result.__setitem__("closed", True))
    _mutate(conn, lambda result: result.__setitem__("stays_valid", True))
    _mutate(conn, lambda result: result.__setitem__("stores", True))
    _mutate(conn, lambda result: result.__setitem__("holds_sol", _Text("no")))
    _mutate(conn, lambda result: result.__setitem__("fee", _Text("terminate-secret")))
    _mutate(conn, lambda result: result.__setitem__("balance", True))
    _mutate(conn, lambda result: result.__setitem__("internal_economy", True))
    _mutate(conn, lambda result: result.__setitem__("plugin_object_semantics", True))
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["closed"] = False
        result["stays_valid"] = False
        result["emits"] = False
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False

    created = _with(conn, marked)
    assert created["closed"] is False
    assert created["fee"] is False
    assert created["kind"] == "plugin_host_event"
    assert _rows(conn) == [ENDED]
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
    assert _rows(conn) == [ENDED]


def test_a_planted_reason_listed_bit_that_differs_leaves_the_row() -> None:
    conn = _private()
    planted = list(ENDED)
    planted[4] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_host_termination ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_planted_reasons_open_bit_that_differs_leaves_the_row() -> None:
    conn = _private()
    planted = list(ENDED)
    planted[5] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_host_termination ({_COLUMNS})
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
        INSERT INTO live_plugin_host_termination ({_COLUMNS})
        VALUES ({', '.join('?' for _ in ENDED)})
        """,
        ENDED,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn, closed=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_host_termination SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_host_termination")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before


def test_positional_arguments_are_refused() -> None:
    conn = _private()
    try:
        live.store_plugin_on_subscription_terminated(
            conn,
            "sub-1",
            "permission_removed",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_revocation_field_is_not_this_store() -> None:
    conn = _private()
    try:
        live.store_plugin_on_subscription_terminated(
            conn,
            subscription_id="sub-1",
            reason="permission_removed",
            permission_id="room.join",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("permission")
    assert _tables(conn) == []
