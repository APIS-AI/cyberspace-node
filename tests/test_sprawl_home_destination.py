"""Home destination observation reads a claim and moves nobody."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_home_destination import ObservationError, check_home_destination


_FORCED = (
    "kicked",
    "banned",
    "ejected",
    "node_failure",
    "out_of_bounds",
)


def _call(**overrides):
    kwargs = {
        "user_id": "user-1",
        "destination_id": "dest-home",
        "trigger": "anytime",
        "allowed": True,
        "go_home": True,
        "admin_only": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    kwargs.update(overrides)
    return check_home_destination(**kwargs)


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        _call(**overrides)
    assert caught.value.code == code


def _success(trigger, go_home):
    result = _call(trigger=trigger, go_home=go_home)
    assert result == {
        "kind": "home_destination",
        "readable": True,
        "stored": False,
        "admin_only": False,
        "trigger": trigger,
        "user_id": "user-1",
        "destination_id": "dest-home",
    }
    assert "balance" not in result


def test_anytime():
    _success("anytime", True)


@pytest.mark.parametrize("trigger", _FORCED)
def test_forced_trigger(trigger):
    _success(trigger, True)


def test_outside_room_go_home_false():
    _success("outside_room", False)


def test_bad_user_empty():
    _expect("bad_user", user_id="")


def test_bad_user_not_text():
    _expect("bad_user", user_id=None)


def test_bad_destination_empty():
    _expect("bad_destination", destination_id="")


def test_bad_destination_not_text():
    _expect("bad_destination", destination_id=None)


def test_forbidden_home():
    _expect("forbidden_home", allowed=False)


def test_bad_trigger():
    _expect("bad_trigger", trigger="eject")


def test_anytime_admin_only():
    _expect("admin_only", trigger="anytime", admin_only=True)


def test_anytime_not_home():
    _expect("not_home", trigger="anytime", go_home=False)


@pytest.mark.parametrize("trigger", _FORCED)
def test_forced_stay_outside(trigger):
    _expect("stay_outside", trigger=trigger, go_home=False)


@pytest.mark.parametrize("trigger", _FORCED)
def test_forced_admin_only(trigger):
    _expect("admin_only", trigger=trigger, admin_only=True)


def test_outside_room_eject():
    _expect("outside_room_eject", trigger="outside_room", go_home=True)


def test_outside_room_admin_only():
    _expect("admin_only", trigger="outside_room", go_home=False, admin_only=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", holds_sol="yes")


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_home_destination("user-1", "dest-home", "anytime")
