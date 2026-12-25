"""Observe a direct-message envelope. Nothing is written or stored.

The check calls no chain, keeps no balance, and does not import the node
runtime. auth_proof and any body stay out of the result.
"""

from __future__ import annotations


class ObservationError(Exception):
    """Refusal from a local observation check. Reason is ``code``."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _non_empty_str(value: object) -> bool:
    return isinstance(value, str) and value != ""


def check_direct_envelope(
    *,
    message_id: object = None,
    room_id: object = None,
    sender_participant_id: object = None,
    sender_identity_id: object = None,
    recipient_participant_id: object = None,
    auth_proof: object = None,
    timestamp: object = None,
    body_encrypted: object = None,
    delivery_metadata: object = None,
    persist_metadata: object = False,
    persist_body: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict:
    """Read one direct envelope. Keyword-only. Stores nothing."""
    required = (
        message_id,
        room_id,
        sender_participant_id,
        sender_identity_id,
        recipient_participant_id,
        auth_proof,
        timestamp,
    )
    for value in required:
        if not _non_empty_str(value):
            raise ObservationError("field_missing")

    if body_encrypted is not None and not isinstance(body_encrypted, (str, dict)):
        raise ObservationError("bad_field")

    if delivery_metadata is not None and not isinstance(delivery_metadata, dict):
        raise ObservationError("bad_field")

    if persist_body is True:
        raise ObservationError("body_persisted")

    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")

    return {
        "kind": "direct_envelope",
        "readable": True,
        "stored": False,
        "body_stored": False,
        "proof_present": True,
        "recipient_participant_id": recipient_participant_id,
        "metadata_allowed": persist_metadata is True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
