"""Observe operator standing against canonical node terms.

Cites protocol/specs/SPRAWL_NODE_OPERATOR_TERMS_OF_SERVICE_V1.md
sections 1, 2, and 7. An operator controls their own node. Canonical
participation is conditional. These terms do not control a private
off-grid node, a private fork, or a non-canonical client. This module
only observes those boundaries. It does not suspend, delist, or ban.
"""

from __future__ import annotations


class ObservationError(Exception):
    """Refusal from an operator-standing observation. ``code`` is the reason."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_UNCONTROLLED = frozenset(
    (
        "private_node",
        "private_fork",
        "noncanonical_client",
    )
)


def check_operator_standing(*, scope: str, subject_to_terms: bool) -> dict:
    """Observe standing for one named scope.

    Keyword-only. Writes nothing, stores nothing, opens no file, socket,
    database, or clock, calls no Solana, and returns no balance. It does
    not suspend, delist, or ban.
    """
    if type(scope) is not str or scope == "":
        raise ObservationError("scope_missing")
    if subject_to_terms is not True and subject_to_terms is not False:
        raise ObservationError("dishonest_claim")
    if scope == "canonical" and subject_to_terms is True:
        return {
            "accepted": True,
            "scope": "canonical",
            "standing": "conditional",
        }
    if scope == "canonical" and subject_to_terms is False:
        raise ObservationError("standing_mismatch")
    if scope in _UNCONTROLLED and subject_to_terms is False:
        return {
            "accepted": True,
            "scope": scope,
            "standing": "uncontrolled",
        }
    if scope in _UNCONTROLLED and subject_to_terms is True:
        raise ObservationError("standing_mismatch")
    raise ObservationError("scope_unknown")
