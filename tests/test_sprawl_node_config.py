"""Node config is an observation. It does not read or apply a config file."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_node_config import ObservationError, check_node_config

_HOME = "/var/lib/cyberspace-node"
_SECRET = _HOME + "/keys/node.key"


def _config(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "node_id": "node-1",
        "display_name": "Node One",
        "description": "A personal node",
        "endpoint": "wss://node.example/sprawl",
        "default_entry_target": "parcel-main",
        "anonymity_policy": "pseudonymous",
        "headless": False,
        "public_access_mode": "direct",
        "relay_mode": "none",
        "sprawl_home": _HOME,
        "registry_db": _HOME + "/registry/registry.sqlite",
        "runtime_db": _HOME + "/runtime/runtime.sqlite",
        "logs_dir": _HOME + "/logs",
        "rooms_dir": _HOME + "/rooms",
        "node_private_key": _SECRET,
        "node_public_key": _HOME + "/keys/node.pub",
        "archive_completed_rooms": False,
        "log_public_chat": True,
        "log_private_dm_bodies": False,
        "room_relay": False,
        "artifact_store": False,
        "directory_advertise": True,
        "registry_mode": "canonical",
        "canonical_registry_url": "https://registry.example/sprawl",
        "directory_validation_cache_ttl_seconds": 60,
    }
    base.update(overrides)
    return base


def _seen(public_access_mode: str, relay_mode: str) -> dict[str, object]:
    return {
        "kind": "node_config",
        "readable": True,
        "stored": False,
        "applied": False,
        "public_access_mode": public_access_mode,
        "relay_mode": relay_mode,
        "private_key_path_named": True,
    }


def _refuses(code: str, **kwargs: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_node_config(**kwargs)
    assert caught.value.code == code
    assert str(caught.value) == code


def test_direct_none_config() -> None:
    seen = check_node_config(**_config())
    assert seen == _seen("direct", "none")
    assert seen["readable"] is True
    assert seen["stored"] is False
    assert seen["applied"] is False
    assert seen["private_key_path_named"] is True
    assert "node_private_key" not in seen
    assert _SECRET not in seen.values()
    assert "warning" not in seen


def test_relay_only_comm_config() -> None:
    seen = check_node_config(
        **_config(
            public_access_mode="relay_only",
            relay_mode="comm",
            headless=True,
            directory_validation_cache_ttl_seconds=0,
            holds_sol=False,
            writes_balance=False,
            routes_sol=False,
        )
    )
    assert seen == _seen("relay_only", "comm")
    assert _SECRET not in seen.values()


def test_bad_field() -> None:
    _refuses("bad_field", **_config(node_id=""))
    _refuses("bad_field", **_config(display_name=None))
    _refuses("bad_field", **_config(description=1))
    _refuses("bad_field", **_config(endpoint=""))
    _refuses("bad_field", **_config(default_entry_target=""))
    _refuses("bad_field", **_config(anonymity_policy=""))
    _refuses("bad_field", **_config(sprawl_home=""))
    _refuses("bad_field", **_config(registry_db=""))
    _refuses("bad_field", **_config(runtime_db=""))
    _refuses("bad_field", **_config(logs_dir=""))
    _refuses("bad_field", **_config(rooms_dir=""))
    _refuses("bad_field", **_config(node_private_key=""))
    _refuses("bad_field", **_config(node_public_key=""))
    _refuses("bad_field", **_config(registry_mode=""))
    _refuses("bad_field", **_config(canonical_registry_url=""))
    _refuses("bad_field", **_config(headless="yes"))
    _refuses("bad_field", **_config(archive_completed_rooms=1))
    _refuses("bad_field", **_config(log_public_chat=None))
    _refuses("bad_field", **_config(room_relay="on"))
    _refuses("bad_field", **_config(artifact_store=0))
    _refuses("bad_field", **_config(directory_advertise="true"))


def test_bad_access_mode_and_bad_relay_mode() -> None:
    _refuses("bad_access_mode", **_config(public_access_mode="public"))
    _refuses("bad_access_mode", **_config(public_access_mode=""))
    _refuses("bad_access_mode", **_config(public_access_mode=None))
    _refuses("bad_relay_mode", **_config(relay_mode="full"))
    _refuses("bad_relay_mode", **_config(relay_mode=""))
    _refuses("bad_relay_mode", **_config(relay_mode=None))


def test_dm_body() -> None:
    _refuses("dm_body", **_config(log_private_dm_bodies=True))
    _refuses("dm_body", **_config(log_private_dm_bodies=1))
    _refuses("dm_body", **_config(log_private_dm_bodies=None))


def test_bad_ttl() -> None:
    _refuses("bad_ttl", **_config(directory_validation_cache_ttl_seconds=-1))
    _refuses("bad_ttl", **_config(directory_validation_cache_ttl_seconds=True))
    _refuses("bad_ttl", **_config(directory_validation_cache_ttl_seconds=False))
    _refuses("bad_ttl", **_config(directory_validation_cache_ttl_seconds=1.0))
    _refuses("bad_ttl", **_config(directory_validation_cache_ttl_seconds="60"))


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_sol_flag(flag: str) -> None:
    _refuses(flag, **_config(**{flag: True}))


def test_non_bool_sol_flag() -> None:
    _refuses("dishonest_claim", **_config(holds_sol=1))
    _refuses("dishonest_claim", **_config(writes_balance="no"))
    _refuses("dishonest_claim", **_config(routes_sol=None))


def test_positional_call_is_type_error() -> None:
    with pytest.raises(TypeError):
        check_node_config("node-1")  # type: ignore[misc]
