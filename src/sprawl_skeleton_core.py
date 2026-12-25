"""Skeleton-core observation for owned world truths.

Cites protocol/specs/SPRAWL_WORLD_SKELETON_SUBSTRATE_SPEC_V1.md,
sections 4 and 5.

Section 4: portals are traversal truth. They govern valid room-to-room
transitions. They are not plugin-defined movement.

Section 5: the core owns a closed set of world truths and must be
deterministic, agent-legible, bounded, permission-safe, and low-noise.

This check writes nothing, stores nothing, calls no Solana, keeps no
balance, and does not open a file, socket, database, or clock.
"""

from __future__ import annotations

_OWNED_TRUTHS = frozenset(
    {
        "absolute_position",
        "room_resolution",
        "movement_decision",
        "room_geometry",
        "boundary_traversal",
        "overlap_rejection",
        "portal_placement",
        "portal_traversal",
        "scene_envelope",
        "scene_inspection",
        "topology_event",
    }
)

_ECONOMY_REFUSED = frozenset({"internal_economy", "balance"})


class ObservationError(Exception):
    """Refusal of a skeleton-core observation, keyed by ``code``."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def check_skeleton_core(
    *,
    truth: str,
    deterministic: bool,
    agent_legible: bool,
    bounded: bool,
    permission_safe: bool,
    low_noise: bool,
) -> dict:
    """Accept one owned skeleton truth when every core quality holds.

    Portals are traversal truth. They are not plugin-defined movement.
    See SPRAWL World Skeleton Substrate Spec V1, sections 4 and 5.
    """
    if truth == "":
        raise ObservationError("truth_missing")
    if truth in _ECONOMY_REFUSED:
        raise ObservationError("economy_refused")
    if truth == "plugin_movement":
        raise ObservationError("portal_not_plugin")
    if truth not in _OWNED_TRUTHS:
        raise ObservationError("truth_unknown")
    if not (
        deterministic and agent_legible and bounded and permission_safe and low_noise
    ):
        raise ObservationError("quality_missing")
    return {"accepted": True, "truth": truth}
