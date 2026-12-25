"""A plugin client operation is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_client_op as live  # noqa: E402
import sprawl_plugin_client_ops as client_ops  # noqa: E402


class _Text(str):
    pass


class _Life(dict):
    pass


_LIFE = "status,execution_mode,sandbox_status"
_CAPS = (
    "host.get_context,host.get_permissions,signal.subscribe,"
    "action.execute,plugin.call,event.ack"
)
_CAPABILITY_NAMES = (
    "host.get_context",
    "host.get_permissions",
    "signal.subscribe",
    "action.execute",
    "plugin.call",
    "event.ack",
)


def _row(
    session: str = "one_shot",
    op: str = "host.get_permissions",
    signal: str = "",
    subscription_id: str = "",
    event_id: str = "",
    status: str = "",
    execution_mode: str = "",
    sandbox_status: str = "",
    *,
    in_table: int = 1,
    answered: int = 1,
    delegated: int = 0,
    delivered: int = 0,
    host_actions: int = 0,
    action_schemas: int = 0,
    activation_scope: int = 0,
    lifecycle: str = "",
    capabilities: str = "",
) -> tuple[object, ...]:
    return (
        "plugin_client_op",
        session,
        op,
        signal,
        subscription_id,
        event_id,
        status,
        execution_mode,
        sandbox_status,
        in_table,
        answered,
        delegated,
        delivered,
        host_actions,
        action_schemas,
        activation_scope,
        lifecycle,
        capabilities,
        1,
        1,
    )


def _context_row(
    session: str = "one_shot",
    status: str = "running",
    execution_mode: str = "sandboxed",
    sandbox_status: str = "available",
) -> tuple[object, ...]:
    return _row(
        session,
        "host.get_context",
        status=status,
        execution_mode=execution_mode,
        sandbox_status=sandbox_status,
        host_actions=1,
        action_schemas=1,
        activation_scope=1,
        lifecycle=_LIFE,
        capabilities=_CAPS,
    )


LINE = _row()
RESIDENT = _row("resident")
CONTEXT = _context_row()
JOIN = _row("one_shot", "signal.subscribe", signal="room.on_join_request")
WAKE = _row("resident", "signal.subscribe", signal="resident.wake")
READY = _row("resident", "host.ready", status="ready", in_table=0)
CALL = _row("one_shot", "plugin.call", delegated=1)
ACK = _row("one_shot", "event.ack", event_id="event-1", delivered=1)

_COLUMNS = """
    kind, session, op, signal, subscription_id, event_id, status,
    execution_mode, sandbox_status, in_table, answered, delegated, delivered,
    host_actions, action_schemas, activation_scope, lifecycle, capabilities,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-client-op-")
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
        "session": "one_shot",
        "op": "host.get_permissions",
    }
    fields.update(overrides)
    return fields


def _context(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "session": "one_shot",
        "op": "host.get_context",
        "adds_host_actions": True,
        "adds_action_schemas": True,
        "adds_activation_scope": True,
        "lifecycle": {
            "status": "running",
            "execution_mode": "sandboxed",
            "sandbox_status": "available",
        },
    }
    fields.update(overrides)
    return fields


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_client_op(conn, **_named(**overrides))


