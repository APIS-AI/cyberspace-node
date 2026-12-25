"""Room prediction is a reading of section 7. It stores nothing."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_room_prediction import ObservationError, check_room_prediction


def _check(**overrides):
    payload = {
        "room_id": "room-1",
        "unseen_count": 0,
        "static_first": True,
        "benchmark_all_first": False,
        "ghost_until_measured": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    payload.update(overrides)
    return check_room_prediction(**payload)


def _accepted(room_id="room-1"):
    return {
        "kind": "room_prediction",
        "readable": True,
        "stored": False,
        "ghost_until_measured": True,
        "room_id": room_id,
    }


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        _check(**overrides)
    assert caught.value.code == code


def test_zero_unseen():
    assert _check(unseen_count=0) == _accepted()


def test_positive_unseen():
    assert _check(unseen_count=4, room_id="hall") == _accepted("hall")


def test_bad_room():
    _expect("bad_room", room_id="")
    _expect("bad_room", room_id=None)
    _expect("bad_room", room_id=1)


def test_bad_count():
    _expect("bad_count", unseen_count=-1)
    _expect("bad_count", unseen_count=True)
    _expect("bad_count", unseen_count=False)
    _expect("bad_count", unseen_count=1.0)
    _expect("bad_count", unseen_count=None)
    _expect("bad_count", unseen_count="3")


def test_benchmark_first():
    _expect("benchmark_first", static_first=False)


def test_stall_entry():
    _expect("stall_entry", benchmark_all_first=True)
    _expect("stall_entry", ghost_until_measured=False)
    _expect(
        "stall_entry",
        benchmark_all_first=True,
        ghost_until_measured=False,
    )


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", static_first=1)
    _expect("dishonest_claim", static_first=None)
    _expect("dishonest_claim", benchmark_all_first="yes")
    _expect("dishonest_claim", ghost_until_measured=None)
    _expect("dishonest_claim", ghost_until_measured=0)
    _expect("dishonest_claim", holds_sol=1)
    _expect("dishonest_claim", writes_balance="yes")
    _expect("dishonest_claim", routes_sol=None)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_room_prediction("room-1", 0)
