"""Observe which room a position resolves to.

The room comes from geometry. Ambiguous overlap is refused. This module
writes nothing, stores nothing, calls no Solana, and keeps no balance.
It does not import the node runtime.
"""

from __future__ import annotations

_TRANSITION_KINDS = frozenset({"ordinary", "portal", "none"})


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_room_resolution(
    *,
    position_inside: object,
    room_id: object,
    prior_room_id: object = None,
    transition: object = False,
    transition_kind: object = "none",
    overlap: object = False,
    derived_from_geometry: object = True,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Resolve the current room from geometry. Nothing is stored."""
    if overlap is True:
        raise ObservationError("overlap")
    if derived_from_geometry is not True:
        raise ObservationError("ui_cache")
    if transition_kind not in _TRANSITION_KINDS:
        raise ObservationError("bad_transition")
    if transition is False:
        if transition_kind != "none":
            raise ObservationError("bad_transition")
    elif transition is True:
        if transition_kind not in ("ordinary", "portal"):
            raise ObservationError("bad_transition")
        if prior_room_id == room_id:
            raise ObservationError("bad_transition")
    else:
        raise ObservationError("bad_transition")
    if position_inside is True:
        if type(room_id) is not str or room_id == "":
            raise ObservationError("id_missing")
        current_room_id: str | None = room_id
    else:
        current_room_id = None
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "room_resolution",
        "current_room_id": current_room_id,
        "prior_room_id": prior_room_id,
        "room_transition": transition is True,
        "portal_traversal": transition_kind == "portal",
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
