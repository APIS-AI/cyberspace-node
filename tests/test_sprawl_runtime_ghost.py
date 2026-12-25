"""Runtime ghost observation tests.

protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3 Ghost Replacement:
reconnect by the same identity_id in the same room must invalidate the ghost
membership. Only one active membership per identity per room.

Presence and Liveness reconnect sentence: reconnect by a valid identity may
replace a stale ghost membership. The runtime does not require every transport
to use the same heartbeat source.

Observation only. The check does not replace a membership, does not store
anything, opens no file, socket, database, or clock, calls no Solana, and
returns no balance.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_runtime_ghost import ObservationError, check_runtime_ghost


def _observe(**overrides: object) -> dict:
    payload: dict[str, object] = {
        "same_identity": True,
        "same_room": True,
        "active_memberships": 1,
        "shared_heartbeat_required": False,
    }
    payload.update(overrides)
    return check_runtime_ghost(**payload)


def test_same_identity_same_room_invalidates() -> None:
    assert _observe() == {"accepted": True, "invalidated": True, "active": 1}


def test_same_identity_different_room_does_not_invalidate() -> None:
    observed = _observe(same_identity=True, same_room=False)
    assert observed["invalidated"] is False
    assert observed == {"accepted": True, "invalidated": False, "active": 1}


def test_different_identity_same_room_does_not_invalidate() -> None:
    observed = _observe(same_identity=False, same_room=True)
    assert observed["invalidated"] is False
    assert observed == {"accepted": True, "invalidated": False, "active": 1}


def test_different_identity_different_room_does_not_invalidate() -> None:
    observed = _observe(same_identity=False, same_room=False)
    assert observed["invalidated"] is False
    assert observed == {"accepted": True, "invalidated": False, "active": 1}


def test_active_zero_is_membership_not_unique() -> None:
    with pytest.raises(ObservationError) as caught:
        _observe(active_memberships=0)
    assert caught.value.code == "membership_not_unique"


def test_active_two_is_membership_not_unique() -> None:
    with pytest.raises(ObservationError) as caught:
        _observe(active_memberships=2)
    assert caught.value.code == "membership_not_unique"


def test_active_true_is_bad_count() -> None:
    with pytest.raises(ObservationError) as caught:
        _observe(active_memberships=True)
    assert caught.value.code == "bad_count"


def test_shared_heartbeat_required_is_heartbeat_not_required() -> None:
    with pytest.raises(ObservationError) as caught:
        _observe(shared_heartbeat_required=True)
    assert caught.value.code == "heartbeat_not_required"


def test_same_identity_one_is_dishonest_claim() -> None:
    with pytest.raises(ObservationError) as caught:
        _observe(same_identity=1)
    assert caught.value.code == "dishonest_claim"


def test_positional_arguments_raise_type_error() -> None:
    with pytest.raises(TypeError):
        check_runtime_ghost(True, True, 1, False)  # type: ignore[misc]
