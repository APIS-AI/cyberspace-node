"""Skeleton portal observation tests."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

from sprawl_skeleton_portal import ObservationError, check_skeleton_portal


def _kwargs(**overrides):
    kwargs = {
        "portal_id": "portal-1",
        "portal_pair_id": "pair-1",
        "source_room_id": "room-a",
        "destination_ref": "room-b",
        "source_anchor": "east",
        "destination_anchor": "west",
        "shape_type": "door",
        "shape_payload": "matched",
        "activation_state": "active",
        "access_mode": "open",
        "status": "placed",
        "boundary_passable": True,
        "both_ends_placed": True,
        "destination_open": True,
        "crossing": "portal",
    }
    kwargs.update(overrides)
    return kwargs


def _observe(**overrides):
    return check_skeleton_portal(**_kwargs(**overrides))


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        _observe(**overrides)
    assert caught.value.code == code


def test_passable_boundary():
    observed = _observe(crossing="passable_boundary", boundary_passable=True)
    assert observed == {
        "accepted": True,
        "crossing": "passable_boundary",
        "portal_id": "portal-1",
    }


def test_valid_portal():
    observed = _observe(crossing="portal")
    assert observed == {
        "accepted": True,
        "crossing": "portal",
        "portal_id": "portal-1",
    }


def test_adjacency_not_traversal():
    _expect("adjacency_not_traversal", crossing="adjacent")


def test_pair_incomplete():
    _expect("pair_incomplete", crossing="portal", both_ends_placed=False)


def test_portal_inactive():
    _expect("portal_inactive", crossing="portal", activation_state="inactive")


def test_portal_access_denied():
    _expect("portal_access_denied", crossing="portal", access_mode="denied")


def test_destination_blocked():
    _expect("destination_blocked", crossing="portal", destination_open=False)


def test_field_missing():
    _expect("field_missing", portal_id="")


def test_crossing_unknown():
    _expect("crossing_unknown", crossing="teleport")


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_skeleton_portal("portal-1")
