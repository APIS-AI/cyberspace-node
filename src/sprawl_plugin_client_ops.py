"""Observe which operations the light client answers.

protocol/specs/SPRAWL_PLUGIN_HOST_API_V1.md section 14.1.
host.get_context and host.get_permissions are one-shot and resident.
host.get_context adds host_actions, action_schemas, lifecycle, and
activation_scope. lifecycle is status, execution_mode, and sandbox_status.
sandbox_status is available or unavailable. Publishing the schema does
not grant the action. The capability list names plugin.call and does not
name signal.unsubscribe, inspect.get, or host.ready.

signal.subscribe is both sessions. A one-shot accepts only
room.on_join_request. A resident also accepts resident.wake. The scope
compare stays in node/sprawl_plugin_signal_delivery.py.
signal.unsubscribe is resident-only, by subscription_id. A one-shot
session is unsupported_op. The reason stays in
node/sprawl_plugin_unsubscribe.py.
action.execute is both. The row stays in node/sprawl_plugin_action_table.py.
plugin.call is one-shot, for one delegated action. The resident
dispatcher returns unsupported_op. host.delegate and plugin.dispatch
stay in node/sprawl_plugin_delegation.py.
event.ack is both. The event id is the one the host delivered. A
different id is unknown_event. A duplicate stays in
node/sprawl_plugin_event_ack.py.
inspect.get is unsupported_op on both sessions.
host.ready is resident startup and is not one of the seven rows. A
one-shot session is unsupported_op.

This check does not answer the operation, does not join, and keeps no
balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_SESSIONS = frozenset({"one_shot", "resident"})
_JOIN = "room.on_join_request"
_WAKE = "resident.wake"
_LIFECYCLE = ("status", "execution_mode", "sandbox_status")
_SANDBOX = frozenset({"available", "unavailable"})
_CAPABILITIES = (
    "host.get_context",
    "host.get_permissions",
    "signal.subscribe",
    "action.execute",
    "plugin.call",
    "event.ack",
)
_BOTH = frozenset({"one_shot", "resident"})
_OPS = {
    "host.get_context": _BOTH,
    "host.get_permissions": _BOTH,
    "signal.subscribe": _BOTH,
    "signal.unsubscribe": frozenset({"resident"}),
    "action.execute": _BOTH,
    "plugin.call": frozenset({"one_shot"}),
    "event.ack": _BOTH,
    "host.ready": frozenset({"resident"}),
}


def _bool(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(field)
    return value


def _refuse(value: object, field: str, code: str) -> None:
    if _bool(value, field) is True:
        raise ObservationError(code)


def _stray(
    *,
    op: str,
    signal: object,
    subscription_id: object,
    event_id: object,
    delivered_event_id: object,
    delegated: object,
    status: object,
    lifecycle: object,
    capabilities: object,
    adds_host_actions: bool,
    adds_action_schemas: bool,
    adds_activation_scope: bool,
) -> None:
    context = op == "host.get_context"
    if not context and (
        lifecycle is not None
        or capabilities is not None
        or adds_host_actions
        or adds_action_schemas
        or adds_activation_scope
    ):
        raise ObservationError("not_context")
    if op != "signal.subscribe" and signal != "":
        raise ObservationError("not_subscribe")
    if op != "signal.unsubscribe" and subscription_id != "":
        raise ObservationError("not_unsubscribe")
    if op != "event.ack" and (event_id != "" or delivered_event_id != ""):
        raise ObservationError("not_ack")
    if op != "plugin.call" and delegated is not None:
        raise ObservationError("not_plugin_call")
    if op != "host.ready" and status is not None:
        raise ObservationError("not_ready")


def _context(
    *,
    session: str,
    adds_host_actions: bool,
    adds_action_schemas: bool,
    adds_activation_scope: bool,
    lifecycle: object,
    capabilities: object,
) -> dict[str, object]:
    if adds_host_actions is not True:
        raise ObservationError("host_actions_missing")
    if adds_action_schemas is not True:
        raise ObservationError("action_schemas_missing")
    if adds_activation_scope is not True:
        raise ObservationError("activation_scope_missing")
    if type(lifecycle) is not dict or set(lifecycle) != set(_LIFECYCLE):
        raise ObservationError("lifecycle_field")
    status = lifecycle.get("status")
    mode = lifecycle.get("execution_mode")
    sandbox = lifecycle.get("sandbox_status")
    if type(status) is not str or status == "":
        raise ObservationError("bad_status")
    if type(mode) is not str:
        raise ObservationError("bad_mode")
    if type(sandbox) is not str or sandbox not in _SANDBOX:
        raise ObservationError("bad_sandbox")
    if capabilities is not None and tuple(capabilities) != _CAPABILITIES:
        raise ObservationError("capability_list")
    return _result(
        session=session,
        op="host.get_context",
        answered=True,
        in_table=True,
        host_actions=True,
        action_schemas=True,
        activation_scope=True,
        lifecycle=_LIFECYCLE,
        status=status,
        execution_mode=mode,
        sandbox_status=sandbox,
        capabilities=_CAPABILITIES,
    )


def _subscribe(session: str, signal: object) -> dict[str, object]:
    rejected = "resident_signal_rejected" if session == "resident" else "unsupported_signal"
    allowed = {_JOIN, _WAKE} if session == "resident" else {_JOIN}
    if type(signal) is not str or signal not in allowed:
        raise ObservationError(rejected)
    return _result(
        session=session,
        op="signal.subscribe",
        answered=True,
        in_table=True,
        signal=signal,
    )


def _unsubscribe(subscription_id: object) -> dict[str, object]:
    if type(subscription_id) is not str or subscription_id == "":
        raise ObservationError("subscription_id_missing")
    return _result(
        session="resident",
        op="signal.unsubscribe",
        answered=True,
        in_table=True,
        subscription_id=subscription_id,
    )


def _call(delegated: object) -> dict[str, object]:
    if type(delegated) is not bool:
        raise ObservationError("delegated")
    if delegated is not True:
        raise ObservationError("not_one_action")
    return _result(
        session="one_shot",
        op="plugin.call",
        answered=True,
        in_table=True,
        delegated=True,
    )


def _ack(event_id: object, delivered_event_id: object) -> dict[str, object]:
    if type(event_id) is not str or event_id == "":
        raise ObservationError("event_id_missing")
    if type(delivered_event_id) is not str or delivered_event_id != event_id:
        raise ObservationError("unknown_event")
    return _result(
        session="",
        op="event.ack",
        answered=True,
        in_table=True,
        event_id=event_id,
        delivered=True,
    )


def _ready(status: object) -> dict[str, object]:
    if status is not None and (type(status) is not str or status != "ready"):
        raise ObservationError("request_rejected")
    return _result(
        session="resident",
        op="host.ready",
        answered=True,
        in_table=False,
        status="ready",
    )


def _result(
    *,
    session: str,
    op: str,
    answered: bool,
    in_table: bool,
    **extra: object,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "kind": "plugin_client_op",
        "readable": True,
        "stored": False,
        "answered": answered,
        "grants": False,
        "joins": False,
        "subscribes": False,
        "executes": False,
        "acks": False,
        "session": session,
        "op": op,
        "in_table": in_table,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    payload.update(extra)
    return payload


def check_plugin_client_op(
    *,
    session: str,
    op: str,
    signal: str = "",
    subscription_id: str = "",
    event_id: str = "",
    delivered_event_id: str = "",
    delegated: bool | None = None,
    status: str | None = None,
    lifecycle: dict[str, str] | None = None,
    capabilities: tuple[str, ...] | None = None,
    adds_host_actions: bool = False,
    adds_action_schemas: bool = False,
    adds_activation_scope: bool = False,
    grants: bool = False,
    answers: bool = False,
    subscribes: bool = False,
    executes: bool = False,
    acks: bool = False,
    joins: bool = False,
    stores: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one light-client operation. Nothing is answered."""
    if type(session) is not str or session not in _SESSIONS:
        raise ObservationError("bad_session")
    _refuse(grants, "grants", "does_not_grant")
    _refuse(answers, "answers", "does_not_answer")
    _refuse(subscribes, "subscribes", "does_not_subscribe")
    _refuse(executes, "executes", "does_not_execute")
    _refuse(acks, "acks", "does_not_ack")
    _refuse(joins, "joins", "does_not_join")
    _refuse(stores, "stores", "does_not_store")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    if type(op) is not str or op == "":
        raise ObservationError("not_in_table")
    if op == "inspect.get":
        raise ObservationError("unsupported_op")
    if op not in _OPS:
        raise ObservationError("not_in_table")
    _stray(
        op=op,
        signal=signal,
        subscription_id=subscription_id,
        event_id=event_id,
        delivered_event_id=delivered_event_id,
        delegated=delegated,
        status=status,
        lifecycle=lifecycle,
        capabilities=capabilities,
        adds_host_actions=adds_host_actions,
        adds_action_schemas=adds_action_schemas,
        adds_activation_scope=adds_activation_scope,
    )
    if session not in _OPS[op]:
        raise ObservationError("unsupported_op")
    if op == "host.get_context":
        return _context(
            session=session,
            adds_host_actions=adds_host_actions,
            adds_action_schemas=adds_action_schemas,
            adds_activation_scope=adds_activation_scope,
            lifecycle=lifecycle,
            capabilities=capabilities,
        )
    if op == "host.get_permissions":
        return _result(
            session=session,
            op=op,
            answered=True,
            in_table=True,
        )
    if op == "signal.subscribe":
        return _subscribe(session, signal)
    if op == "signal.unsubscribe":
        return _unsubscribe(subscription_id)
    if op == "action.execute":
        return _result(session=session, op=op, answered=True, in_table=True)
    if op == "plugin.call":
        return _call(delegated)
    if op == "event.ack":
        observed = _ack(event_id, delivered_event_id)
        observed["session"] = session
        return observed
    if op == "host.ready":
        return _ready(status)
    raise ObservationError("not_in_table")
