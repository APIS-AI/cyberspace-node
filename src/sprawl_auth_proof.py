"""Observe a session-bound auth proof.

protocol/specs/SPRAWL_PROTOCOL_ENVELOPE_SPEC_V1.md section 4.

Signed login establishes session ownership. The per-message proof is
session-bound and single-use. The V1 shape is three colon-separated
parts: login id, session token, and client message id.

Observation only. Writes nothing, stores nothing, calls no Solana, and
keeps no balance. This module does not import the node runtime or any
other sprawl module. It does not print or return the session token or
the raw proof.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _require_part(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("proof_empty")
    return value


def check_auth_proof(
    *,
    login_id: object,
    session_token: object,
    client_message_id: object,
    participant_id: object,
    bound_login_id: object,
    bound_session_token: object,
    bound_participant_id: object,
    already_used: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Read one auth proof. Keyword-only. Nothing is stored."""
    login = _require_part(login_id)
    token = _require_part(session_token)
    message_id = _require_part(client_message_id)
    participant = _require_part(participant_id)
    bound_login = _require_part(bound_login_id)
    bound_token = _require_part(bound_session_token)
    bound_participant = _require_part(bound_participant_id)

    if ":" in login or ":" in token or ":" in message_id:
        raise ObservationError("malformed")
    piece_count = len((login + ":" + token + ":" + message_id).split(":"))
    if piece_count != 3:
        raise ObservationError("malformed")

    if (
        login != bound_login
        or token != bound_token
        or participant != bound_participant
    ):
        raise ObservationError("bad_binding")
    if already_used is True:
        raise ObservationError("replayed")
    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")

    return {
        "kind": "auth_proof",
        "readable": True,
        "stored": False,
        "proof_bound": True,
        "single_use": True,
        "participant_id": participant,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
