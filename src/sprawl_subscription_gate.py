"""Observe a light-client subscription gate.

protocol/specs/SPRAWL_LIGHT_CLIENT_TECH_SPEC_V1.md section 5.4.
Nothing is imported, stored, or sent. Solana is not called.
A commerce channel is not a balance feed.
There is no internal economy. A direct message is not a kernel verb.
"""


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_ALLOWED = frozenset((
    "room_presence",
    "room_messages",
    "artifacts",
    "objects",
    "positions",
    "commerce",
    "plugin",
))


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def _channel_tuple(value, *, subscription):
    if not isinstance(value, tuple):
        raise ObservationError("bad_channels")
    seen = set()
    for item in value:
        if not isinstance(item, str) or item == "" or item in seen:
            raise ObservationError("bad_channels")
        seen.add(item)
        if subscription and item == "direct_messages":
            raise ObservationError("kernel_dm")
        if item not in _ALLOWED:
            raise ObservationError("bad_channels")
    return value


def check_subscription_gate(
    *,
    permitted,
    subscribed,
    hidden_only=False,
    balance_feed=False,
    kernel_dm=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    """Read one subscription gate. Delivery is the subscribed tuple only."""
    _channel_tuple(permitted, subscription=False)
    _channel_tuple(subscribed, subscription=True)
    permitted_names = set(permitted)
    for channel in subscribed:
        if channel not in permitted_names:
            raise ObservationError("unauthorized")
    _refuse_flag(hidden_only, "hidden_only")
    _refuse_flag(balance_feed, "balance_feed")
    _refuse_flag(kernel_dm, "kernel_dm")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "subscription_gate",
        "readable": True,
        "stored": False,
        "delivers": subscribed,
    }
