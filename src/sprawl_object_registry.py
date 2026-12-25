"""Observe an object registry claim without storing it.

The state envelope stays opaque. This module does not parse it, does not
return it, does not store a record, and does not call Solana. An object
registry does not hold SOL. Canonical public object federation is deferred.
"""


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _nonempty_text(value, code):
    if not isinstance(value, str) or value == "":
        raise ObservationError(code)


def _position(value):
    if value is None:
        return
    if not isinstance(value, dict):
        raise ObservationError("bad_position")
    for axis in ("x", "y", "z"):
        if axis not in value:
            raise ObservationError("bad_position")
        number = value[axis]
        if isinstance(number, bool) or not isinstance(number, (int, float)):
            raise ObservationError("bad_position")


def _history(value):
    if value is None:
        return
    if not isinstance(value, str) or value == "":
        raise ObservationError("bad_history")


def _flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def check_object_registry(
    *,
    object_id,
    owner_identity_id,
    kind_label,
    state_envelope,
    position=None,
    history_pointer=None,
    interpret=False,
    federate=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _nonempty_text(object_id, "bad_object")
    _nonempty_text(owner_identity_id, "bad_owner")
    _nonempty_text(kind_label, "bad_kind")
    _nonempty_text(state_envelope, "bad_envelope")
    _position(position)
    _history(history_pointer)
    _flag(interpret, "external_interpretation")
    _flag(federate, "deferred")
    _flag(holds_sol, "holds_sol")
    _flag(writes_balance, "writes_balance")
    _flag(routes_sol, "routes_sol")
    return {
        "kind": "object_registry",
        "readable": True,
        "stored": False,
        "registered": False,
        "federated": False,
        "interpreted": False,
        "envelope_opaque": True,
    }
