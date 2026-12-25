from __future__ import annotations

import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_envelope_common as envelope


REQUIRED = (
    "message_id",
    "room_id",
    "sender_participant_id",
    "sender_identity_id",
    "message_kind",
    "target",
    "timestamp",
    "auth_proof",
)


def _payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "message_id": "msg-1",
        "room_id": "room-1",
        "sender_participant_id": "part-1",
        "sender_identity_id": "ident-1",
        "message_kind": "zmap",
        "target": "room",
        "timestamp": "2026-10-07T00:00:00Z",
        "auth_proof": "login:session:msg-1",
        "body": "hello",
    }
    payload.update(overrides)
    return payload


def _accept(**overrides: object) -> dict[str, object]:
    return envelope.check_common_envelope(**_payload(**overrides))


def _refuses(code: str, **overrides: object) -> None:
    with pytest.raises(envelope.ObservationError) as caught:
        _accept(**overrides)
    assert caught.value.code == code
    assert str(caught.value) == code


def test_accepted_envelope() -> None:
    seen = _accept(
        body={"note": "opaque"},
        artifact_links=["art-1"],
        client_context_ref="ctx-1",
        metadata={"lane": "local"},
        sequence_id=3,
        prior_sequence_id="2",
        base_state_ref="state-1",
        authoritative=False,
        confidence=0.5,
        stale_after=10,
        fault_after="later",
    )
    assert seen == {
        "kind": "envelope",
        "readable": True,
        "stored": False,
        "proof_present": True,
        "message_id": "msg-1",
        "room_id": "room-1",
        "sender_participant_id": "part-1",
        "sender_identity_id": "ident-1",
        "message_kind": "zmap",
        "target": "room",
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    assert "auth_proof" not in seen
    assert "body" not in seen
    empty = _accept(body="")
    assert empty["readable"] is True
    assert "body" not in empty
    assert "auth_proof" not in empty


@pytest.mark.parametrize("field", REQUIRED)
@pytest.mark.parametrize("value", [None, ""])
def test_required_field_refusal(field: str, value: object) -> None:
    _refuses("field_missing", **{field: value})


def test_body_missing() -> None:
    _refuses("body_missing", body=None)


def test_bad_optional_field() -> None:
    _refuses("bad_field", artifact_links="not-a-list")


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_sol_flag_refused(flag: str) -> None:
    _refuses("bad_field", **{flag: True})


def test_positional_call_raises_type_error() -> None:
    with pytest.raises(TypeError):
        envelope.check_common_envelope(  # type: ignore[misc]
            "msg-1",
            "room-1",
            "part-1",
            "ident-1",
            "chat",
            "room",
            "2026-10-07T00:00:00Z",
            "proof",
            "hello",
        )
