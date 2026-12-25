"""Observe one host-originated signal.event.

protocol/specs/SPRAWL_PLUGIN_HOST_API_V1.md section 9.1.
The host delivers it when a subscribed signal emits a permitted event.
The fields are the subscription, the signal, the scope, and a payload.
The payload stays unread. This check does not deliver the event.
It writes nothing, calls no Solana, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_SIGNALS = frozenset(
    {
        "room.on_join_request",
        "room.on_message",
        "room.on_policy_change",
        "room.on_join",
        "object.on_state_change",
        "object.on_position_change",
        "permission.on_revoked",
        "plugin.on_disable",
        "plugin.on_permission_revoked",
        "plugin.on_subscription_terminated",
        "plugin.on_sandbox_warning",
    }
)
_SCOPE_KEYS = frozenset({"room_id", "object_id", "node_id", "plugin_id"})


def _present_id(value: object, code: str) -> str:
    if type(value) is not str or value == "":
        raise ObservationError(code)
    return value


def _bool(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(field)
    return value


def _require(value: object, field: str, code: str) -> None:
    if _bool(value, field) is not True:
        raise ObservationError(code)


def _refuse(value: object, field: str, code: str) -> None:
    if _bool(value, field) is True:
        raise ObservationError(code)


def _scope(value: object) -> str:
    if type(value) is not dict or len(value) != 1:
        raise ObservationError("bad_scope")
    key, named = next(iter(value.items()))
    if key not in _SCOPE_KEYS or type(named) is not str or named == "":
        raise ObservationError("bad_scope")
    return key


def check_plugin_signal_event(
    *,
    plugin_id: str,
    subscription_id: str,
    signal: str,
    scope: dict[str, str],
    payload: dict[str, object],
    subscribed: bool,
    permitted: bool,
    delivers: bool = False,
    keeps_payload: bool = False,
    joins: bool = False,
    stores: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one signal event. The payload is not kept."""
    plugin = _present_id(plugin_id, "plugin_id_missing")
    subscription = _present_id(subscription_id, "subscription_id_missing")
    if type(signal) is not str or signal not in _SIGNALS:
        raise ObservationError("bad_signal")
    key = _scope(scope)
    if type(payload) is not dict:
        raise ObservationError("bad_payload")
    _require(subscribed, "subscribed", "not_subscribed")
    _require(permitted, "permitted", "not_permitted")
    _refuse(delivers, "delivers", "does_not_deliver")
    _refuse(keeps_payload, "keeps_payload", "does_not_keep")
    _refuse(joins, "joins", "does_not_join")
    _refuse(stores, "stores", "does_not_store")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "plugin_signal_event",
        "readable": True,
        "stored": False,
        "joins": False,
        "delivers": False,
        "payload_kept": False,
        "plugin_id": plugin,
        "subscription_id": subscription,
        "signal": signal,
        "scope_key": key,
        "subscribed": True,
        "permitted": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
