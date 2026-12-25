"""Observation checks for the outer relay envelope. Nothing is forwarded."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

from sprawl_relay_outer import ObservationError, check_relay_outer


def _ok(**overrides):
    payload = {
        "relay_session_id": "relay-sess-1",
        "destination_node_id": "node-1",
        "ttl": "60",
        "nonce": "nonce-1",
        "byte_count": 128,
        "expired": False,
        "replayed": False,
        "malformed": False,
        "decrypt_required": False,
        "identity_id": None,
        "room_id": None,
        "dm_target": None,
        "plaintext": None,
        "inner_opaque": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    payload.update(overrides)
    return check_relay_outer(**payload)


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        _ok(**overrides)
    assert caught.value.code == code
    assert str(caught.value) == code


def test_clean_outer_envelope():
    result = _ok()
    assert result == {
        "kind": "relay_outer",
        "readable": True,
        "stored": False,
        "forwarded": False,
        "inner_opaque": True,
        "relay_session_id": "relay-sess-1",
        "destination_node_id": "node-1",
    }
    for hidden in ("nonce", "plaintext", "identity_id", "room_id", "dm_target", "ttl"):
        assert hidden not in result


def test_byte_count_bounds_pass():
    assert _ok(byte_count=0)["stored"] is False
    assert _ok(byte_count=65536)["forwarded"] is False


@pytest.mark.parametrize(
    "field",
    ["relay_session_id", "destination_node_id", "ttl", "nonce"],
)
@pytest.mark.parametrize("bad", ["", None, 0])
def test_field_missing(field, bad):
    _expect("field_missing", **{field: bad})


def test_size_cap():
    _expect("size_cap", byte_count=65537)


@pytest.mark.parametrize("bad", [-1, 1.5, "12", None, True, False])
def test_bad_count(bad):
    _expect("bad_count", byte_count=bad)


def test_expired():
    _expect("expired", expired=True)


def test_replay():
    _expect("replay", replayed=True)


def test_malformed():
    _expect("malformed", malformed=True, decrypt_required=False)


def test_decrypt_before_reject():
    _expect("decrypt_before_reject", malformed=True, decrypt_required=True)


def test_well_formed_decrypt_flag_does_not_refuse():
    result = _ok(decrypt_required=True, malformed=False)
    assert result["kind"] == "relay_outer"
    assert result["forwarded"] is False


@pytest.mark.parametrize(
    "field",
    ["identity_id", "room_id", "dm_target", "plaintext"],
)
def test_inner_visible(field):
    _expect("inner_visible", **{field: "secret"})


def test_empty_inner_fields_stay_opaque():
    result = _ok(identity_id="", room_id="", dm_target="", plaintext="")
    assert result["inner_opaque"] is True
    assert "plaintext" not in result
    assert "identity_id" not in result
    assert "room_id" not in result
    assert "dm_target" not in result
    assert "nonce" not in result


def test_not_opaque():
    _expect("not_opaque", inner_opaque=False)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_positional_call_raises_type_error():
    with pytest.raises(TypeError):
        check_relay_outer("relay-sess-1", "node-1", "60", "nonce-1", 128)