def _save_context(
    conn: sqlite3.Connection,
    **overrides: object,
) -> dict[str, object]:
    return live.store_plugin_client_op(conn, **_context(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_client_op
            ORDER BY session, op, signal, subscription_id, event_id,
                status, execution_mode, sandbox_status
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _save(conn, **overrides)
    except client_ops.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    session: str = "one_shot",
    op: str = "host.get_permissions",
    in_table: bool = True,
) -> None:
    assert result["kind"] == "plugin_client_op"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert result["answered"] is True
    assert result["grants"] is False
    assert result["joins"] is False
    assert result["subscribes"] is False
    assert result["executes"] is False
    assert result["acks"] is False
    assert result["session"] == session
    assert type(result["session"]) is str
    assert result["op"] == op
    assert type(result["op"]) is str
    assert result["in_table"] is in_table
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "client-secret" not in repr(result)


def _stays_off(dumped: str) -> None:
    assert "client-secret" not in dumped
    assert "grants" not in dumped
    assert "joins" not in dumped
    assert "subscribes" not in dumped
    assert "executes" not in dumped
    assert "acks" not in dumped
    assert "answers" not in dumped
    assert "stores" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "stored" not in dumped
    assert "balance" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "fee" not in dumped
    assert "lamport" not in dumped
    assert "solana" not in dumped
    assert "node_id" not in dumped
    assert "user_id" not in dumped
    assert "delivered_event_id" not in dumped
    assert "adds_host_actions" not in dumped
    assert "adds_action_schemas" not in dumped
    assert "adds_activation_scope" not in dumped


def _with(conn: sqlite3.Connection, change, save=_save) -> dict[str, object]:
    original = live.check_plugin_client_op

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_client_op = wrapped
    try:
        return save(conn)
    finally:
        live.check_plugin_client_op = original


def _mutate(conn: sqlite3.Connection, change, save=_save) -> None:
    original = live.check_plugin_client_op

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_client_op = wrapped
    try:
        try:
            save(conn)
        except client_ops.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_client_op = original


def test_a_client_op_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(conn)
    _reading(created)
    assert _rows(conn) == [LINE]
    assert _tables(conn) == ["live_plugin_client_op"]
    _stays_off(_dump(conn))


def test_the_same_operation_does_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(
        conn,
        grants=False,
        answers=False,
        subscribes=False,
        executes=False,
        acks=False,
        joins=False,
        stores=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [LINE]


def test_another_session_is_another_row() -> None:
    conn = _private()
    _save(conn)
    resident = _save(conn, session="resident")
    _reading(resident, session="resident")
    assert _rows(conn) == [LINE, RESIDENT]


def test_a_context_is_stored_with_its_catalogs() -> None:
    conn = _private()
    created = _save_context(conn)
    _reading(created, op="host.get_context")
    assert created["host_actions"] is True
    assert created["action_schemas"] is True
    assert created["activation_scope"] is True
    assert created["lifecycle"] == (
        "status",
        "execution_mode",
        "sandbox_status",
    )
    assert created["status"] == "running"
    assert created["execution_mode"] == "sandboxed"
    assert created["sandbox_status"] == "available"
    assert created["capabilities"] == _CAPABILITY_NAMES
    assert _rows(conn) == [CONTEXT]
    _stays_off(_dump(conn))


def test_a_capability_list_still_records_the_catalog() -> None:
    conn = _private()
    created = _save_context(conn, capabilities=list(_CAPABILITY_NAMES))
    _reading(created, op="host.get_context")
    assert type(created["capabilities"]) is tuple
    omitted = _save_context(conn, capabilities=None)
    assert omitted["capabilities"] == _CAPABILITY_NAMES
    assert _rows(conn) == [CONTEXT]


def test_another_context_subject_is_another_row() -> None:
    conn = _private()
    _save_context(conn)
    empty_mode = _save_context(
        conn,
        lifecycle={
            "status": "running",
            "execution_mode": "",
            "sandbox_status": "available",
        },
    )
    assert empty_mode["execution_mode"] == ""
    spaced = _save_context(
        conn,
        lifecycle={
            "status": " on duty",
            "execution_mode": "sandboxed",
            "sandbox_status": "unavailable",
        },
    )
    assert spaced["status"] == " on duty"
    assert spaced["sandbox_status"] == "unavailable"
    resident = _save_context(
        conn,
        session="resident",
        lifecycle={
            "status": "idle",
            "execution_mode": "",
            "sandbox_status": "unavailable",
        },
    )
    _reading(resident, session="resident", op="host.get_context")
    assert _rows(conn) == [
        _context_row(status=" on duty", sandbox_status="unavailable"),
        _context_row(execution_mode=""),
        CONTEXT,
        _context_row(
            "resident",
            status="idle",
            execution_mode="",
            sandbox_status="unavailable",
        ),
    ]


def test_a_subscribe_signal_is_part_of_the_row() -> None:
    conn = _private()
    one = live.store_plugin_client_op(
        conn,
        session="one_shot",
        op="signal.subscribe",
        signal="room.on_join_request",
    )
    _reading(one, op="signal.subscribe")
    assert one["signal"] == "room.on_join_request"
    resident = live.store_plugin_client_op(
        conn,
        session="resident",
        op="signal.subscribe",
        signal="room.on_join_request",
    )
    wake = live.store_plugin_client_op(
        conn,
        session="resident",
        op="signal.subscribe",
        signal="resident.wake",
    )
    assert wake["signal"] == "resident.wake"
    assert resident["session"] == "resident"
    assert _rows(conn) == [
        JOIN,
        WAKE,
        _row("resident", "signal.subscribe", signal="room.on_join_request"),
    ]


def test_an_unsubscribe_keeps_the_subscription_id() -> None:
    conn = _private()
    created = live.store_plugin_client_op(
        conn,
        session="resident",
        op="signal.unsubscribe",
        subscription_id=" sub ",
    )
    _reading(created, session="resident", op="signal.unsubscribe")
    assert created["subscription_id"] == " sub "
    other = live.store_plugin_client_op(
        conn,
        session="resident",
        op="signal.unsubscribe",
        subscription_id="sub-1",
    )
    assert other["subscription_id"] == "sub-1"
    before = _dump(conn)
    changes = conn.total_changes
    again = live.store_plugin_client_op(
        conn,
        session="resident",
        op="signal.unsubscribe",
        subscription_id="sub-1",
    )
    assert again["subscription_id"] == "sub-1"
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [
        _row("resident", "signal.unsubscribe", subscription_id=" sub "),
        _row("resident", "signal.unsubscribe", subscription_id="sub-1"),
    ]


def test_an_ack_keeps_the_event_id() -> None:
    conn = _private()
    created = live.store_plugin_client_op(
        conn,
        session="one_shot",
        op="event.ack",
        event_id="event-1",
        delivered_event_id="event-1",
    )
    _reading(created, op="event.ack")
    assert created["event_id"] == "event-1"
    assert created["delivered"] is True
    assert "delivered_event_id" not in created
    resident = live.store_plugin_client_op(
        conn,
        session="resident",
        op="event.ack",
        event_id="event-1",
        delivered_event_id="event-1",
    )
    spaced = live.store_plugin_client_op(
        conn,
        session="one_shot",
        op="event.ack",
        event_id=" event ",
        delivered_event_id=" event ",
    )
    assert spaced["event_id"] == " event "
    assert resident["session"] == "resident"
    assert _rows(conn) == [
        _row("one_shot", "event.ack", event_id=" event ", delivered=1),
        ACK,
        _row("resident", "event.ack", event_id="event-1", delivered=1),
    ]
    _stays_off(_dump(conn))


def test_execute_and_plugin_call_are_rows() -> None:
    conn = _private()
    execute = live.store_plugin_client_op(
        conn,
        session="one_shot",
        op="action.execute",
    )
    _reading(execute, op="action.execute")
    called = live.store_plugin_client_op(
        conn,
        session="one_shot",
        op="plugin.call",
        delegated=True,
    )
    _reading(called, op="plugin.call")
    assert called["delegated"] is True
    resident = live.store_plugin_client_op(
        conn,
        session="resident",
        op="action.execute",
    )
    assert resident["session"] == "resident"
    assert _rows(conn) == [
        _row("one_shot", "action.execute"),
        CALL,
        _row("resident", "action.execute"),
    ]


def test_host_ready_is_not_one_of_the_seven_rows() -> None:
    conn = _private()
    created = live.store_plugin_client_op(
        conn,
        session="resident",
        op="host.ready",
    )
    _reading(created, session="resident", op="host.ready", in_table=False)
    assert created["status"] == "ready"
    named = live.store_plugin_client_op(
        conn,
        session="resident",
        op="host.ready",
        status="ready",
    )
    assert named["status"] == "ready"
    assert named["in_table"] is False
    assert _rows(conn) == [READY]


def test_a_bad_call_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "bad_session", session=_Text("one_shot"), grants=True)
    _refuses(conn, "bad_session", session="", grants=True)
    _refuses(conn, "bad_session", session="one_shot ", grants=True)
    _refuses(conn, "bad_session", session=1, op="inspect.get")
    _refuses(conn, "grants", grants="yes", answers=True)
    _refuses(conn, "does_not_grant", grants=True, answers=True, op="inspect.get")
    _refuses(conn, "answers", answers="yes", subscribes=True)
    _refuses(conn, "does_not_answer", answers=True, subscribes=True)
    _refuses(conn, "subscribes", subscribes="yes", executes=True)
    _refuses(conn, "does_not_subscribe", subscribes=True, executes=True)
    _refuses(conn, "executes", executes="yes", acks=True)
    _refuses(conn, "does_not_execute", executes=True, acks=True)
    _refuses(conn, "acks", acks="yes", joins=True)
    _refuses(conn, "does_not_ack", acks=True, joins=True)
    _refuses(conn, "joins", joins="yes", stores=True)
    _refuses(conn, "does_not_join", joins=True, stores=True)
    _refuses(conn, "stores", stores="yes", holds_sol=True)
    _refuses(conn, "does_not_store", stores=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol="yes", writes_balance=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "routes_sol", routes_sol=True, op="inspect.get")
    _refuses(conn, "not_in_table", op="", signal="client-secret")
    _refuses(conn, "not_in_table", op=_Text("host.get_permissions"), signal="x")
    _refuses(conn, "not_in_table", op=_Text("inspect.get"), signal="x")
    _refuses(conn, "not_in_table", op="host.get_permissions ", signal="x")
    _refuses(conn, "not_in_table", op="status.set", signal="x")
    _refuses(conn, "unsupported_op", op="inspect.get", signal="client-secret")
    _refuses(
        conn,
        "unsupported_op",
        session="resident",
        op="inspect.get",
        signal="room.on_join_request",
    )


def test_a_stray_field_is_refused_before_the_later_rule() -> None:
    conn = _private()
    _refuses(
        conn,
        "not_context",
        lifecycle={},
        signal="room.on_join_request",
    )
    _refuses(
        conn,
        "not_context",
        op="signal.subscribe",
        signal="nope",
        adds_host_actions=True,
    )
    _refuses(
        conn,
        "not_subscribe",
        op="host.get_context",
        signal="client-secret",
        subscription_id="sub-1",
    )
    _refuses(
        conn,
        "not_unsubscribe",
        subscription_id="sub-1",
        event_id="event-1",
    )
    _refuses(
        conn,
        "not_ack",
        event_id="event-1",
        delegated=False,
    )
    _refuses(
        conn,
        "not_plugin_call",
        delegated=False,
        status="ready",
    )
    _refuses(
        conn,
        "not_ready",
        session="one_shot",
        op="signal.unsubscribe",
        status="ready",
    )
    _refuses(conn, "unsupported_op", session="one_shot", op="host.ready", status="nope")
    _refuses(
        conn,
        "unsupported_op",
        session="resident",
        op="plugin.call",
        delegated=False,
    )
    _refuses(
        conn,
        "unsupported_op",
        session="one_shot",
        op="signal.unsubscribe",
        subscription_id="",
    )
    _refuses(conn, "unsupported_signal", op="signal.subscribe", signal="resident.wake")
    _refuses(
        conn,
        "unsupported_signal",
        op="signal.subscribe",
        signal=_Text("room.on_join_request"),
    )
    _refuses(
        conn,
        "resident_signal_rejected",
        session="resident",
        op="signal.subscribe",
        signal="nope",
    )
    _refuses(
        conn,
        "subscription_id_missing",
        session="resident",
        op="signal.unsubscribe",
        subscription_id="",
    )
    _refuses(
        conn,
        "subscription_id_missing",
        session="resident",
        op="signal.unsubscribe",
        subscription_id=_Text("sub-1"),
    )
    _refuses(conn, "delegated", op="plugin.call", delegated=None)
    _refuses(conn, "not_one_action", op="plugin.call", delegated=False)
    _refuses(
        conn,
        "event_id_missing",
        op="event.ack",
        event_id="",
        delivered_event_id="event-1",
    )
    _refuses(
        conn,
        "unknown_event",
        op="event.ack",
        event_id="event-1",
        delivered_event_id="other",
    )
    _refuses(
        conn,
        "unknown_event",
        op="event.ack",
        event_id="event-1",
        delivered_event_id=_Text("event-1"),
    )
    _refuses(conn, "request_rejected", session="resident", op="host.ready", status="")
    _refuses(
        conn,
        "request_rejected",
        session="resident",
        op="host.ready",
        status=_Text("ready"),
    )


def test_a_context_field_is_refused_in_order() -> None:
    conn = _private()
    bad_life = {"status": "", "execution_mode": 1, "sandbox_status": "nope"}
    _refuses(
        conn,
        "host_actions_missing",
        **_context(adds_host_actions=False, lifecycle=bad_life),
    )
    _refuses(
        conn,
        "host_actions_missing",
        **_context(adds_host_actions=1, lifecycle=bad_life),
    )
    _refuses(
        conn,
        "action_schemas_missing",
        **_context(adds_action_schemas=False, lifecycle=bad_life),
    )
    _refuses(
        conn,
        "activation_scope_missing",
        **_context(adds_activation_scope=False, lifecycle=bad_life),
    )
    _refuses(conn, "lifecycle_field", **_context(lifecycle=None))
    _refuses(conn, "lifecycle_field", **_context(lifecycle=_Life(bad_life)))
    _refuses(conn, "lifecycle_field", **_context(lifecycle={"status": "running"}))
    _refuses(conn, "bad_status", **_context(lifecycle=bad_life))
    _refuses(
        conn,
        "bad_status",
        **_context(
            lifecycle={
                "status": _Text("running"),
                "execution_mode": 1,
                "sandbox_status": "nope",
            }
        ),
    )
    _refuses(
        conn,
        "bad_mode",
        **_context(
            lifecycle={
                "status": "running",
                "execution_mode": 1,
                "sandbox_status": "nope",
            }
        ),
    )
    _refuses(
        conn,
        "bad_sandbox",
        **_context(
            lifecycle={
                "status": "running",
                "execution_mode": "sandboxed",
                "sandbox_status": _Text("available"),
            }
        ),
    )
    _refuses(
        conn,
        "capability_list",
        **_context(capabilities=("signal.unsubscribe",)),
    )


def test_positional_arguments_are_refused() -> None:
    conn = _private()
    try:
        live.store_plugin_client_op(conn, "one_shot", "host.get_permissions")
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_node_id_is_not_this_store() -> None:
    conn = _private()
    try:
        live.store_plugin_client_op(
            conn,
            session="one_shot",
            op="host.get_permissions",
            node_id="client-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("node_id")
    try:
        live.store_plugin_client_op(
            conn,
            session="one_shot",
            op="host.get_permissions",
            user_id="client-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("user_id")
    try:
        live.store_plugin_client_op(
            conn,
            session="one_shot",
            op="host.get_permissions",
            answered=True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("answered")
    assert _tables(conn) == []


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("accepted", None))
    _reading(created)
    assert "accepted" not in created
    assert _rows(conn) == [LINE]


def test_a_false_accepted_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    _mutate(conn, lambda result: result.__setitem__("accepted", "yes"))
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.__setitem__("stored", _Text("no")))
    assert type(created["stored"]) is _Text
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    created = _with(conn, lambda result: result.__setitem__("stored", _Text("no")))
    assert type(created["stored"]) is _Text
    assert _dump(conn) == before


def test_a_true_stored_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("stored", True))
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("kind"))
    assert "kind" not in created
    assert _rows(conn) == [LINE]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_delegation"))
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("plugin_client_op")))
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("other")))
    assert _tables(conn) == []


