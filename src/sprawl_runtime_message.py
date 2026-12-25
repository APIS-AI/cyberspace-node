"""Observe a runtime message claim. Nothing is stored.

protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3 Message Routing:
public room messages are persisted. DM events are persisted as metadata only.
readable DM bodies are not persisted by default. all participant-authored
messages require valid auth.

Plugin channels and cross-node streams are not this function. This function
does not store a message, opens no file, socket, database, or clock, calls no
Solana, and returns no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    """Refusal from a local observation check. Reason is ``code``."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def check_runtime_message(
    *,
    kind: str,
    stores_readable_body: bool,
    auth_valid: bool,
) -> dict:
    """Check one message-routing claim. Keyword-only. Stores nothing.

    protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3 Message Routing:
    public room messages are persisted. DM events are persisted as metadata only.
    readable DM bodies are not persisted by default. all participant-authored
    messages require valid auth.

    Plugin channels and cross-node streams are not this function. This function
    does not store a message, opens no file, socket, database, or clock, calls
    no Solana, and returns no balance.
    """
    if not isinstance(kind, str) or kind == "":
        raise ObservationError("kind_missing")
    if stores_readable_body is not True and stores_readable_body is not False:
        raise ObservationError("dishonest_claim")
    if auth_valid is not True and auth_valid is not False:
        raise ObservationError("dishonest_claim")
    if kind not in {"room", "direct"}:
        raise ObservationError("kind_unknown")
    if auth_valid is False:
        raise ObservationError("auth_required")
    if kind == "room" and stores_readable_body is False:
        raise ObservationError("room_not_persisted")
    if kind == "direct" and stores_readable_body is True:
        raise ObservationError("body_persisted")
    return {
        "accepted": True,
        "kind": kind,
        "body_stored": stores_readable_body,
    }
