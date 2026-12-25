import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_map_visibility import (
    ObservationError,
    check_map_visibility,
)


def _valid(**overrides):
    payload = {
        "node_id": "node-1",
        "scope": "all",
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_map_visibility(**_valid(**overrides))
    assert caught.value.code == code


def _accepted(**overrides):
    payload = _valid(**overrides)
    result = check_map_visibility(**payload)
    assert result == {
        "kind": "map_visibility",
        "readable": True,
        "stored": False,
        "renderer": False,
        "fog": False,
        "node_id": payload["node_id"],
        "scope": payload["scope"],
    }
    assert "balance" not in result


def test_scope_all():
    _accepted(scope="all")


def test_scope_group():
    _accepted(scope="group", group_id="group-1")


def test_scope_owner():
    _accepted(scope="owner", owner_id="owner-1")


def test_bad_node():
    _expect("bad_node", node_id="")


def test_bad_scope():
    _expect("bad_scope", scope="parcel")


def test_missing_group():
    _expect("missing_group", scope="group")


def test_missing_owner():
    _expect("missing_owner", scope="owner")


def test_dishonest_group_id():
    _expect("dishonest_claim", group_id="")


def test_core_renderer():
    _expect("core_renderer", core_renders=True)


def test_fog_core():
    _expect("fog_core", fog_of_war=True)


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
        check_map_visibility("node-1", "all")
