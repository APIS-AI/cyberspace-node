import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_inventory_home import (
    ObservationError,
    check_inventory_home,
)


def _valid(**overrides):
    payload = {
        "subject_id": "subject-1",
        "home_id": "home-1",
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_inventory_home(**_valid(**overrides))
    assert caught.value.code == code


def test_accepted():
    result = check_inventory_home(**_valid())
    assert result == {
        "kind": "inventory_home",
        "readable": True,
        "stored": False,
        "canonical": True,
        "durable": True,
        "subject_id": "subject-1",
        "home_id": "home-1",
    }
    assert "balance" not in result


def test_bad_subject():
    _expect("bad_subject", subject_id="")


def test_bad_home():
    _expect("bad_home", home_id="")


def test_world_default():
    _expect("world_default", world_default=True)


def test_collapsed_roles():
    _expect("collapsed_roles", collapses_roles=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", holds_sol=1)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_inventory_home("subject-1", "home-1")
