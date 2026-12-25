"""Observation checks for direct-message envelopes. Nothing is stored."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

from sprawl_direct_envelope import ObservationError, check_direct_envelope


def _accept(**overrides):
    payload = {
        "message_id": "msg-1",
        "room_id": "room-1",
        "sender_participant_id": "part-sender",
        "sender_identity_id": "id-sender",
        "recipient_participant_id": "part-recipient",
        "auth_proof": "proof-1",
        "timestamp": "2026-10-07T00:00:00Z",
        "body_encrypted": None,
        "delivery_metadata": None,
        "persist_metadata": False,
        "persist_body": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    payload.update(overrides)
    return check_direct_envelope(**payload)


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        _accept(**overrides)
    assert caught.value.code == code
    assert str(caught.value) == code


def test_accept_without_body():
    result = check_direct_envelope(
        message_id="msg-1",
        room_id="room-1",
        sender_participant_id="part-sender",
        sender_identity_id="id-sender",
        recipient_participant_id="part-recipient",
        auth_proof="proof-1",
        timestamp="2026-10-07T00:00:00Z",
    )
    assert result == {
        "kind": "direct_envelope",
        "readable": True,
        "stored": False,
        "body_stored": False,
        "proof_present": True,
        "recipient_participant_id": "part-recipient",
        "metadata_allowed": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    assert "auth_proof" not in result
    assert "body" not in result
    assert "body_encrypted" not in result


def test_accept_metadata_persisted_body_not_stored():
    secret_body = {"text": "hello"}
    result = _accept(
        body_encrypted=secret_body,
        delivery_metadata={"delivered": True},
        persist_metadata=True,
        persist_body=False,
    )
    assert result == {
        "kind": "direct_envelope",
        "readable": True,
        "stored": False,
        "body_stored": False,
        "proof_present": True,
        "recipient_participant_id": "part-recipient",
        "metadata_allowed": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    assert "auth_proof" not in result
    assert "body" not in result
    assert "body_encrypted" not in result
    assert secret_body not in result.values()

    string_body = _accept(
        body_encrypted="opaque-or-readable",
        delivery_metadata={"hop": "a"},
        persist_metadata=True,
    )
    assert string_body["stored"] is False
    assert string_body["body_stored"] is False
    assert string_body["metadata_allowed"] is True
    assert "opaque-or-readable" not in string_body.values()
    assert "auth_proof" not in string_body


_REQUIRED = (
    "message_id",
    "room_id",
    "sender_participant_id",
    "sender_identity_id",
    "recipient_participant_id",
    "auth_proof",
    "timestamp",
)


@pytest.mark.parametrize("field", _REQUIRED)
@pytest.mark.parametrize("value", ("", None))
def test_field_missing(field, value):
    _expect("field_missing", **{field: value})


@pytest.mark.parametrize(
    "overrides",
    (
        {"body_encrypted": 1},
        {"body_encrypted": b"bytes"},
        {"body_encrypted": ["x"]},
        {"delivery_metadata": "nope"},
        {"delivery_metadata": ["x"]},
        {"delivery_metadata": 1},
    ),
)
def test_bad_field(overrides):
    _expect("bad_field", **overrides)


def test_body_persisted():
    _expect("body_persisted", persist_body=True, body_encrypted="readable text")


@pytest.mark.parametrize("flag", ("holds_sol", "writes_balance", "routes_sol"))
def test_sol_flag(flag):
    _expect(flag, **{flag: True})


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_direct_envelope(
            "msg-1",
            "room-1",
            "part-sender",
            "id-sender",
            "part-recipient",
            "proof-1",
            "2026-10-07T00:00:00Z",
        )
