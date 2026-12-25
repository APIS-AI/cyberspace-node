"""Speech sovereignty observation tests.

Cites protocol/specs/SPRAWL_CANONICAL_SPEECH_AND_GRID_POLICY_V1.md
section 5.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

from sprawl_speech_sovereignty import ObservationError, check_speech_sovereignty


@pytest.mark.parametrize(
    "local_policy",
    [
        "stricter",
        "own_client",
        "own_plugins",
        "paid_relay",
    ],
)
def test_accepted_local_policy(local_policy):
    assert check_speech_sovereignty(
        local_policy=local_policy,
        claims_universal_safe_space=False,
        foreign_network=False,
    ) == {
        "accepted": True,
        "local_policy": local_policy,
    }


def test_foreign_not_bound():
    with pytest.raises(ObservationError) as caught:
        check_speech_sovereignty(
            local_policy="stricter",
            claims_universal_safe_space=False,
            foreign_network=True,
        )
    assert caught.value.code == "foreign_not_bound"


def test_safe_space_refused():
    with pytest.raises(ObservationError) as caught:
        check_speech_sovereignty(
            local_policy="stricter",
            claims_universal_safe_space=True,
            foreign_network=False,
        )
    assert caught.value.code == "safe_space_refused"


def test_sovereignty_refused():
    with pytest.raises(ObservationError) as caught:
        check_speech_sovereignty(
            local_policy="canonical_values_required",
            claims_universal_safe_space=False,
            foreign_network=False,
        )
    assert caught.value.code == "sovereignty_refused"


def test_local_policy_unknown():
    with pytest.raises(ObservationError) as caught:
        check_speech_sovereignty(
            local_policy="open",
            claims_universal_safe_space=False,
            foreign_network=False,
        )
    assert caught.value.code == "local_policy_unknown"


@pytest.mark.parametrize("local_policy", ["", None])
def test_local_policy_missing(local_policy):
    with pytest.raises(ObservationError) as caught:
        check_speech_sovereignty(
            local_policy=local_policy,
            claims_universal_safe_space=False,
            foreign_network=False,
        )
    assert caught.value.code == "local_policy_missing"


def test_dishonest_claim():
    with pytest.raises(ObservationError) as caught:
        check_speech_sovereignty(
            local_policy="stricter",
            claims_universal_safe_space=None,
            foreign_network=False,
        )
    assert caught.value.code == "dishonest_claim"


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_speech_sovereignty("stricter", False, False)
