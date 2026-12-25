"""Speech jurisdiction observation tests.

Cites protocol/specs/SPRAWL_CANONICAL_SPEECH_AND_GRID_POLICY_V1.md
sections 7, 8, and 9.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

from sprawl_speech_jurisdiction import ObservationError, check_speech_jurisdiction

_ACCEPT = {
    "replaces_police": False,
    "foreign_norm_binding": False,
    "treated_as_legal_advice": False,
    "own_grid_allowed": True,
}


def test_accepted_three_false_and_own_grid_allowed():
    assert check_speech_jurisdiction(**_ACCEPT) == {
        "accepted": True,
        "cooperation": "where_records_exist",
        "own_grid_allowed": True,
    }


def test_not_police_alone():
    with pytest.raises(ObservationError) as caught:
        check_speech_jurisdiction(**{**_ACCEPT, "replaces_police": True})
    assert caught.value.code == "not_police"


def test_foreign_norm_refused_alone():
    with pytest.raises(ObservationError) as caught:
        check_speech_jurisdiction(**{**_ACCEPT, "foreign_norm_binding": True})
    assert caught.value.code == "foreign_norm_refused"


def test_not_legal_advice_alone():
    with pytest.raises(ObservationError) as caught:
        check_speech_jurisdiction(**{**_ACCEPT, "treated_as_legal_advice": True})
    assert caught.value.code == "not_legal_advice"


def test_grid_refused_alone():
    with pytest.raises(ObservationError) as caught:
        check_speech_jurisdiction(**{**_ACCEPT, "own_grid_allowed": False})
    assert caught.value.code == "grid_refused"


def test_dishonest_claim_replaces_police_none():
    with pytest.raises(ObservationError) as caught:
        check_speech_jurisdiction(**{**_ACCEPT, "replaces_police": None})
    assert caught.value.code == "dishonest_claim"


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_speech_jurisdiction(False, False, False, True)
