import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_node_footprint import (
    ObservationError,
    check_node_footprint,
)


def _valid(**overrides):
    payload = {
        "node_id": "node-1",
        "grid_id": "apis",
        "horizontal_m": 256,
        "owned_vertical_m": 256,
        "air_m": 256,
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_node_footprint(**_valid(**overrides))
    assert caught.value.code == code


def test_apis_accept():
    result = check_node_footprint(**_valid(mapped=True))
    assert result == {
        "kind": "node_footprint",
        "readable": True,
        "stored": False,
        "exists_unmapped": True,
        "mapped": True,
        "node_id": "node-1",
        "grid_id": "apis",
    }
    assert "balance" not in result


def test_unmapped_apis_node():
    result = check_node_footprint(**_valid())
    assert result == {
        "kind": "node_footprint",
        "readable": True,
        "stored": False,
        "exists_unmapped": True,
        "mapped": False,
        "node_id": "node-1",
        "grid_id": "apis",
    }


def test_equal_positive_footprint():
    result = check_node_footprint(
        **_valid(
            grid_id="harbor",
            horizontal_m=64,
            owned_vertical_m=64,
            air_m=64,
        )
    )
    assert result == {
        "kind": "node_footprint",
        "readable": True,
        "stored": False,
        "exists_unmapped": True,
        "mapped": False,
        "node_id": "node-1",
        "grid_id": "harbor",
    }


def test_bad_node():
    _expect("bad_node", node_id="")
    _expect("bad_node", node_id=None)


def test_bad_grid():
    _expect("bad_grid", grid_id="")
    _expect("bad_grid", grid_id=None)


def test_bad_extent():
    _expect("bad_extent", horizontal_m=255)
    _expect("bad_extent", owned_vertical_m=0)
    _expect("bad_extent", air_m=512)
    _expect("bad_extent", air_m=513)
    _expect("bad_extent", horizontal_m=256.0)
    _expect("bad_extent", horizontal_m=True)


def test_arbitrary_footprint():
    _expect(
        "arbitrary_footprint",
        grid_id="harbor",
        horizontal_m=64,
        owned_vertical_m=32,
        air_m=64,
    )
    _expect(
        "arbitrary_footprint",
        grid_id="harbor",
        horizontal_m=0,
        owned_vertical_m=0,
        air_m=0,
    )
    _expect(
        "arbitrary_footprint",
        grid_id="harbor",
        horizontal_m=-8,
        owned_vertical_m=-8,
        air_m=-8,
    )
    _expect(
        "arbitrary_footprint",
        grid_id="harbor",
        horizontal_m=True,
        owned_vertical_m=True,
        air_m=True,
    )
    _expect(
        "arbitrary_footprint",
        grid_id="harbor",
        horizontal_m=1.0,
        owned_vertical_m=1.0,
        air_m=1.0,
    )


def test_map_required():
    _expect("map_required", map_required=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", holds_sol=1)
    _expect("dishonest_claim", writes_balance=None)
    _expect("dishonest_claim", routes_sol="no")
    _expect("dishonest_claim", mapped=1)
    _expect("dishonest_claim", map_required=0)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_node_footprint("node-1", "apis", 256, 256, 256)