def test_a_missing_readable_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("readable"))
    assert "readable" not in created
    assert _rows(conn) == [LINE]


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", False))
    _mutate(conn, lambda result: result.__setitem__("readable", "yes"))
    assert _tables(conn) == []


def test_a_bad_identity_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("session"))
    _mutate(conn, lambda result: result.__setitem__("session", ""))
    _mutate(conn, lambda result: result.__setitem__("session", _Text("one_shot")))
    _mutate(conn, lambda result: result.pop("op"))
    _mutate(conn, lambda result: result.__setitem__("op", "inspect.get"))
    _mutate(conn, lambda result: result.__setitem__("op", _Text("host.get_permissions")))
    _mutate(conn, lambda result: result.__setitem__("signal", "room.on_join_request"))
    _mutate(conn, lambda result: result.__setitem__("delegated", True))
    assert _tables(conn) == []


def test_a_bad_context_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(
        conn,
        lambda result: result.__setitem__("status", ""),
        _save_context,
    )
    _mutate(
        conn,
        lambda result: result.__setitem__("status", _Text("running")),
        _save_context,
    )
    _mutate(conn, lambda result: result.pop("execution_mode"), _save_context)
    _mutate(
        conn,
        lambda result: result.__setitem__("sandbox_status", "ready"),
        _save_context,
    )
    _mutate(
        conn,
        lambda result: result.pop("signal"),
        lambda conn: live.store_plugin_client_op(
            conn,
            session="one_shot",
            op="signal.subscribe",
            signal="room.on_join_request",
        ),
    )
    _mutate(
        conn,
        lambda result: result.__setitem__("status", "nope"),
        lambda conn: live.store_plugin_client_op(
            conn,
            session="resident",
            op="host.ready",
        ),
    )
    _mutate(
        conn,
        lambda result: result.__setitem__("lifecycle", _LIFE),
        _save_context,
    )
    _mutate(
        conn,
        lambda result: result.__setitem__("capabilities", list(_CAPABILITY_NAMES)),
        _save_context,
    )
    _mutate(
        conn,
        lambda result: result.__setitem__(
            "capabilities",
            tuple(_Text(name) for name in _CAPABILITY_NAMES),
        ),
        _save_context,
    )
    assert _tables(conn) == []


