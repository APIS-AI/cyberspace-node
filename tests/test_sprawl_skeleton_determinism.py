"""Tests for skeleton determinism observation, spec section 7.4."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

from sprawl_skeleton_determinism import ObservationError, check_skeleton_determinism


def test_stay_in_same_room():
    observed = check_skeleton_determinism(
        current_room="lobby",
        prior_room="lobby",
        transition=False,
        kind="ordinary",
    )
    assert observed == {
        "accepted": True,
        "current_room": "lobby",
        "prior_room": "lobby",
        "transition": False,
        "kind": "ordinary",
    }


def test_ordinary_room_change():
    observed = check_skeleton_determinism(
        current_room="hall",
        prior_room="lobby",
        transition=True,
        kind="ordinary",
    )
    assert observed == {
        "accepted": True,
        "current_room": "hall",
        "prior_room": "lobby",
        "transition": True,
        "kind": "ordinary",
    }


def test_portal_room_change():
    observed = check_skeleton_determinism(
        current_room="vault",
        prior_room="hall",
        transition=True,
        kind="portal",
    )
    assert observed == {
        "accepted": True,
        "current_room": "vault",
        "prior_room": "hall",
        "transition": True,
        "kind": "portal",
    }


def test_kind_unknown():
    with pytest.raises(ObservationError) as caught:
        check_skeleton_determinism(
            current_room="hall",
            prior_room="lobby",
            transition=True,
            kind="warp",
        )
    assert caught.value.code == "kind_unknown"


def test_kind_mismatch():
    with pytest.raises(ObservationError) as caught:
        check_skeleton_determinism(
            current_room="vault",
            prior_room="hall",
            transition=False,
            kind="portal",
        )
    assert caught.value.code == "kind_mismatch"


def test_no_transition():
    with pytest.raises(ObservationError) as caught:
        check_skeleton_determinism(
            current_room="lobby",
            prior_room="lobby",
            transition=True,
            kind="ordinary",
        )
    assert caught.value.code == "no_transition"


def test_transition_mismatch():
    with pytest.raises(ObservationError) as caught:
        check_skeleton_determinism(
            current_room="hall",
            prior_room="lobby",
            transition=False,
            kind="ordinary",
        )
    assert caught.value.code == "transition_mismatch"


@pytest.mark.parametrize(
    ("current_room", "prior_room"),
    [("", "lobby"), ("hall", ""), ("", "")],
)
def test_room_missing(current_room, prior_room):
    with pytest.raises(ObservationError) as caught:
        check_skeleton_determinism(
            current_room=current_room,
            prior_room=prior_room,
            transition=False,
            kind="ordinary",
        )
    assert caught.value.code == "room_missing"


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_skeleton_determinism("lobby", "lobby", False, "ordinary")
