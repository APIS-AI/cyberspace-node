"""Observe one signal.subscribe success result.

protocol/specs/SPRAWL_PLUGIN_HOST_API_V1.md section 7.3.
The result names a subscription id, the signal, one scope, and the
delivery. Delivery is buffered and correlated by event_id. A recover
signal is at-least-once. object.on_position_change stays latest, as in
node/sprawl_plugin_signal_subscribe.py. filters may be omitted. A
filter value that is not an object is malformed. The filters are not
applied, and the light client does not read them. The id is not issued
and the signal is not rewritten. This check does not subscribe.
It writes nothing, calls no Solana, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


class _Omit:
    pass


_OMITTED = _Omit()
_LATEST = "object.on_position_change"
_SIGNALS = frozenset({
    "room.on_join_request",
    "room.on_message",
    "room.on_policy_change",
    "room.on_join",
    "object.on_state_change",
    _LATEST,
    "permission.on_revoked",
    "plugin.on_disable",
    "plugin.on_permission_revoked",
    "plugin.on_subscription_terminated",
    "plugin.on_sandbox_warning",
})
_SCOPE_KEYS = frozenset({"room_id", "object_id", "node_id", "plugin_id"})


def _present(value: object, code: str) -> str:
    if type(value) is not str or value == "":
        raise ObservationError(code)
    return value


def _refuse(value: object, field: str, code: str) -> None:
    if type(value) is not bool:
        raise ObservationError(field)
    if value is True:
        raise ObservationError(code)


def _scope_key(scope: object) -> str:
    if type(scope) is not dict or len(scope) != 1:
        raise ObservationError("bad_scope")
    key, named = next(iter(scope.items()))
    if key not in _SCOPE_KEYS or type(named) is not str or named == "":
        raise ObservationError("bad_scope")
    return key


def check_plugin_subscribe_result(
    *,
    signal: str,
    scope: dict[str, str],
    subscription_id: str,
    filters: object = _OMITTED,
    buffered: bool = True,
    at_least_once: bool | None = None,
    correlates_by_event_id: bool = True,
    applies_filters: bool = False,
    read_by_client: bool = False,
    subscribes: bool = False,
    issues: bool = False,
    rewrites: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one success result. The subscription is not opened."""
    if type(signal) is not str or signal not in _SIGNALS:
        raise ObservationError("bad_signal")
    key = _scope_key(scope)
    _present(subscription_id, "subscription_id_missing")
    if filters is _OMITTED:
        present = False
    elif type(filters) is dict:
        present = True
    else:
        raise ObservationError("malformed_filters")
    if type(buffered) is not bool:
        raise ObservationError("buffered")
    if buffered is not True:
        raise ObservationError("not_buffered")
    if type(correlates_by_event_id) is not bool:
        raise ObservationError("correlates_by_event_id")
    if correlates_by_event_id is not True:
        raise ObservationError("event_id")
    recover = signal != _LATEST
    if at_least_once is None:
        once = recover
    elif type(at_least_once) is not bool:
        raise ObservationError("at_least_once")
    elif at_least_once is not recover:
        raise ObservationError("not_at_least_once" if recover else "folded")
    else:
        once = at_least_once
    _refuse(applies_filters, "applies_filters", "filters_not_applied")
    _refuse(read_by_client, "read_by_client", "filters_not_read")
    _refuse(subscribes, "subscribes", "does_not_subscribe")
    _refuse(issues, "issues", "does_not_issue")
    _refuse(rewrites, "rewrites", "not_rewritten")
    _refuse(joins, "joins", "does_not_join")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "plugin_subscribe_result",
        "readable": True,
        "stored": False,
        "joins": False,
        "subscribed": False,
        "issued": False,
        "filters_present": present,
        "filters_applied": False,
        "filters_read": False,
        "signal": signal,
        "scope": key,
        "rewritten": False,
        "buffered": True,
        "at_least_once": once,
        "fidelity": "recover" if recover else "latest",
        "correlated_by": "event_id",
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
