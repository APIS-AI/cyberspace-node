"""Observe skeleton movement determinism.

Citation: protocol/specs/SPRAWL_WORLD_SKELETON_SUBSTRATE_SPEC_V1.md section 7.4.
After an accepted move, name the current room, the prior room, whether a room
transition occurred, and whether that transition was ordinary movement or
portal traversal.

Observation only. This module writes nothing, stores nothing, calls no Solana,
keeps no balance, and does not move the participant.
"""

from __future__ import annotations


class ObservationError(Exception):
    """Determinism observation rejected. `code` is the rejection reason."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _require_room(value: str | None) -> str | None:
    if value is None:
        return None
    if type(value) is not str or value == "":
        raise ObservationError("room_missing")
    return value


def check_skeleton_determinism(
    *,
    current_room: str | None,
    prior_room: str | None,
    transition: bool,
    kind: str,
) -> dict:
    """Answer section 7.4 for one accepted-move claim.

    See protocol/specs/SPRAWL_WORLD_SKELETON_SUBSTRATE_SPEC_V1.md section 7.4.
    `kind` is `ordinary` or `portal`. The call does not move anyone.
    """
    if type(kind) is not str or kind not in ("ordinary", "portal"):
        raise ObservationError("kind_unknown")
    current_room = _require_room(current_room)
    prior_room = _require_room(prior_room)
    if kind == "portal" and transition is not True:
        raise ObservationError("kind_mismatch")
    if transition is False:
        if kind != "ordinary" or current_room != prior_room:
            raise ObservationError("transition_mismatch")
    elif kind == "ordinary" and transition is True and current_room == prior_room:
        raise ObservationError("no_transition")
    return {
        "accepted": True,
        "current_room": current_room,
        "prior_room": prior_room,
        "transition": transition,
        "kind": kind,
    }
