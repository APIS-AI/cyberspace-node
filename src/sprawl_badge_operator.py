"""Observe node-operator restrictions on canonical badges.

Cites protocol/specs/SPRAWL_NODE_OPERATOR_TERMS_OF_SERVICE_V1.md
section 3.1. Canonical badges mean the same thing on every compliant node.
An operator must not mint, redefine, or falsely present one. This module
only observes that restriction. It does not mint a badge.
"""

from __future__ import annotations


class ObservationError(Exception):
    """Refusal from a badge-operator observation. ``code`` is the reason."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_FORBIDDEN = frozenset(
    (
        "mint_fake",
        "alter_meaning",
        "display_ungranted",
        "suppress_provenance",
        "present_local_as_canonical",
    )
)


def check_badge_operator(*, action: str) -> dict:
    """Observe one operator action against section 3.1.

    Keyword-only. Writes nothing, stores nothing, opens no file, socket,
    database, or clock, calls no Solana, and returns no balance. It does
    not mint a badge.
    """
    if type(action) is not str or action == "":
        raise ObservationError("action_missing")
    if action == "display_granted":
        return {"accepted": True, "action": "display_granted"}
    if action in _FORBIDDEN:
        raise ObservationError("operator_forbidden")
    raise ObservationError("action_unknown")
