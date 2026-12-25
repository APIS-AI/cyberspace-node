from __future__ import annotations

import sys
from pathlib import Path

import pytest

NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_room_envelope as room


def _payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "message_id": "msg-1",
        "room_id": "room-1",
        "sender_participant_id": "participant-1",
        "sender_identity_id": "identity-1",
        "sender_display_name": "Ada",
        "message_kind": "text",
        "auth_proof": "proof-1",
        "timestamp": "2026-10-07T00:00:00Z",
        "body": "hello",
        "target": "room",
    }
    payload.update(overrides)
    return payload


def _observe(**overrides: object) -> dict[str, object]:
    return room.check_room_envelope(**_payload(**overrides))


def _accepted(target: str) -> dict[str, object]:
    return {
        "kind": "room_envelope",
        "readable": True,
        "stored": False,
        "target": target,
        "public": True,
        "proof_present": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def _refuses(code: str, **overrides: object) -> None:
    with pytest.raises(room.ObservationError) as caught:
        _observe(**overrides)
    assert caught.value.code == code
    assert str(caught.value) == code


def test_target_room_accepted() -> None:
    seen = _observe(body="", artifact_links=["artifact:seat"])
    assert seen == _accepted("room")
    assert "auth_proof" not in seen
    assert "body" not in seen


def test_public_target_accepted() -> None:
    seen = _observe(target="hall", body={"text": "hello"})
    assert seen == _accepted("hall")
    assert "auth_proof" not in seen
    assert "body" not in seen


def test_not_public() -> None:
    _refuses("not_public", target="direct")


_FIELDS = (
    "message_id",
    "room_id",
    "sender_participant_id",
    "sender_identity_id",
    "sender_display_name",
    "message_kind",
    "auth_proof",
    "timestamp",
)


@pytest.mark.parametrize("field", _FIELDS)
@pytest.mark.parametrize("value", [None, ""])
def test_field_missing(field: str, value: object) -> None:
    _refuses("field_missing", **{field: value})


def test_body_missing() -> None:
    _refuses("body_missing", body=None)
    payload = _payload()
    del payload["body"]
    with pytest.raises(room.ObservationError) as caught:
        room.check_room_envelope(**payload)
    assert caught.value.code == "body_missing"


@pytest.mark.parametrize("value", ["", None, 0])
def test_bad_target(value: object) -> None:
    _refuses("bad_target", target=value)


@pytest.mark.parametrize("value", ["nope", {"href": "a"}, ("artifact:1",)])
def test_bad_field(value: object) -> None:
    _refuses("bad_field", artifact_links=value)


def test_holds_sol() -> None:
    _refuses("holds_sol", holds_sol=True)


def test_writes_balance() -> None:
    _refuses("writes_balance", writes_balance=True)


def test_routes_sol() -> None:
    _refuses("routes_sol", routes_sol=True)


def test_positional_type_error() -> None:
    with pytest.raises(TypeError):
        room.check_room_envelope(
            "msg-1",
            "room-1",
            "participant-1",
            "identity-1",
            "Ada",
            "text",
            "proof-1",
            "2026-10-07T00:00:00Z",
        )
