"""Fidelity maximum on one subscribable stream.

protocol/specs/SPRAWL_PLUGIN_SIGNAL_CATALOG_V1.md section 3.7.
Two contracts. recover keeps every retained event, in order.
latest keeps the current card. Ghost is not a fidelity.
A subscriber takes the maximum. A recover stream cannot be lowered.
A latest stream does not grow a log. The wake interval is not a field.
Nothing is stored or delivered. Solana is not called.
"""


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


RECOVER = "recover"
LATEST = "latest"
FIDELITIES = frozenset((RECOVER, LATEST))

PLUGIN_SIGNALS = {
    "room.on_join_request": RECOVER,
    "room.on_message": RECOVER,
    "room.on_policy_change": RECOVER,
    "room.on_join": RECOVER,
    "object.on_state_change": RECOVER,
    "object.on_position_change": LATEST,
    "permission.on_revoked": RECOVER,
    "plugin.on_disable": RECOVER,
    "plugin.on_permission_revoked": RECOVER,
    "plugin.on_subscription_terminated": RECOVER,
    "plugin.on_sandbox_warning": RECOVER,
    "resident.wake": LATEST,
}

FEATURE_CHANNELS = {
    "identity_presentation": LATEST,
    "room_presence": LATEST,
    "room_messages": RECOVER,
    "requests": RECOVER,
    "artifacts": RECOVER,
    "objects": RECOVER,
    "positions": LATEST,
    "commerce": RECOVER,
    "system": RECOVER,
}

USER_RECOVER = frozenset(("global.messaging", "voice", "audio"))
USER_LATEST = frozenset(("movement", "position"))

_DERIVATIVE = frozenset((
    "object.on_position_change",
    "positions",
    "movement",
    "position",
))

_NOT_A_STREAM = frozenset(("read", "act", "login"))


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def _maximum(family, name, declared):
    if family == "plugin_signal":
        if not isinstance(name, str) or name not in PLUGIN_SIGNALS:
            raise ObservationError("bad_stream")
        return PLUGIN_SIGNALS[name]
    if family == "feature_channel":
        if not isinstance(name, str) or name == "":
            raise ObservationError("bad_stream")
        if name in FEATURE_CHANNELS:
            return FEATURE_CHANNELS[name]
        if declared in (None, ""):
            return RECOVER
        if declared in FIDELITIES:
            return declared
        raise ObservationError("bad_fidelity")
    if family == "user_datastream":
        if not isinstance(name, str) or name.strip() == "":
            raise ObservationError("bad_stream")
        kind = name.strip().lower()
        if kind in USER_LATEST:
            return LATEST
        if kind in USER_RECOVER:
            return RECOVER
        if declared in (None, "", RECOVER):
            return RECOVER
        if declared == LATEST:
            raise ObservationError("fidelity_refused")
        raise ObservationError("bad_fidelity")
    if family in _NOT_A_STREAM:
        raise ObservationError("not_a_stream")
    raise ObservationError("bad_family")


def check_stream_fidelity(
    *,
    family,
    name,
    fidelity=None,
    requested=None,
    ghost=False,
    predicted=False,
    wake_interval=None,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    """Read the fidelity maximum. No event is delivered."""
    _refuse_flag(ghost, "ghost_not_fidelity")
    _refuse_flag(predicted, "prediction_not_delivered")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    if wake_interval is not None:
        raise ObservationError("wake_interval_not_a_field")
    maximum = _maximum(family, name, fidelity)
    if fidelity not in (None, "") and fidelity != maximum:
        raise ObservationError("fidelity_mismatch")
    if requested not in (None, "") and requested != maximum:
        raise ObservationError("fidelity_refused")
    shown = name.strip().lower() if family == "user_datastream" else name
    return {
        "kind": "stream_fidelity",
        "family": family,
        "name": shown,
        "fidelity": maximum,
        "readable": True,
        "stored": False,
        "folded": maximum == LATEST,
        "derivative": shown in _DERIVATIVE,
        "predicted": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def published_fidelity(name, declared=None):
    """The fidelity a feature-channel object carries."""
    return check_stream_fidelity(
        family="feature_channel",
        name=name,
        fidelity=declared,
    )["fidelity"]


def published_user_fidelity(kind):
    """The fidelity a user datastream object carries. The kind owns it."""
    return check_stream_fidelity(family="user_datastream", name=kind)["fidelity"]
