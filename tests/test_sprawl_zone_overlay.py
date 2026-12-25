"""Zone overlay observation reads a plugin claim and stores nothing."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_zone_overlay import ObservationError, check_zone_overlay


def _call(**overrides):
    kwargs = {
        "zone_id": "zone-1",
        "plugin_overlay": True,
        "core_law": False,
        "core_depends": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    kwargs.update(overrides)
    return check_zone_overlay(**kwargs)


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        _call(**overrides)
    assert caught.value.code == code


def test_accept():
    result = _call()
    assert result == {
        "kind": "zone_overlay",
        "readable": True,
        "stored": False,
        "core_law": False,
        "zone_id": "zone-1",
    }
    assert "balance" not in result


def test_bad_zone_empty():
    _expect("bad_zone", zone_id="")


def test_bad_zone_not_text():
    _expect("bad_zone", zone_id=None)


def test_not_overlay():
    _expect("not_overlay", plugin_overlay=False)


def test_core_law():
    _expect("core_law", core_law=True)


def test_core_depends():
    _expect("core_depends", core_depends=True)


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
        check_zone_overlay("zone-1")
