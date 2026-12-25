import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_avatar_collision import (
    ObservationError,
    check_avatar_collision,
)


_MODES = (
    "avatars_pass_through",
    "avatars_collide",
)


def _valid(**overrides):
    payload = {
        "room_id": "room-uuid",
        "mode": "avatars_pass_through",
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_avatar_collision(**_valid(**overrides))
    assert caught.value.code == code


def _observation(**overrides):
    result = {
        "kind": "avatar_collision",
        "readable": True,
        "stored": False,
        "objects": False,
        "mode": "avatars_pass_through",
        "room_id": "room-uuid",
    }
    result.update(overrides)
    return result


def test_pass_through():
    result = check_avatar_collision(**_valid())
    assert result == _observation()
    assert "balance" not in result


def test_collide():
    result = check_avatar_collision(**_valid(mode="avatars_collide"))
    assert result == _observation(mode="avatars_collide")


def test_bad_room():
    _expect("bad_room", room_id="")
    _expect("bad_room", room_id=None)
    _expect("bad_room", room_id=1)
    for mode in _MODES:
        _expect("bad_room", mode=mode, room_id="")


def test_bad_mode():
    _expect("bad_mode", mode="")
    _expect("bad_mode", mode=None)
    _expect("bad_mode", mode="collide")
    _expect("bad_mode", mode="avatars_pass_through ")
    _expect("bad_mode", mode="AVATARS_COLLIDE")


def test_object_collision():
    for mode in _MODES:
        _expect("object_collision", mode=mode, object_collision=True)


def test_holds_sol():
    for mode in _MODES:
        _expect("holds_sol", mode=mode, holds_sol=True)


def test_writes_balance():
    for mode in _MODES:
        _expect("writes_balance", mode=mode, writes_balance=True)


def test_routes_sol():
    for mode in _MODES:
        _expect("routes_sol", mode=mode, routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", object_collision=1)
    _expect("dishonest_claim", holds_sol="yes")
    _expect("dishonest_claim", writes_balance=None)
    _expect("dishonest_claim", routes_sol=0)


def test_explicit_false_flags():
    result = check_avatar_collision(
        **_valid(
            object_collision=False,
            holds_sol=False,
            writes_balance=False,
            routes_sol=False,
        )
    )
    assert result == _observation()


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_avatar_collision("room-uuid", "avatars_pass_through")
