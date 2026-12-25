"""Observe one public room message envelope.

protocol/specs/SPRAWL_PROTOCOL_ENVELOPE_SPEC_V1.md section 5.
Writes nothing, stores nothing, and calls no Solana.
Keeps no balance and does not import the node runtime.
"""

from __future__ import annotations


class ObservationError(Exception):
    """Refusal from check_room_envelope. code is the refusal id."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _non_empty_str(value: object) -> bool:
    return type(value) is str and value != ""


def check_room_envelope(
    *,
    message_id: object = None,
    room_id: object = None,
    sender_participant_id: object = None,
    sender_identity_id: object = None,
    sender_display_name: object = None,
    message_kind: object = None,
    auth_proof: object = None,
    timestamp: object = None,
    body: object = None,
    target: object = None,
    artifact_links: object = None,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Observe one public room envelope. Keyword-only. Nothing is stored."""
    for value in (
        message_id,
        room_id,
        sender_participant_id,
        sender_identity_id,
        sender_display_name,
        message_kind,
        auth_proof,
        timestamp,
    ):
        if not _non_empty_str(value):
            raise ObservationError("field_missing")

    if body is None:
        raise ObservationError("body_missing")

    if not _non_empty_str(target):
        raise ObservationError("bad_target")
    if target == "direct":
        raise ObservationError("not_public")

    if artifact_links is not None and not isinstance(artifact_links, list):
        raise ObservationError("bad_field")

    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")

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