def test_a_missing_context_catalog_still_records_the_row() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("lifecycle")
        result.pop("capabilities")
        result.pop("host_actions")
        result.pop("action_schemas")
        result.pop("activation_scope")

    created = _with(conn, dropped, _save_context)
    assert "lifecycle" not in created
    assert "capabilities" not in created
    assert _rows(conn) == [CONTEXT]


def test_a_missing_answered_bit_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("answered"))
    assert "answered" not in created
    assert _rows(conn) == [LINE]


def test_a_false_answered_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("answered", False))
    _mutate(conn, lambda result: result.__setitem__("answered", 1))
    assert _tables(conn) == []


def test_a_missing_in_table_bit_still_records_the_row() -> None:
    conn = _private()
    created = _with(
        conn,
        lambda result: result.pop("in_table"),
        lambda conn: live.store_plugin_client_op(
            conn,
            session="resident",
            op="host.ready",
        ),
    )
    assert "in_table" not in created
    assert _rows(conn) == [READY]


def test_a_wrong_in_table_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("in_table", False))
    _mutate(
        conn,
        lambda result: result.__setitem__("in_table", True),
        lambda conn: live.store_plugin_client_op(
            conn,
            session="resident",
            op="host.ready",
        ),
    )
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_writes_nothing() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("holds_sol", True))
    _mutate(conn, lambda result: result.__setitem__("holds_sol", _Text("no")))
    _mutate(conn, lambda result: result.__setitem__("writes_balance", True))
    _mutate(conn, lambda result: result.__setitem__("routes_sol", True))
    _mutate(conn, lambda result: result.__setitem__("grants", True))
    _mutate(conn, lambda result: result.__setitem__("joins", True))
    _mutate(conn, lambda result: result.__setitem__("subscribes", _Text("no")))
    _mutate(conn, lambda result: result.__setitem__("executes", True))
    _mutate(conn, lambda result: result.__setitem__("acks", True))
    _mutate(conn, lambda result: result.__setitem__("balance", True))
    _mutate(conn, lambda result: result.__setitem__("internal_economy", True))
    _mutate(conn, lambda result: result.__setitem__("plugin_object_semantics", True))
    _mutate(conn, lambda result: result.__setitem__("fee", _Text("client-secret")))
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["grants"] = False
        result["joins"] = False
        result["answers"] = False
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["delivered_event_id"] = "client-secret"
        result["adds_host_actions"] = False

    created = _with(conn, marked)
    assert created["delivered_event_id"] == "client-secret"
    assert created["grants"] is False
    assert _rows(conn) == [LINE]
    _stays_off(_dump(conn))


def test_a_missing_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("holds_sol")
        result.pop("writes_balance")
        result.pop("routes_sol")
        result.pop("stored")
        result.pop("grants")
        result.pop("joins")
        result.pop("subscribes")
        result.pop("executes")
        result.pop("acks")

    created = _with(conn, dropped)
    assert "holds_sol" not in created
    assert "stored" not in created
    assert "grants" not in created
    assert _rows(conn) == [LINE]


def test_a_different_answered_bit_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    _mutate(conn, lambda result: result.__setitem__("answered", False))
    assert _dump(conn) == before
    assert _rows(conn) == [LINE]


def test_a_different_catalog_leaves_the_row() -> None:
    conn = _private()
    planted = list(CONTEXT)
    planted[16] = ""
    planted[17] = ""
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_client_op ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None, _save_context)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    _save(conn, session="resident")
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_client_op SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_client_op")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [LINE, RESIDENT]
    _stays_off(_dump(conn))


def test_ensure_schema_creates_no_other_table() -> None:
    conn = _private()
    live.ensure_schema(conn)
    live.ensure_schema(conn)
    assert _tables(conn) == ["live_plugin_client_op"]
    assert _rows(conn) == []
