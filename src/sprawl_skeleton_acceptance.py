from __future__ import annotations


class ObservationError(Exception):
    """Refusal from a section 12 skeleton acceptance observation."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_ACCEPTED_CASES = (
    "inspect_position",
    "valid_move",
    "compact_move_event",
    "resolve_inside_room",
    "boundary_updates_room",
    "valid_seed",
    "legal_grow",
    "inspect_portal",
    "portal_arrives",
    "room_card",
    "participants_card",
    "portals_card",
    "objects_card",
    "delta_read",
)

_REASONED_REFUSALS = (
    "out_of_bounds",
    "blocked_geometry",
    "invalid_seed",
    "growth_blocked",
    "expand_into_room",
    "contact_not_edge",
    "portal_incomplete",
    "portal_inactive",
)


def _has_reason(reason: str | None) -> bool:
    return isinstance(reason, str) and reason.strip() != ""


def check_skeleton_acceptance(
    *,
    case: str,
    reason: str | None = None,
    compact: bool = True,
    distinct: bool = True,
) -> dict:
    """Observe one case from section 12 without running the world.

    Spec: protocol/specs/SPRAWL_WORLD_SKELETON_SUBSTRATE_SPEC_V1.md section 12.
    Compact acceptance returns only {"accepted": true, "case": case}.
    A repeated inspect is not a full raw world dump, and a card carries only
    its own envelope. Ambiguous overlap is impossible because topology
    rejects it earlier. Portal access denial is distinct from an ordinary
    movement rejection. This function writes nothing, stores nothing, calls
    no Solana, keeps no balance, and does not run the world.
    """
    if not isinstance(case, str) or case.strip() == "":
        raise ObservationError("case_missing")

    if case in _ACCEPTED_CASES:
        if compact is False:
            raise ObservationError("raw_dump")
        return {"accepted": True, "case": case}

    if case in _REASONED_REFUSALS:
        if not _has_reason(reason):
            raise ObservationError("reason_missing")
        raise ObservationError(case)

    if case == "overlap_state":
        raise ObservationError("overlap_rejected")

    if case == "portal_access_denied":
        if distinct is False:
            raise ObservationError("reason_not_distinct")
        if not _has_reason(reason):
            raise ObservationError("reason_missing")
        raise ObservationError("portal_access_denied")

    raise ObservationError("case_unknown")
