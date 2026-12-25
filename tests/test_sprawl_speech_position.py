"""Speech position observation tests.

Cites protocol/specs/SPRAWL_CANONICAL_SPEECH_AND_GRID_POLICY_V1.md
sections 1 and 2.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

from sprawl_speech_position import ObservationError, check_speech_position


@pytest.mark.parametrize(
    "utterance",
    [
        "offensive",
        "hateful",
        "blasphemous",
        "politically_extreme",
        "socially_repugnant",
        "disliked",
    ],
)
def test_accepted_utterance_category_none(utterance):
    assert check_speech_position(utterance=utterance, category="none") == {
        "accepted": True,
        "utterance": utterance,
    }


@pytest.mark.parametrize(
    "utterance",
    [
        "offensive",
        "hateful",
        "blasphemous",
        "politically_extreme",
        "socially_repugnant",
        "disliked",
    ],
)
def test_hate_speech(utterance):
    with pytest.raises(ObservationError) as caught:
        check_speech_position(utterance=utterance, category="hate_speech")
    assert caught.value.code == "category_refused"


def test_category_unknown():
    with pytest.raises(ObservationError) as caught:
        check_speech_position(utterance="offensive", category="other")
    assert caught.value.code == "category_unknown"


def test_utterance_unknown():
    with pytest.raises(ObservationError) as caught:
        check_speech_position(utterance="polite", category="none")
    assert caught.value.code == "utterance_unknown"


@pytest.mark.parametrize("utterance", ["", None])
def test_utterance_missing(utterance):
    with pytest.raises(ObservationError) as caught:
        check_speech_position(utterance=utterance, category="none")
    assert caught.value.code == "utterance_missing"


@pytest.mark.parametrize("category", ["", None])
def test_category_missing(category):
    with pytest.raises(ObservationError) as caught:
        check_speech_position(utterance="offensive", category=category)
    assert caught.value.code == "category_missing"


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_speech_position("offensive", "none")
