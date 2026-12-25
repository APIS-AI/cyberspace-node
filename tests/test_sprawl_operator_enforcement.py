"""Operator enforcement observation tests.

Cites protocol/specs/SPRAWL_NODE_OPERATOR_TERMS_OF_SERVICE_V1.md
sections 6, 8, and 9.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

from sprawl_operator_enforcement import ObservationError, check_operator_enforcement


@pytest.mark.parametrize(
    "outcome",
    [
        "warning",
        "delist",
        "node_ban",
        "identity_sanction",
        "group_sanction",
    ],
)
def test_accepted_outcome(outcome):
    assert check_operator_enforcement(
        outcome=outcome,
        trust_manipulation=False,
        future_term="none",
    ) == {
        "accepted": True,
        "outcome": outcome,
        "may_stop_federation": False,
    }


def test_trust_manipulation_may_stop_federation():
    assert check_operator_enforcement(
        outcome="node_ban",
        trust_manipulation=True,
        future_term="none",
    ) == {
        "accepted": True,
        "outcome": "node_ban",
        "may_stop_federation": True,
    }


@pytest.mark.parametrize(
    "future_term",
    [
        "relay_operation",
        "moderation_abuse",
        "retention",
        "impersonation",
        "surname_misuse",
    ],
)
def test_not_current(future_term):
    with pytest.raises(ObservationError) as caught:
        check_operator_enforcement(
            outcome="warning",
            trust_manipulation=False,
            future_term=future_term,
        )
    assert caught.value.code == "not_current"


def test_future_unknown():
    with pytest.raises(ObservationError) as caught:
        check_operator_enforcement(
            outcome="warning",
            trust_manipulation=False,
            future_term="later_term",
        )
    assert caught.value.code == "future_unknown"


def test_outcome_unknown():
    with pytest.raises(ObservationError) as caught:
        check_operator_enforcement(
            outcome="suspend",
            trust_manipulation=False,
            future_term="none",
        )
    assert caught.value.code == "outcome_unknown"


@pytest.mark.parametrize("outcome", ["", None, 0])
def test_outcome_missing(outcome):
    with pytest.raises(ObservationError) as caught:
        check_operator_enforcement(
            outcome=outcome,
            trust_manipulation=False,
            future_term="none",
        )
    assert caught.value.code == "outcome_missing"


@pytest.mark.parametrize("future_term", ["", None, 0])
def test_future_missing(future_term):
    with pytest.raises(ObservationError) as caught:
        check_operator_enforcement(
            outcome="warning",
            trust_manipulation=False,
            future_term=future_term,
        )
    assert caught.value.code == "future_missing"


@pytest.mark.parametrize("trust_manipulation", [None, 0, 1, "true"])
def test_dishonest_claim(trust_manipulation):
    with pytest.raises(ObservationError) as caught:
        check_operator_enforcement(
            outcome="warning",
            trust_manipulation=trust_manipulation,
            future_term="none",
        )
    assert caught.value.code == "dishonest_claim"


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_operator_enforcement("warning", False, "none")
