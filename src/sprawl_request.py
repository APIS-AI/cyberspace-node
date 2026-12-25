"""Observe a consent request without storing it.

protocol/specs/SPRAWL_REQUESTS_AND_CONSENT_SPEC_V1.md sections Core Rule,
Core Model, Request States, Request Shape, Visibility And Inspectability,
and Non-Goals For V1.

A request asks one identity for a decision another identity cannot take alone.
Public speech, a public join, and a power a role already granted do not ask
again. Consent is not a payment. A SOL payment is the fee program.
This module writes nothing, keeps no balance, stores no signature, calls no
chain, and does not activate a membership.
"""

from __future__ import annotations


class RequestError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_STATES = frozenset({"pending", "accepted", "declined", "expired", "revoked"})
_SUBJECTS = frozenset({"group", "identity", "room", "plugin", "position", "stream"})


def _present(value: object) -> str:
    if type(value) is not str or value == "":
        raise RequestError("id_missing")
    return value


def _kind(value: object) -> str:
    if type(value) is not str:
        raise RequestError("id_missing")
    if value == "":
        raise RequestError("kind_missing")
    if value == "payment":
        raise RequestError("not_a_payment")
    return value


def _refuse(value: object, code: str) -> None:
    if value is True:
        raise RequestError(code)


def check_request(
    *,
    request_id: object = None,
    request_kind: object = None,
    sender_identity_id: object = None,
    recipient_identity_id: object = None,
    subject_kind: object = None,
    subject_ref: object = None,
    request_state: object = "pending",
    payload_summary: object = "",
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
    collects_fee: object = False,
    governance_already: object = False,
    ordinary_public: object = False,
) -> dict[str, object]:
    """Read one request. Keyword-only. Writes nothing."""
    request_id_text = _present(request_id)
    request_kind_text = _kind(request_kind)
    sender_text = _present(sender_identity_id)
    recipient_text = _present(recipient_identity_id)
    subject_kind_text = _present(subject_kind)
    if subject_kind_text not in _SUBJECTS:
        raise RequestError("bad_subject")
    subject_ref_text = _present(subject_ref)
    if type(request_state) is not str or request_state not in _STATES:
        raise RequestError("bad_state")
    summary = payload_summary if type(payload_summary) is str else ""
    _refuse(holds_sol, "holds_sol")
    _refuse(writes_balance, "writes_balance")
    _refuse(routes_sol, "routes_sol")
    _refuse(collects_fee, "collects_fee")
    _refuse(governance_already, "governance_covers")
    _refuse(ordinary_public, "public_act")
    return {
        "kind": "request",
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "collects_fee": False,
        "request_id": request_id_text,
        "sender_identity_id": sender_text,
        "recipient_identity_id": recipient_text,
        "request_kind": request_kind_text,
        "subject_kind": subject_kind_text,
        "subject_ref": subject_ref_text,
        "request_state": request_state,
        "payload_summary": summary,
    }
