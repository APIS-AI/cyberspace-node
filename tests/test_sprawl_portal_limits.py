import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_portal_limits import (
    ObservationError,
    check_portal_limits,
)


def _valid(**overrides):
    payload = {
        "portal_id": "portal-1",
        "cooldown_a": 2,
        "cooldown_b": 9,
        "capacity_a": "unlimited",
        "capacity_b": "single_file",
        "effective_cooldown": 9,
        "effective_capacity": "single_file",
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_portal_limits(**_valid(**overrides))
    assert caught.value.code == code


def _success(**overrides):
    payload = _valid(**overrides)
    result = check_portal_limits(**payload)
    assert result == {
        "kind": "portal_limits",
        "readable": True,
        "stored": False,
        "balance": False,
        "portal_id": payload["portal_id"],
        "effective_cooldown": payload["effective_cooldown"],
        "effective_capacity": payload["effective_capacity"],
    }
    return result


def test_longer_cooldown():
    _success()
    _success(cooldown_a=9, cooldown_b=2, effective_cooldown=9)
    _success(cooldown_a=0, cooldown_b=1, effective_cooldown=1)


@pytest.mark.parametrize(
    ("capacity_a", "capacity_b", "effective_capacity"),
    [
        ("unlimited", "single_file", "single_file"),
        ("single_file", "unlimited", "single_file"),
        ("unlimited", "bounded_count", "bounded_count"),
        ("bounded_count", "unlimited", "bounded_count"),
        ("single_file", "bounded_count", "bounded_count"),
        ("bounded_count", "single_file", "bounded_count"),
    ],
)
def test_stricter_capacity(capacity_a, capacity_b, effective_capacity):
    _success(
        capacity_a=capacity_a,
        capacity_b=capacity_b,
        effective_capacity=effective_capacity,
    )


@pytest.mark.parametrize("capacity", ["unlimited", "single_file", "bounded_count"])
def test_equal_ends(capacity):
    _success(
        cooldown_a=4,
        cooldown_b=4,
        capacity_a=capacity,
        capacity_b=capacity,
        effective_cooldown=4,
        effective_capacity=capacity,
    )


def test_fee_on_sight_false():
    result = _success(fee_on_sight=False)
    assert result["balance"] is False
    assert result["stored"] is False


def test_fee_on_sight():
    _expect("fee_on_sight", fee_on_sight=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", holds_sol=1)


def test_cooldown_bool_is_dishonest():
    _expect("dishonest_claim", cooldown_a=True)
    _expect("dishonest_claim", cooldown_b=False)


def test_bad_portal():
    _expect("bad_portal", portal_id="")


def test_bad_cooldown():
    _expect("bad_cooldown", cooldown_a=-1)
    _expect("bad_cooldown", cooldown_b=1.5)


def test_bad_capacity():
    _expect("bad_capacity", capacity_a="open")


def test_shorter_cooldown():
    _expect("shorter_cooldown", effective_cooldown=2)


def test_looser_capacity():
    _expect("looser_capacity", effective_capacity="unlimited")


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_portal_limits(
            "portal-1",
            0,
            0,
            "unlimited",
            "unlimited",
            0,
            "unlimited",
        )
