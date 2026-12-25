"""Observe one plugin signal subscription.

protocol/specs/SPRAWL_PLUGIN_HOST_API_V1.md sections 4.1, 7.3, 7.3.1, and 7.3.2.
Signal names are the V1 catalog in protocol/specs/SPRAWL_PLUGIN_SIGNAL_CATALOG_V1.md.
Nothing is imported, stored, or subscribed. Solana is not called.
A subscription id is not issued. signal.unsubscribe is node/sprawl_plugin_unsubscribe.py.
Delivery is buffered. A recover signal is at-least-once.
A latest signal keeps the current card. This check does not deliver a payload.
"""


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_SIGNALS = frozenset((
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
))

_SCOPE_KEYS = frozenset((
    "room_id",
    "object_id",
    "node_id",
    "plugin_id",
))


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def _one_scope(scope):
    if not isinstance(scope, dict) or len(scope) != 1:
        raise ObservationError("bad_scope")
    key, value = next(iter(scope.items()))
    if key not in _SCOPE_KEYS or not isinstance(value, str) or value == "":
        raise ObservationError("bad_scope")


def check_plugin_signal_subscribe(
    *,
    signal,
    scope,
    direct_handle=False,
    raw_stream=False,
    unrestricted=False,
    broad=False,
    unauthorized=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    """Read one scoped signal subscription. No payload is delivered."""
    if not isinstance(signal, str) or signal not in _SIGNALS:
        raise ObservationError("bad_signal")
    _one_scope(scope)
    _refuse_flag(direct_handle, "direct_handle")
    _refuse_flag(raw_stream, "raw_stream")
    _refuse_flag(unrestricted, "unrestricted")
    _refuse_flag(broad, "broad")
    _refuse_flag(unauthorized, "unauthorized")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    fidelity = "latest" if signal == "object.on_position_change" else "recover"
    return {
        "kind": "plugin_signal_subscribe",
        "readable": True,
        "stored": False,
        "delivers": signal,
        "fidelity": fidelity,
        "buffered": True,
        "at_least_once": fidelity == "recover",
        "folded": fidelity == "latest",
        "direct_handle": False,
    }

