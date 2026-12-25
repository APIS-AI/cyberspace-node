"""Observation of the world-skeleton plugin boundary.

Governing rules are SPRAWL_WORLD_SKELETON_SUBSTRATE_SPEC_V1.md sections 6
and 14. Section 6 keeps scaffold helpers, building tools, crafting, game
logic, room automation, room policy, pathfinding, construction assistants,
visual themes, and advanced physics out of core. A feature expressible as
logic over movement, room geometry, scene state, and permissions stays a
plugin. Section 14 names the follow-on plugin targets. This module only
observes a feature claim. It writes nothing, stores nothing, calls no
Solana, keeps no balance, and does not open a file, socket, database, or
clock.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_PLUGINS = frozenset({
    "scaffold",
    "building_helper",
    "crafting",
    "room_automation",
    "pathing_assistant",
    "room_policy",
    "scene_annotation",
    "building_ux",
    "game_logic",
    "visual_theme",
    "advanced_physics",
    "construction_assistant",
})

_CORE = frozenset({
    "movement",
    "room_geometry",
    "portal",
    "scene_envelope",
    "permission",
})

_ECONOMY = frozenset({
    "internal_economy",
    "economy",
    "balance",
    "commerce_balance",
    "core_commerce_balance",
    "core_balance",
})


def check_skeleton_plugin_boundary(*, feature: str) -> dict:
    if type(feature) is not str or feature == "":
        raise ObservationError("feature_missing")
    parts = set(feature.split("_"))
    if feature in _ECONOMY or "economy" in parts or "balance" in parts:
        raise ObservationError("economy_refused")
    if feature == "logic_over_substrate":
        raise ObservationError("stays_plugin")
    if feature in _PLUGINS:
        return {"accepted": True, "layer": "plugin", "feature": feature}
    if feature in _CORE:
        return {"accepted": True, "layer": "core", "feature": feature}
    raise ObservationError("feature_unknown")
