"""Skeleton goal observation tests.

Cites protocol/specs/SPRAWL_WORLD_SKELETON_SUBSTRATE_SPEC_V1.md
sections 1 and 2.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

from sprawl_skeleton_goal import ObservationError, check_skeleton_goal


@pytest.mark.parametrize(
    "concern",
    [
        "movement",
        "room_building",
        "portal_edge",
        "skeleton_scene",
    ],
)
def test_accepted_core_concern(concern):
    assert check_skeleton_goal(concern=concern) == {
        "accepted": True,
        "concern": concern,
    }


@pytest.mark.parametrize(
    "concern",
    [
        "decorative_rendering",
        "crafting",
        "item_catalog",
        "scaffold_automation",
        "heavy_physics",
        "combat",
        "internal_economy",
        "plugin_object_semantics",
    ],
)
def test_not_core(concern):
    with pytest.raises(ObservationError) as caught:
        check_skeleton_goal(concern=concern)
    assert caught.value.code == "not_core"


@pytest.mark.parametrize("concern", ["", None, 0])
def test_concern_missing(concern):
    with pytest.raises(ObservationError) as caught:
        check_skeleton_goal(concern=concern)
    assert caught.value.code == "concern_missing"


def test_concern_unknown():
    with pytest.raises(ObservationError) as caught:
        check_skeleton_goal(concern="sol_payment")
    assert caught.value.code == "concern_unknown"


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_skeleton_goal("movement")
