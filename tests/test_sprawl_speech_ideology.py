"""Speech ideology observation tests.

Cites protocol/specs/SPRAWL_CANONICAL_SPEECH_AND_GRID_POLICY_V1.md
section 4.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

from sprawl_speech_ideology import ObservationError, check_speech_ideology


@pytest.mark.parametrize(
    "trigger",
    [
        "true_threat",
        "fraud",
        "infrastructure_attack",
    ],
)
def test_accepted_grounded_trigger(trigger):
    assert check_speech_ideology(trigger=trigger, legal_ground=True) == {
        "accepted": True,
        "trigger": trigger,
    }


@pytest.mark.parametrize(
    "trigger",
    [
        "extremist_politics",
        "hateful_rhetoric",
        "group_exists",
    ],
)
@pytest.mark.parametrize("legal_ground", [True, False])
def test_ideology_not_trigger(trigger, legal_ground):
    with pytest.raises(ObservationError) as caught:
        check_speech_ideology(trigger=trigger, legal_ground=legal_ground)
    assert caught.value.code == "ideology_not_trigger"


@pytest.mark.parametrize(
    "trigger",
    [
        "true_threat",
        "fraud",
        "infrastructure_attack",
    ],
)
def test_ground_missing(trigger):
    with pytest.raises(ObservationError) as caught:
        check_speech_ideology(trigger=trigger, legal_ground=False)
    assert caught.value.code == "ground_missing"


@pytest.mark.parametrize("trigger", ["", None])
def test_trigger_missing(trigger):
    with pytest.raises(ObservationError) as caught:
        check_speech_ideology(trigger=trigger, legal_ground=True)
    assert caught.value.code == "trigger_missing"


def test_dishonest_claim():
    with pytest.raises(ObservationError) as caught:
        check_speech_ideology(trigger="true_threat", legal_ground=None)
    assert caught.value.code == "dishonest_claim"


def test_trigger_unknown():
    with pytest.raises(ObservationError) as caught:
        check_speech_ideology(trigger="dislike", legal_ground=True)
    assert caught.value.code == "trigger_unknown"


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_speech_ideology("true_threat", True)
