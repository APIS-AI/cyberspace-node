import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_registry_boundary import (
    ObservationError,
    check_registry_boundary,
)


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_registry_boundary(**overrides)
    assert caught.value.code == code


def test_honest_call():
    result = check_registry_boundary()
    assert result == {
        "kind": "registry_boundary",
        "readable": True,
        "stored": False,
        "issues_login": False,
        "names_are_proof": False,
        "standalone": True,
    }


def test_session_token():
    _expect("session_token", issues_session_token=True)


def test_room_membership():
    _expect("room_membership", tracks_room_membership=True)


def test_routes_messages():
    _expect("routes_messages", routes_messages=True)


def test_runs_plugins():
    _expect("runs_plugins", runs_plugins=True)


def test_world_location():
    _expect("world_location", tracks_world_location=True)


def test_private_key():
    _expect("private_key", private_key_local=False)


def test_name_as_proof():
    _expect("name_as_proof", names_are_proof=True)


def test_requires_klaw():
    _expect("requires_klaw", requires_klaw=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", holds_sol=1)
    _expect("dishonest_claim", issues_session_token="yes")
    _expect("dishonest_claim", private_key_local=None)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_registry_boundary(False)
