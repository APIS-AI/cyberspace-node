"""Observe common envelope fields.

protocol/specs/SPRAWL_PROTOCOL_ENVELOPE_SPEC_V1.md section 2.
This check writes nothing, stores nothing, and calls no Solana.
It keeps no balance and does not import the node runtime.
Body content is not interpreted. message_kind is not checked against a list.
"""

from __future__ import annotations


class ObservationError(Exception):
    """Refusal from check_common_envelope. code is the refusal id."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _non_empty_str(value: object) -> bool:
    return isinstance(value, str) and value != ""


def _plain_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _plain_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _require_text(value: object) -> str:
    if not _non_empty_str(value):
        raise ObservationError("field_missing")
    return str(value)


def _optional_text(value: object) -> None:
    if value is None:
        return
    if not _non_empty_str(value):
        raise ObservationError("bad_field")


def _optional_sequence(value: object) -> None:
    if value is None:
        return
    if _non_empty_str(value) or _plain_int(value):
        return
    raise ObservationError("bad_field")


def _optional_deadline(value: object) -> None:
    if value is None:
        return
    if _non_empty_str(value) or _plain_number(value):
        return
    raise ObservationError("bad_field")


def check_common_envelope(
    *,
    message_id: object = None,
    room_id: object = None,
    sender_participant_id: object = None,
    sender_identity_id: object = None,
    message_kind: object = None,
    target: object = None,
    timestamp: object = None,
    auth_proof: object = None,
    body: object = None,
    artifact_links: object = None,
    client_context_ref: object = None,
    metadata: object = None,
    sequence_id: object = None,
    prior_sequence_id: object = None,
    base_state_ref: object = None,
    authoritative: object = None,
    confidence: object = None,
    stale_after: object = None,
    fault_after: object = None,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Read one common envelope. Keyword-only. Nothing is stored."""
    message = _require_text(message_id)
    room = _require_text(room_id)
    sender_participant = _require_text(sender_participant_id)
    sender_identity = _require_text(sender_identity_id)
    kind = _require_text(message_kind)
    route = _require_text(target)
    _require_text(timestamp)
    _require_text(auth_proof)

    if body is None:
        raise ObservationError("body_missing")
    if not isinstance(body, (str, dict)):
        raise ObservationError("bad_field")

    if artifact_links is not None and not isinstance(artifact_links, list):
        raise ObservationError("bad_field")
    _optional_text(client_context_ref)
    if metadata is not None and not isinstance(metadata, dict):
        raise ObservationError("bad_field")
    _optional_sequence(sequence_id)
    _optional_sequence(prior_sequence_id)
    _optional_text(base_state_ref)
    if authoritative is not None and not isinstance(authoritative, bool):
        raise ObservationError("bad_field")
    if confidence is not None and (
        not _plain_number(confidence) or not 0 <= confidence <= 1
    ):
        raise ObservationError("bad_field")
    _optional_deadline(stale_after)
    _optional_deadline(fault_after)

    if holds_sol is True or writes_balance is True or routes_sol is True:
        raise ObservationError("bad_field")

    return {
        "kind": "envelope",
        "readable": True,
        "stored": False,
        "proof_present": True,
        "message_id": message,
        "room_id": room,
        "sender_participant_id": sender_participant,
        "sender_identity_id": sender_identity,
        "message_kind": kind,
        "target": route,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
