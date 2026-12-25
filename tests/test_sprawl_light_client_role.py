import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_light_client_role import (
    ObservationError,
    check_light_client_role,
)


def _valid(**overrides):
    payload = {
        "runs_without_klaw": True,
        "headless": True,
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_light_client_role(**_valid(**overrides))
    assert caught.value.code == code


def test_accepted():
    result = check_light_client_role(**_valid())
    assert result == {
        "kind": "light_client_role",
        "readable": True,
        "stored": False,
        "standalone": True,
    }


def test_requires_klaw():
    _expect("requires_klaw", runs_without_klaw=False)


def test_requires_gui():
    _expect("requires_gui", headless=False)


def test_coupled():
    _expect("coupled", coupled_to_platform=True)


def test_renders_world():
    _expect("renders_world", renders_world=True)


def test_interprets_objects():
    _expect("interprets_objects", interprets_objects=True)


def test_enforces_economy():
    _expect("enforces_economy", enforces_economy=True)


def test_simulates_physics():
    _expect("simulates_physics", simulates_physics=True)


def test_registry_authority():
    _expect("registry_authority", registry_authority=True)


def test_invented_command():
    _expect("invented_command", invents_world_command=True)


def test_klaw_replaces():
    _expect("klaw_replaces", klaw_replaces_client=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", holds_sol=1)
    _expect("dishonest_claim", runs_without_klaw=1)
    _expect("dishonest_claim", headless=None)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_light_client_role(True, True)
