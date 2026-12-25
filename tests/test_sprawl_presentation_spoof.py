"""Presentation spoof observation tests.

Cites protocol/specs/SPRAWL_NODE_OPERATOR_TERMS_OF_SERVICE_V1.md
section 4.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

from sprawl_presentation_spoof import ObservationError, check_presentation_spoof


def test_all_false_accepted():
    assert check_presentation_spoof(
        shows_ungranted=False,
        shows_apis_on_nonofficial=False,
        local_as_canonical_honor=False,
    ) == {"accepted": True}


def test_ungranted_badge_alone():
    with pytest.raises(ObservationError) as caught:
        check_presentation_spoof(
            shows_ungranted=True,
            shows_apis_on_nonofficial=False,
            local_as_canonical_honor=False,
        )
    assert caught.value.code == "ungranted_badge"


def test_unofficial_apis_alone():
    with pytest.raises(ObservationError) as caught:
        check_presentation_spoof(
            shows_ungranted=False,
            shows_apis_on_nonofficial=True,
            local_as_canonical_honor=False,
        )
    assert caught.value.code == "unofficial_apis"


def test_honor_spoof_alone():
    with pytest.raises(ObservationError) as caught:
        check_presentation_spoof(
            shows_ungranted=False,
            shows_apis_on_nonofficial=False,
            local_as_canonical_honor=True,
        )
    assert caught.value.code == "honor_spoof"


def test_dishonest_claim_shows_ungranted_none():
    with pytest.raises(ObservationError) as caught:
        check_presentation_spoof(
            shows_ungranted=None,
            shows_apis_on_nonofficial=False,
            local_as_canonical_honor=False,
        )
    assert caught.value.code == "dishonest_claim"


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_presentation_spoof(False, False, False)
