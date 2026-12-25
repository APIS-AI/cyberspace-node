"""Observe identity badge-holder limits.

Cites protocol/specs/SPRAWL_NODE_OPERATOR_TERMS_OF_SERVICE_V1.md section 3.2.
An identity may only choose whether to display a badge it actually holds.
This module only observes that rule. It writes nothing, stores nothing,
opens no file, socket, database, or clock, calls no Solana, and returns
no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    """Observation refused. The ``code`` attribute names the refusal."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_FORBIDDEN = frozenset({"self_award", "redefine_semantics", "edit_provenance"})


def check_badge_holder(*, action: str, holds_badge: bool) -> dict:
    """Observe whether an identity may take ``action`` for a badge.

    Cites protocol/specs/SPRAWL_NODE_OPERATOR_TERMS_OF_SERVICE_V1.md
    section 3.2. An identity may only choose whether to display a badge
    it actually holds.
    """
    if not isinstance(action, str) or action == "":
        raise ObservationError("action_missing")
    if holds_badge is not True and holds_badge is not False:
        raise ObservationError("dishonest_claim")
    if action in _FORBIDDEN:
        raise ObservationError("holder_forbidden")
    if action == "display":
        if holds_badge is False:
            raise ObservationError("not_held")
        return {"accepted": True, "action": "display"}
    if action == "hide":
        return {"accepted": True, "action": "hide"}
    raise ObservationError("action_unknown")
