"""Operator standing observation tests.

Cites protocol/specs/SPRAWL_NODE_OPERATOR_TERMS_OF_SERVICE_V1.md
sections 1, 2, and 7.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

from sprawl_operator_standing import ObservationError, check_operator_standing


def test_canonical_conditional():
    assert check_operator_standing(scope="canonical", subject_to_terms=True) == {
        "accepted": True,
        "scope": "canonical",
        "standing": "conditional",
    }


@pytest.mark.parametrize(
    "scope",
    [
        "private_node",
        "private_fork",
        "noncanonical_client",
    ],
)
def test_uncontrolled_scope(scope):
    assert check_operator_standing(scope=scope, subject_to_terms=False) == {
        "accepted": True,
        "scope": scope,
        "standing": "uncontrolled",
    }


def test_canonical_standing_mismatch():
    with pytest.raises(ObservationError) as caught:
        check_operator_standing(scope="canonical", subject_to_terms=False)
    assert caught.value.code == "standing_mismatch"


@pytest.mark.parametrize(
    "scope",
    [
        "private_node",
        "private_fork",
        "noncanonical_client",
    ],
)
def test_uncontrolled_standing_mismatch(scope):
    with pytest.raises(ObservationError) as caught:
        check_operator_standing(scope=scope, subject_to_terms=True)
    assert caught.value.code == "standing_mismatch"


def test_scope_unknown_relay():
    with pytest.raises(ObservationError) as caught:
        check_operator_standing(scope="relay", subject_to_terms=False)
    assert caught.value.code == "scope_unknown"


@pytest.mark.parametrize("scope", ["", None])
def test_scope_missing(scope):
    with pytest.raises(ObservationError) as caught:
        check_operator_standing(scope=scope, subject_to_terms=True)
    assert caught.value.code == "scope_missing"


def test_dishonest_claim():
    with pytest.raises(ObservationError) as caught:
        check_operator_standing(scope="canonical", subject_to_terms=1)
    assert caught.value.code == "dishonest_claim"


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_operator_standing("canonical", True)
