"""Speech participation observation tests.

Cites protocol/specs/SPRAWL_CANONICAL_SPEECH_AND_GRID_POLICY_V1.md
section 6.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

from sprawl_speech_participation import ObservationError, check_speech_participation


def _accepted(
    action: str = "suspend",
    target: str = "node",
    ground: str = "infrastructure_abuse",
) -> dict:
    return {
        "accepted": True,
        "action": action,
        "target": target,
        "registry_presence": False,
        "canonical_search": False,
        "relay_eligible": False,
        "private_world_remains": True,
    }


@pytest.mark.parametrize("action", ["suspend", "delist", "ban"])
def test_accepted_action(action):
    assert (
        check_speech_participation(
            action=action,
            target="node",
            ground="infrastructure_abuse",
            private_world_remains=True,
        )
        == _accepted(action=action)
    )


@pytest.mark.parametrize("target", ["node", "identity", "group", "relay"])
def test_accepted_target(target):
    assert (
        check_speech_participation(
            action="suspend",
            target=target,
            ground="infrastructure_abuse",
            private_world_remains=True,
        )
        == _accepted(target=target)
    )


@pytest.mark.parametrize(
    "ground",
    ["infrastructure_abuse", "lawful_boundary", "operational_boundary"],
)
def test_accepted_ground(ground):
    assert (
        check_speech_participation(
            action="suspend",
            target="node",
            ground=ground,
            private_world_remains=True,
        )
        == _accepted(ground=ground)
    )


def test_ideology_governance_refused():
    with pytest.raises(ObservationError) as caught:
        check_speech_participation(
            action="suspend",
            target="node",
            ground="ideology",
            private_world_remains=True,
        )
    assert caught.value.code == "ideology_governance_refused"


def test_private_world_erased():
    with pytest.raises(ObservationError) as caught:
        check_speech_participation(
            action="suspend",
            target="node",
            ground="infrastructure_abuse",
            private_world_remains=False,
        )
    assert caught.value.code == "private_world_erased"


def test_action_unknown():
    with pytest.raises(ObservationError) as caught:
        check_speech_participation(
            action="mute",
            target="node",
            ground="infrastructure_abuse",
            private_world_remains=True,
        )
    assert caught.value.code == "action_unknown"


def test_target_unknown():
    with pytest.raises(ObservationError) as caught:
        check_speech_participation(
            action="suspend",
            target="room",
            ground="infrastructure_abuse",
            private_world_remains=True,
        )
    assert caught.value.code == "target_unknown"


def test_ground_unknown():
    with pytest.raises(ObservationError) as caught:
        check_speech_participation(
            action="suspend",
            target="node",
            ground="offense",
            private_world_remains=True,
        )
    assert caught.value.code == "ground_unknown"


@pytest.mark.parametrize("action", ["", None, 0])
def test_action_missing(action):
    with pytest.raises(ObservationError) as caught:
        check_speech_participation(
            action=action,
            target="node",
            ground="infrastructure_abuse",
            private_world_remains=True,
        )
    assert caught.value.code == "action_missing"


@pytest.mark.parametrize("target", ["", None, 0])
def test_target_missing(target):
    with pytest.raises(ObservationError) as caught:
        check_speech_participation(
            action="suspend",
            target=target,
            ground="infrastructure_abuse",
            private_world_remains=True,
        )
    assert caught.value.code == "target_missing"


@pytest.mark.parametrize("ground", ["", None, 0])
def test_ground_missing(ground):
    with pytest.raises(ObservationError) as caught:
        check_speech_participation(
            action="suspend",
            target="node",
            ground=ground,
            private_world_remains=True,
        )
    assert caught.value.code == "ground_missing"


def test_dishonest_claim():
    with pytest.raises(ObservationError) as caught:
        check_speech_participation(
            action="suspend",
            target="node",
            ground="infrastructure_abuse",
            private_world_remains=None,
        )
    assert caught.value.code == "dishonest_claim"


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_speech_participation(
            "suspend",
            "node",
            "infrastructure_abuse",
            True,
        )
