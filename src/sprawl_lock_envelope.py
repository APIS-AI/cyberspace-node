"""Observe an artifact lock envelope without storing it or moving an owner.

A lock is not an ownership change and not possession. The check writes
nothing, stores nothing, and does not keep a balance.
"""

from __future__ import annotations

LOCK_KINDS = frozenset({"request_lock", "release_lock", "locked_by"})


class ObservationError(Exception):
    """Refusal from a local observation check. Reason is ``code``."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _non_empty_str(value: object) -> bool:
    return isinstance(value, str) and value != ""


def _require_field(value: object) -> None:
    if not _non_empty_str(value):
        raise ObservationError("field_missing")


def _plain_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def check_lock_envelope(
    *,
    lock_kind: object = None,
    artifact_id: object = None,
    auth_proof: object = None,
    sender_participant_id: object = None,
    sender_identity_id: object = None,
    ttl_seconds: object = None,
    locked_by_participant_id: object = None,
    locked_by_identity_id: object = None,
    locked_at: object = None,
    expires_at: object = None,
    moves_owner: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict:
    """Read one candidate lock envelope. Keyword-only. Nothing is stored."""
    if lock_kind not in LOCK_KINDS:
        raise ObservationError("bad_kind")

    _require_field(artifact_id)

    if lock_kind == "request_lock":
        _require_field(sender_participant_id)
        _require_field(sender_identity_id)
        _require_field(auth_proof)
        if not _plain_int(ttl_seconds) or ttl_seconds <= 0:
            raise ObservationError("bad_ttl")
    elif lock_kind == "release_lock":
        _require_field(sender_identity_id)
        _require_field(auth_proof)
    else:
        _require_field(locked_by_participant_id)
        _require_field(locked_by_identity_id)
        _require_field(locked_at)
        _require_field(expires_at)

    if moves_owner is True:
        raise ObservationError("ownership_moved")
    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")

    return {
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
