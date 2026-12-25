"""Badge holder observation tests.

Cites protocol/specs/SPRAWL_NODE_OPERATOR_TERMS_OF_SERVICE_V1.md
section 3.2.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

from sprawl_badge_holder import ObservationError, check_badge_holder


def test_display_when_held():
    assert check_badge_holder(action="display", holds_badge=True) == {
        "accepted": True,
        "action": "display",
    }


@pytest.mark.parametrize("holds_badge", [True, False])
def test_hide(holds_badge):
    assert check_badge_holder(action="hide", holds_badge=holds_badge) == {
        "accepted": True,
        "action": "hide",
    }


def test_not_held():
    with pytest.raises(ObservationError) as caught:
        check_badge_holder(action="display", holds_badge=False)
    assert caught.value.code == "not_held"


@pytest.mark.parametrize(
    "action",
    ["self_award", "redefine_semantics", "edit_provenance"],
)
def test_holder_forbidden(action):
    with pytest.raises(ObservationError) as caught:
        check_badge_holder(action=action, holds_badge=True)
    assert caught.value.code == "holder_forbidden"


def test_action_unknown():
    with pytest.raises(ObservationError) as caught:
        check_badge_holder(action="mint", holds_badge=True)
    assert caught.value.code == "action_unknown"


@pytest.mark.parametrize("action", ["", None, 0])
def test_action_missing(action):
    with pytest.raises(ObservationError) as caught:
        check_badge_holder(action=action, holds_badge=True)
    assert caught.value.code == "action_missing"


@pytest.mark.parametrize("holds_badge", [None, 1, 0, "yes"])
def test_dishonest_claim(holds_badge):
    with pytest.raises(ObservationError) as caught:
        check_badge_holder(action="display", holds_badge=holds_badge)
    assert caught.value.code == "dishonest_claim"


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_badge_holder("display", True)
