import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_client_storage import (
    ObservationError,
    check_client_storage,
)


_ACCEPTED = {
    "kind": "client_storage",
    "readable": True,
    "stored": False,
    "authority": False,
    "separate": True,
}

_CLASSES = (
    "local_identity",
    "endpoint",
    "session",
    "subscription",
    "inbox",
    "plugin_metadata",
)


def _valid(**overrides):
    payload = {
        "home": "SPRAWL_CLIENT_HOME",
        "record_class": "local_identity",
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_client_storage(**_valid(**overrides))
    assert caught.value.code == code


def test_accepted():
    result = check_client_storage(**_valid())
    assert result == _ACCEPTED


def test_each_record_class_names_only():
    for record_class in _CLASSES:
        result = check_client_storage(**_valid(record_class=record_class))
        assert result == _ACCEPTED
        assert result["stored"] is False
        assert result["authority"] is False
        assert result["separate"] is True


def test_bad_home():
    _expect("bad_home", home="")
    _expect("bad_home", home="node")
    _expect("bad_home", home="sprawl_client_home")
    _expect("bad_home", home=None)


def test_bad_class():
    _expect("bad_class", record_class="")
    _expect("bad_class", record_class="identity")
    _expect("bad_class", record_class="local_identities")
    _expect("bad_class", record_class=None)


def test_protocol_authority():
    _expect("protocol_authority", protocol_authority=True)


def test_registry_internals():
    _expect("registry_internals", registry_internals=True)


def test_room_authority():
    _expect("room_authority", room_authority=True)


def test_private_key():
    _expect("private_key", includes_private_key=True)


def test_unbounded():
    _expect("unbounded", unbounded=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", holds_sol=1)
    _expect("dishonest_claim", protocol_authority=None)
    _expect("dishonest_claim", unbounded="yes")
    _expect("dishonest_claim", includes_private_key=0)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_client_storage("SPRAWL_CLIENT_HOME", "inbox")
