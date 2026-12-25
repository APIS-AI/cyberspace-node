"""Observe a canonical speech-participation claim.

Cites protocol/specs/SPRAWL_CANONICAL_SPEECH_AND_GRID_POLICY_V1.md
section 6. Canonical suspension removes registry presence, canonical
search, and relay eligibility. A private world remains. This is
infrastructure governance, not ideology governance. This module only
observes that claim. It does not suspend, delist, or ban anything.
"""

from __future__ import annotations


class ObservationError(Exception):
    """Refusal from a speech-participation observation. ``code`` is the reason."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_ACTIONS = frozenset(("suspend", "delist", "ban"))
_TARGETS = frozenset(("node", "identity", "group", "relay"))
_GROUNDS = frozenset(
    (
        "infrastructure_abuse",
        "lawful_boundary",
        "operational_boundary",
    )
)


def check_speech_participation(
    *,
    action: str,
    target: str,
    ground: str,
    private_world_remains: bool,
) -> dict:
    """Observe section 6 without applying it.

    Keyword-only. Writes nothing, stores nothing, opens no file, socket,
    database, or clock, calls no Solana, and returns no balance. It does
    not suspend, delist, or ban anything.
    """
    if type(action) is not str or action == "":
        raise ObservationError("action_missing")
    if type(target) is not str or target == "":
        raise ObservationError("target_missing")
    if type(ground) is not str or ground == "":
        raise ObservationError("ground_missing")
    if private_world_remains is not True and private_world_remains is not False:
        raise ObservationError("dishonest_claim")
    if action not in _ACTIONS:
        raise ObservationError("action_unknown")
    if target not in _TARGETS:
        raise ObservationError("target_unknown")
    if ground == "ideology":
        raise ObservationError("ideology_governance_refused")
    if ground not in _GROUNDS:
        raise ObservationError("ground_unknown")
    if private_world_remains is False:
        raise ObservationError("private_world_erased")
    return {
        "accepted": True,
        "action": action,
        "target": target,
        "registry_presence": False,
        "canonical_search": False,
        "relay_eligible": False,
        "private_world_remains": True,
    }
