"""Speech enforcement observation tests.

Cites protocol/specs/SPRAWL_CANONICAL_SPEECH_AND_GRID_POLICY_V1.md
section 3.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

from sprawl_speech_enforcement import ObservationError, check_speech_enforcement


@pytest.mark.parametrize(
    "conduct",
    [
        "true_threat",
        "unlawful_incitement",
        "fraud",
        "coercion",
        "impersonation",
        "trust_surface_abuse",
        "infrastructure_attack",
        "illegal_trafficking",
        "other_unlawful",
    ],
)
def test_accepted_conduct(conduct):
    assert check_speech_enforcement(conduct=conduct) == {
        "accepted": True,
        "conduct": conduct,
    }


@pytest.mark.parametrize(
    "conduct",
    [
        "mere_offense",
        "culture_police",
    ],
)
def test_not_enforcement(conduct):
    with pytest.raises(ObservationError) as caught:
        check_speech_enforcement(conduct=conduct)
    assert caught.value.code == "not_enforcement"


@pytest.mark.parametrize("conduct", ["", None])
def test_conduct_missing(conduct):
    with pytest.raises(ObservationError) as caught:
        check_speech_enforcement(conduct=conduct)
    assert caught.value.code == "conduct_missing"


def test_conduct_unknown():
    with pytest.raises(ObservationError) as caught:
        check_speech_enforcement(conduct="hate_speech")
    assert caught.value.code == "conduct_unknown"


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_speech_enforcement("true_threat")
