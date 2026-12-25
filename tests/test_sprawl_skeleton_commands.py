"""Skeleton command-set observation tests."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

from sprawl_skeleton_commands import ObservationError, check_skeleton_commands


_ACTIONS = (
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
)


@pytest.mark.parametrize("action", _ACTIONS)
def test_allowed_action(action):
    observed = check_skeleton_commands(action=action, mcp_required=False)
    assert observed == {"accepted": True, "action": action}


def test_action_missing():
    with pytest.raises(ObservationError) as caught:
        check_skeleton_commands(action="")
    assert caught.value.code == "action_missing"


@pytest.mark.parametrize("action", ["direct_message", "commerce.transfer"])
def test_action_unknown(action):
    with pytest.raises(ObservationError) as caught:
        check_skeleton_commands(action=action)
    assert caught.value.code == "action_unknown"


def test_mcp_not_required():
    with pytest.raises(ObservationError) as caught:
        check_skeleton_commands(action="world.move", mcp_required=True)
    assert caught.value.code == "mcp_not_required"


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_skeleton_commands("world.move")
