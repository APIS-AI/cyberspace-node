"""Observe a skeleton portal crossing.

Spec: protocol/specs/SPRAWL_WORLD_SKELETON_SUBSTRATE_SPEC_V1.md
sections 9.2, 9.3, and 9.5.

Portals are explicit traversal edges. Adjacency is not traversability.
Room-to-room crossing is allowed only when the relevant boundary is
explicitly passable or a valid portal traversal occurs. A pair is not
usable until both ends are placed and linked. shape_type is a non-empty
label. This function does not invent a shape catalog and does not parse
shape_payload beyond requiring it non-empty.

This module writes nothing, stores nothing, calls no Solana, keeps no
balance, and does not place a portal. A portal fee is not collected here.
This module does not import the world-topology module.
"""

from __future__ import annotations


class ObservationError(Exception):
    """Refusal raised by a skeleton portal observation.

    code is the first matching refusal from sections 9.2, 9.3, and 9.5 of
    protocol/specs/SPRAWL_WORLD_SKELETON_SUBSTRATE_SPEC_V1.md.
    """

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _required_text(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("field_missing")
    return value


def check_skeleton_portal(
    *,
    portal_id: str,
    portal_pair_id: str,
    source_room_id: str,
    destination_ref: str,
    source_anchor: str,
    destination_anchor: str,
    shape_type: str,
    shape_payload: str,
    activation_state: str,
    access_mode: str,
    status: str,
    boundary_passable: bool,
    both_ends_placed: bool,
    destination_open: bool,
    crossing: str,
) -> dict:
    """Observe whether a skeleton crossing is allowed.

    Keyword-only. Writes nothing, stores nothing, calls no Solana, keeps
    no balance, and does not place a portal. A portal fee is not collected
    here. Adjacency is not traversability. shape_type is a non-empty label.
    shape_payload is required and is not parsed.

    Spec: protocol/specs/SPRAWL_WORLD_SKELETON_SUBSTRATE_SPEC_V1.md
    sections 9.2, 9.3, and 9.5.
    """
    portal_id = _required_text(portal_id)
    _required_text(portal_pair_id)
    _required_text(source_room_id)
    _required_text(destination_ref)
    _required_text(source_anchor)
    _required_text(destination_anchor)
    _required_text(shape_type)
    _required_text(shape_payload)
    activation_state = _required_text(activation_state)
    access_mode = _required_text(access_mode)
    status = _required_text(status)
    crossing = _required_text(crossing)

    if activation_state not in ("active", "inactive"):
        raise ObservationError("field_unknown")
    if access_mode not in ("open", "denied"):
        raise ObservationError("field_unknown")
    if status not in ("placed", "incomplete"):
        raise ObservationError("field_unknown")

    if crossing == "adjacent":
        raise ObservationError("adjacency_not_traversal")
    if crossing == "passable_boundary":
        if boundary_passable is not True:
            raise ObservationError("boundary_denied")
        return {
            "accepted": True,
            "crossing": crossing,
            "portal_id": portal_id,
        }
    if crossing == "portal":
        # Pair usability comes before activation, access, and destination.
        if both_ends_placed is not True or status != "placed":
            raise ObservationError("pair_incomplete")
        if activation_state != "active":
            raise ObservationError("portal_inactive")
        if access_mode != "open":
            raise ObservationError("portal_access_denied")
        if destination_open is not True:
            raise ObservationError("destination_blocked")
        return {
            "accepted": True,
            "crossing": crossing,
            "portal_id": portal_id,
        }
    raise ObservationError("crossing_unknown")
