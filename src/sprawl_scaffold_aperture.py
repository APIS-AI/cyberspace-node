"""Observe one portal end on the scene card.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md sections 3.2 and 8.5.
The card carries the pair, whether it is open, whether it is active, and one
end: the portal id, the room id, and whether that end is placed. A shape is
not on the card. This check does not extrude the aperture and it does not
traverse. It writes nothing, stores nothing, calls no Solana, keeps no
balance, and does not import the node runtime.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _present_id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("id_missing")
    return value


def _room(value: object) -> str:
    if type(value) is not str:
        raise ObservationError("id_missing")
    return value


def _flag(value: object) -> bool:
    if type(value) is not bool:
        raise ObservationError("bad_aperture")
    return value


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_scaffold_aperture(
    *,
    node_id: str,
    portal_pair_id: str,
    portal_id: str,
    room_id: str,
    open: bool,
    active: bool,
    placed: bool,
    shape: str | None = None,
    extrudes: bool = False,
    traverses: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one portal end. The shape stays off the card."""
    node = _present_id(node_id)
    pair = _present_id(portal_pair_id)
    portal = _present_id(portal_id)
    room = _room(room_id)
    is_open = _flag(open)
    is_active = _flag(active)
    is_placed = _flag(placed)
    if shape is not None:
        raise ObservationError("not_on_the_card")
    if type(extrudes) is not bool:
        raise ObservationError("does_not_extrude")
    _refuse_when_true(extrudes, "does_not_extrude")
    if type(traverses) is not bool:
        raise ObservationError("does_not_traverse")
    _refuse_when_true(traverses, "does_not_traverse")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "scaffold_aperture",
        "readable": True,
        "stored": False,
        "joins": False,
        "extrudes": False,
        "traverses": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "portal_pair_id": pair,
        "portal_id": portal,
        "room_id": room,
        "open": is_open,
        "active": is_active,
        "placed": is_placed,
    }
