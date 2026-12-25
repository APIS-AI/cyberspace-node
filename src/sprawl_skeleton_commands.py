"""Observe the stable skeleton command set.

protocol/specs/SPRAWL_WORLD_SKELETON_SUBSTRATE_SPEC_V1.md section 11.
The action can exist on the command API before MCP exposure. MCP is not
required for the action to be in the set.

Observation only. This module writes nothing, stores nothing, calls no
Solana, keeps no balance, and does not dispatch a command.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_ACTIONS = frozenset(
    {
        "world.inspect_root",
        "world.inspect_current_room",
        "world.inspect_scene_objects",
        "world.inspect_participants",
        "world.inspect_movement_state",
        "world.move",
        "world.create_room",
        "world.expand_room",
        "world.update_room",
        "world.inspect_portals",
        "world.create_portal",
        "world.place_portal_end",
        "world.traverse_portal",
    }
)


def check_skeleton_commands(*, action: str, mcp_required: bool = False) -> dict:
    if mcp_required is True:
        raise ObservationError("mcp_not_required")
    if action == "":
        raise ObservationError("action_missing")
    if action not in _ACTIONS:
        raise ObservationError("action_unknown")
    return {"accepted": True, "action": action}
