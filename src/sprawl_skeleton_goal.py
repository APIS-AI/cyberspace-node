"""Observe whether a concern is minimum core skeleton substrate.

Cites protocol/specs/SPRAWL_WORLD_SKELETON_SUBSTRATE_SPEC_V1.md
sections 1 and 2. Section 1 is the goal: the minimum core world substrate
is movement, room-building, portals as explicit traversal edges, and
skeleton scene state. Section 2 is the constraint: this observation does
not define decorative rendering, crafting, item catalogs, scaffold
automation, heavy physics, combat, an internal economy, or plugin-specific
object semantics. An internal economy is not core. A SOL payment is not
this function.
"""

from __future__ import annotations


class ObservationError(Exception):
    """Refusal from a skeleton-goal observation. ``code`` is the reason."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_CORE = frozenset(
    (
        "movement",
        "room_building",
        "portal_edge",
        "skeleton_scene",
    )
)

_NOT_CORE = frozenset(
    (
        "decorative_rendering",
        "crafting",
        "item_catalog",
        "scaffold_automation",
        "heavy_physics",
        "combat",
        "internal_economy",
        "plugin_object_semantics",
    )
)


def check_skeleton_goal(*, concern: str) -> dict[str, object]:
    """Accept only a section 1 core concern.

    Keyword-only. Writes nothing, stores nothing, calls no Solana, keeps no
    balance, and does not open a file, socket, database, or clock.
    """
    if type(concern) is not str or concern == "":
        raise ObservationError("concern_missing")
    if concern in _NOT_CORE:
        raise ObservationError("not_core")
    if concern not in _CORE:
        raise ObservationError("concern_unknown")
    return {"accepted": True, "concern": concern}
