"""Observe one portal traversal.

protocol/specs/SPRAWL_MAPS_ROOMS_ZONES_AND_PORTALS_DISCUSSION_V0.md section 8.
Adjacency is not traversal. A portal fee is not collected here.
A pair may connect rooms on two nodes. The landing is the other
portal part.
portal_inactive and portal_access_denied are portal observations. Each is
distinct from an ordinary move refusal, and they are distinct from each other.
This module writes nothing, stores nothing, calls no Solana, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def _required_id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("id_missing")
    return value


def _node(value: object) -> str | None:
    if value is None:
        return None
    if type(value) is not str or value == "":
        raise ObservationError("id_missing")
    return value


def check_portal_traversal(
    *,
    both_ends_placed: bool,
    activation_state: str,
    access_allowed: bool,
    destination_blocked: bool,
    destination_room_id: str,
    destination_anchor: str,
    source_portal_id: str,
    destination_portal_id: str,
    source_node_id: str | None = None,
    destination_node_id: str | None = None,
    landing: str = "destination_portal",
    same_node_only: bool = False,
    adjacency_only: bool = False,
    cooldown_applied: bool = False,
    capacity_applied: bool = False,
    fee_collected: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Observe a traversal. This check does not collect a portal fee."""
    _refuse_when_true(adjacency_only, "adjacency")
    if both_ends_placed is not True:
        raise ObservationError("ends_missing")
    if type(activation_state) is not str or activation_state != "active":
        raise ObservationError("portal_inactive")
    if access_allowed is not True:
        raise ObservationError("portal_access_denied")
    _refuse_when_true(destination_blocked, "destination_blocked")
    room_id = _required_id(destination_room_id)
    anchor = _required_id(destination_anchor)
    source_id = _required_id(source_portal_id)
    destination_id = _required_id(destination_portal_id)
    source_node = _node(source_node_id)
    destination_node = _node(destination_node_id)
    if (source_node is None) != (destination_node is None):
        raise ObservationError("node_missing")
    _refuse_when_true(same_node_only, "same_node_only")
    if type(same_node_only) is not bool:
        raise ObservationError("same_node_only")
    if type(landing) is not str or landing != "destination_portal":
        raise ObservationError("landing")
    _refuse_when_true(fee_collected, "fee_collected")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "portal_traversal",
        "destination_room_id": room_id,
        "destination_anchor": anchor,
        "source_portal_id": source_id,
        "destination_portal_id": destination_id,
        "source_node_id": source_node,
        "destination_node_id": destination_node,
        "cross_node": source_node is not None and source_node != destination_node,
        "landing": "destination_portal",
        "cooldown_applied": cooldown_applied is True,
        "capacity_applied": capacity_applied is True,
        "fee_collected": False,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
