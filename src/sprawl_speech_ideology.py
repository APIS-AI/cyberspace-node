"""Observe that ideology alone is not a canonical-grid trigger.

Cites protocol/specs/SPRAWL_CANONICAL_SPEECH_AND_GRID_POLICY_V1.md
section 4. The canonical grid does not delist, ban, or suppress a person,
group, or node merely because of its ideology. Extremist politics, hateful
rhetoric, and a group existing are not triggers. Ideology alone is not a
delist, ban, or suppression trigger.
"""

from __future__ import annotations


class ObservationError(Exception):
    """Refusal from a speech-ideology observation. ``code`` is the reason."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_IDEOLOGY = frozenset(
    (
        "extremist_politics",
        "hateful_rhetoric",
        "group_exists",
    )
)

_GROUNDED = frozenset(
    (
        "true_threat",
        "fraud",
        "infrastructure_attack",
    )
)


def check_speech_ideology(*, trigger: str, legal_ground: bool) -> dict:
    """Accept a grounded trigger only when legal_ground is exactly True.

    Keyword-only. Cites protocol/specs/SPRAWL_CANONICAL_SPEECH_AND_GRID_POLICY_V1.md
    section 4. Ideology alone is not a delist, ban, or suppression trigger.
    Writes nothing, stores nothing, calls no Solana, returns no balance, and
    does not open a file, socket, database, or clock.
    """
    if type(trigger) is not str or trigger == "":
        raise ObservationError("trigger_missing")
    if legal_ground is not True and legal_ground is not False:
        raise ObservationError("dishonest_claim")
    if trigger in _IDEOLOGY:
        raise ObservationError("ideology_not_trigger")
    if trigger in _GROUNDED:
        if legal_ground is False:
            raise ObservationError("ground_missing")
        return {"accepted": True, "trigger": trigger}
    raise ObservationError("trigger_unknown")
