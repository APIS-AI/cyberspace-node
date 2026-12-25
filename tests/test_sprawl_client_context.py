import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_client_context import (
    ObservationError,
    check_client_context,
)


_ACCEPTED = {
    "kind": "client_context",
    "readable": True,
    "stored": False,
    "canonical": False,
}

_FIELDS = (
    "session_id",
    "pty_id",
    "participant_binding",
    "cached_room",
    "plugin_state",
)


def _valid(**overrides):
    payload = {
        "client_context_ref": "ctx-opaque-1",
        "local_fields": _FIELDS,
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_client_context(**_valid(**overrides))
    assert caught.value.code == code


def test_accepted():
    result = check_client_context(**_valid())
    assert result == _ACCEPTED
    assert result["stored"] is False
    assert result["canonical"] is False


def test_each_local_field_stays_local():
    for field in _FIELDS:
        result = check_client_context(**_valid(local_fields=(field,)))
        assert result == _ACCEPTED
    result = check_client_context(**_valid(local_fields=()))
    assert result == _ACCEPTED


def test_bad_ref():
    _expect("bad_ref", client_context_ref="")
    _expect("bad_ref", client_context_ref=None)
    _expect("bad_ref", client_context_ref=1)


def test_bad_field():
    _expect("bad_field", local_fields=("session_id", "klaw_session"))
    _expect("bad_field", local_fields=("identity_id",))
    _expect("bad_field", local_fields=("pty",))
    _expect("bad_field", local_fields=["session_id"])
    _expect("bad_field", local_fields="session_id")
    _expect("bad_field", local_fields=None)


def test_klaw_session():
    _expect("klaw_session", leaks_klaw_session=True)


def test_canonical_leak():
    _expect("canonical_leak", treats_local_as_canonical=True)


def test_protocol_fork():
    _expect("protocol_fork", klaw_is_protocol=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_private_key():
    _expect("private_key", includes_private_key=True)


def test_dishonest_claim():
    _expect("dishonest_claim", holds_sol=1)
    _expect("dishonest_claim", writes_balance=None)
    _expect("dishonest_claim", routes_sol="yes")
    _expect("dishonest_claim", includes_private_key=0)
    _expect("dishonest_claim", leaks_klaw_session=1)
    _expect("dishonest_claim", treats_local_as_canonical=None)
    _expect("dishonest_claim", klaw_is_protocol="yes")


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_client_context("ctx-opaque-1", _FIELDS)
