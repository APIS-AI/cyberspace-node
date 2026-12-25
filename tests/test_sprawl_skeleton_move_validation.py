"""Tests for skeleton move-validation observation (spec section 7.3)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

from sprawl_skeleton_move_validation import (  # noqa: E402
    ObservationError,
    check_skeleton_move_validation,
)


_REFUSALS = (
    ("out_of_bounds", "target exits node bounds"),
    ("blocked", "target enters blocked room or parcel geometry"),
    ("boundary_denied", "topology or access policy disallows the crossing"),
    (
        "portal_unusable",
        "portal is inactive, inaccessible, or incompletely placed",
    ),
    ("room_denied", "participant may not occupy the room"),
)


def test_accept_without_reason():
    observed = check_skeleton_move_validation(outcome="accepted")
    assert observed == {"accepted": True, "outcome": "accepted"}


def test_accept_reason_none():
    observed = check_skeleton_move_validation(outcome="accepted", reason=None)
    assert observed == {"accepted": True, "outcome": "accepted"}


@pytest.mark.parametrize(("outcome", "reason"), _REFUSALS)
def test_refusal_with_reason(outcome, reason):
    with pytest.raises(ObservationError) as caught:
        check_skeleton_move_validation(outcome=outcome, reason=reason)
    assert caught.value.code == outcome
    assert str(caught.value) == outcome


@pytest.mark.parametrize(("outcome", "_reason"), _REFUSALS)
def test_refusal_without_reason(outcome, _reason):
    with pytest.raises(ObservationError) as caught:
        check_skeleton_move_validation(outcome=outcome)
    assert caught.value.code == "reason_missing"


@pytest.mark.parametrize(("outcome", "_reason"), _REFUSALS)
def test_refusal_empty_reason(outcome, _reason):
    with pytest.raises(ObservationError) as caught:
        check_skeleton_move_validation(outcome=outcome, reason="")
    assert caught.value.code == "reason_missing"


def test_reason_unexpected():
    with pytest.raises(ObservationError) as caught:
        check_skeleton_move_validation(
            outcome="accepted",
            reason="target exits node bounds",
        )
    assert caught.value.code == "reason_unexpected"


def test_outcome_unknown():
    with pytest.raises(ObservationError) as caught:
        check_skeleton_move_validation(outcome="teleported")
    assert caught.value.code == "outcome_unknown"


def test_outcome_missing():
    with pytest.raises(ObservationError) as caught:
        check_skeleton_move_validation(outcome="")
    assert caught.value.code == "outcome_missing"


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_skeleton_move_validation("accepted")
