"""Observe a move intent. This module writes nothing and stores nothing.

A delta names dx, dy, and dz. An absolute intent names target_x, target_y,
and target_z. An ordinary move has no portal. Refusal raises ObservationError
with a machine-usable code. An accepted intent reports that position would
update and that no balance, route, or stored record was touched.

This module does not import the node runtime and does not call Solana.
"""

from __future__ import annotations


_FORMS = ("delta", "absolute")
_PORTAL_DENIED = ("inactive", "incomplete", "inaccessible")


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def check_move_intent(
    *,
    form: object,
    dx: object = None,
    dy: object = None,
    dz: object = None,
    target_x: object = None,
    target_y: object = None,
    target_z: object = None,
    inside_node: bool = True,
    blocked: bool = False,
    boundary_allowed: bool = True,
    portal_state: object = None,
    room_allowed: bool = True,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Accept a delta or absolute move, or raise the first refusal."""
    if type(form) is not str or form not in _FORMS:
        raise ObservationError("intent_missing")
    if form == "delta":
        if dx is None or dy is None or dz is None:
            raise ObservationError("intent_missing")
    elif target_x is None or target_y is None or target_z is None:
        raise ObservationError("intent_missing")
    if inside_node is False:
        raise ObservationError("out_of_bounds")
    if blocked is True:
        raise ObservationError("blocked_geometry")
    if boundary_allowed is False:
        raise ObservationError("boundary_denied")
    if portal_state in _PORTAL_DENIED:
        raise ObservationError("portal_denied")
    if room_allowed is False:
        raise ObservationError("room_denied")
    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")
    return {
        "kind": "move_intent",
        "accepted": True,
        "position_updated": True,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "form": form,
    }


def movement_transition(
    *,
    prior_room_id: object = None,
    current_room_id: object,
    kind: object,
) -> dict[str, object]:
    """Room-change record for a landed move. Nothing is stored.

    ``kind`` is an open label. ``none`` means the room stayed. ``ordinary``
    is a boundary crossing. ``home`` is a go-home landing. ``portal`` is a
    portal landing. ``travel`` is a completed journey. A later cause uses
    this same record and another label.
    A room change cannot use ``none``. ``prior_room_id`` is set only when
    the room changed.
    """
    if type(current_room_id) is not str or current_room_id == "":
        raise ObservationError("id_missing")
    if type(kind) is not str or kind == "":
        raise ObservationError("bad_transition")
    if prior_room_id is None or prior_room_id == current_room_id:
        changed = False
    elif type(prior_room_id) is not str or prior_room_id == "":
        raise ObservationError("bad_transition")
    else:
        changed = True
    if changed and kind == "none":
        raise ObservationError("bad_transition")
    return {
        "changed": changed,
        "kind": kind,
        "prior_room_id": prior_room_id if changed else None,
        "current_room_id": current_room_id,
    }
