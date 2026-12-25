"""Badge operator observation tests.

Cites protocol/specs/SPRAWL_NODE_OPERATOR_TERMS_OF_SERVICE_V1.md
section 3.1.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

from sprawl_badge_operator import ObservationError, check_badge_operator


def test_display_granted():
    assert check_badge_operator(action="display_granted") == {
        "accepted": True,
        "action": "display_granted",
    }


@pytest.mark.parametrize(
    "action",
    [
        "mint_fake",
        "alter_meaning",
        "display_ungranted",
        "suppress_provenance",
        "present_local_as_canonical",
    ],
)
def test_operator_forbidden(action):
    with pytest.raises(ObservationError) as caught:
        check_badge_operator(action=action)
    assert caught.value.code == "operator_forbidden"


def test_action_unknown():
    with pytest.raises(ObservationError) as caught:
        check_badge_operator(action="rent_shield")
    assert caught.value.code == "action_unknown"


@pytest.mark.parametrize("action", ["", None])
def test_action_missing(action):
    with pytest.raises(ObservationError) as caught:
        check_badge_operator(action=action)
    assert caught.value.code == "action_missing"


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_badge_operator("display_granted")
