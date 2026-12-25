"""Observe operator enforcement outcomes under the node operator terms.

Cites protocol/specs/SPRAWL_NODE_OPERATOR_TERMS_OF_SERVICE_V1.md
sections 6, 8, and 9. A violation may be a warning, a discovery delist,
a node ban, or an identity or group sanction. After intentional
manipulation of a canonical trust surface, the network is not required
to keep federating. Section 8 items are later terms, not current rules.
Section 9 points operators at the speech policy: broad speech, no
hate-speech category, narrow enforcement. This function does not apply
that speech policy.
"""

from __future__ import annotations


class ObservationError(Exception):
    """Refusal from an operator-enforcement observation. ``code`` is the reason."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_OUTCOMES = frozenset(
    (
        "warning",
        "delist",
        "node_ban",
        "identity_sanction",
        "group_sanction",
    )
)

_LATER_TERMS = frozenset(
    (
        "relay_operation",
        "moderation_abuse",
        "retention",
        "impersonation",
        "surname_misuse",
    )
)


def check_operator_enforcement(
    *,
    outcome: str,
    trust_manipulation: bool,
    future_term: str,
) -> dict:
    """Observe a section 6 outcome without applying it.

    Cites protocol/specs/SPRAWL_NODE_OPERATOR_TERMS_OF_SERVICE_V1.md
    sections 6, 8, and 9. A violation may be a warning, a discovery
    delist, a node ban, or an identity or group sanction. After
    intentional manipulation of a canonical trust surface, the network
    is not required to keep federating. Section 8 items are later terms,
    not current rules. Section 9 points operators at the speech policy:
    broad speech, no hate-speech category, narrow enforcement. This
    function does not apply that speech policy.

    Keyword-only. Writes nothing, stores nothing, opens no file, socket,
    database, or clock, calls no Solana, and returns no balance. It does
    not warn, delist, or ban.
    """
    if type(outcome) is not str or outcome == "":
        raise ObservationError("outcome_missing")
    if type(future_term) is not str or future_term == "":
        raise ObservationError("future_missing")
    if trust_manipulation is not True and trust_manipulation is not False:
        raise ObservationError("dishonest_claim")
    if future_term in _LATER_TERMS:
        raise ObservationError("not_current")
    if future_term != "none":
        raise ObservationError("future_unknown")
    if outcome not in _OUTCOMES:
        raise ObservationError("outcome_unknown")
    return {
        "accepted": True,
        "outcome": outcome,
        "may_stop_federation": trust_manipulation,
    }
