"""Observation checks for artifact lock envelopes. Nothing is stored."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

from sprawl_lock_envelope import ObservationError, check_lock_envelope


def _expect(code, **kwargs):
    with pytest.raises(ObservationError) as caught:
        check_lock_envelope(**kwargs)
    assert caught.value.code == code


def _accepted(result, lock_kind, artifact_id):
    assert result == {
        "kind": "lock_envelope",
        "readable": True,
        "stored": False,
        "lock_kind": lock_kind,
        "artifact_id": artifact_id,
        "owner_moved": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    assert "auth_proof" not in result


def test_accept_request_lock():
    result = check_lock_envelope(
        lock_kind="request_lock",
        artifact_id="art-1",
        sender_participant_id="part-1",
        sender_identity_id="id-1",
        auth_proof="proof-secret",
        ttl_seconds=30,
    )
    _accepted(result, "request_lock", "art-1")


def test_accept_release_lock():
    result = check_lock_envelope(
        lock_kind="release_lock",
        artifact_id="art-2",
        sender_identity_id="id-2",
        auth_proof="proof-secret",
    )
    _accepted(result, "release_lock", "art-2")


def test_accept_locked_by():
    result = check_lock_envelope(
        lock_kind="locked_by",
        artifact_id="art-3",
        locked_by_participant_id="part-3",
        locked_by_identity_id="id-3",
        locked_at="2026-10-07T00:00:00Z",
        expires_at="2026-10-07T00:05:00Z",
    )
    _accepted(result, "locked_by", "art-3")


def test_bad_kind():
    _expect("bad_kind", lock_kind="REQUEST_LOCK", artifact_id="art-1")


def test_field_missing():
    _expect(
        "field_missing",
        lock_kind="request_lock",
        artifact_id="",
        sender_participant_id="part-1",
        sender_identity_id="id-1",
        auth_proof="proof",
        ttl_seconds=10,
    )


def test_bad_ttl():
    _expect(
        "bad_ttl",
        lock_kind="request_lock",
        artifact_id="art-1",
        sender_participant_id="part-1",
        sender_identity_id="id-1",
        auth_proof="proof",
        ttl_seconds=0,
    )


def test_ownership_moved():
    _expect(
        "ownership_moved",
        lock_kind="release_lock",
        artifact_id="art-1",
        sender_identity_id="id-1",
        auth_proof="proof",
        moves_owner=True,
    )


def test_holds_sol():
    _expect(
        "holds_sol",
        lock_kind="locked_by",
        artifact_id="art-1",
        locked_by_participant_id="part-1",
        locked_by_identity_id="id-1",
        locked_at="t0",
        expires_at="t1",
        holds_sol=True,
    )


def test_writes_balance():
    _expect(
        "writes_balance",
        lock_kind="locked_by",
        artifact_id="art-1",
        locked_by_participant_id="part-1",
        locked_by_identity_id="id-1",
        locked_at="t0",
        expires_at="t1",
        writes_balance=True,
    )


def test_routes_sol():
    _expect(
        "routes_sol",
        lock_kind="locked_by",
        artifact_id="art-1",
        locked_by_participant_id="part-1",
        locked_by_identity_id="id-1",
        locked_at="t0",
        expires_at="t1",
        routes_sol=True,
    )


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_lock_envelope("request_lock", "art-1")
