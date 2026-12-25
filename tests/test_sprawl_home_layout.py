"""SPRAWL_HOME layout observation reads a claim and creates nothing."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_home_layout import ObservationError, check_home_layout


def _call(**overrides):
    kwargs = {
        "sprawl_home": "/obs/sprawl-home",
        "has_keys": True,
        "has_registry": True,
        "has_runtime": True,
        "has_logs": True,
        "has_rooms": True,
        "private_key_under_registry": False,
        "creates_directories": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    kwargs.update(overrides)
    return check_home_layout(**kwargs)


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        _call(**overrides)
    assert caught.value.code == code


def test_accept_home_layout():
    home = "/obs/sprawl-home"
    result = _call(sprawl_home=home)
    assert result == {
        "kind": "home_layout",
        "readable": True,
        "stored": False,
        "created": False,
        "registry_db": "registry/registry.sqlite",
        "runtime_db": "runtime/runtime.sqlite",
        "private_key_name": "keys/node.key",
        "public_key_name": "keys/node.pub",
    }
    assert all(home not in value for value in result.values() if isinstance(value, str))
    assert not result["private_key_name"].startswith("registry")


def test_missing_keys():
    _expect("missing_dir", has_keys=False)


def test_missing_registry():
    _expect("missing_dir", has_registry=False)


def test_missing_runtime():
    _expect("missing_dir", has_runtime=False)


def test_missing_logs():
    _expect("missing_dir", has_logs=False)


def test_missing_rooms():
    _expect("missing_dir", has_rooms=False)


def test_bad_home_empty():
    _expect("bad_home", sprawl_home="")


def test_bad_home_not_string():
    _expect("bad_home", sprawl_home=None)


def test_private_key():
    _expect("private_key", private_key_under_registry=True)


def test_creates_directory():
    _expect("creates_directory", creates_directories=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", holds_sol=None)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_home_layout("/obs/sprawl-home", True, True, True, True, True)
