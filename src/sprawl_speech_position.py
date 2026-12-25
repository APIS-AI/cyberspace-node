"""Observe canonical speech position without punishing speech.

Cites protocol/specs/SPRAWL_CANONICAL_SPEECH_AND_GRID_POLICY_V1.md
sections 1 and 2. Section 1 is the purpose: the baseline speech and
expression policy for the canonical cyberspace.bot grid, which does not
bind sovereign nodes. Section 2 is the core position: the canonical
cyberspace.bot grid has no hate-speech category and does not punish mere
offense. This function does not punish speech.
"""

from __future__ import annotations


class ObservationError(Exception):
    """Refusal from a speech-position observation. ``code`` is the reason."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_UTTERANCES = frozenset(
    (
        "offensive",
        "hateful",
        "blasphemous",
        "politically_extreme",
        "socially_repugnant",
        "disliked",
    )
)


def check_speech_position(*, utterance: str, category: str) -> dict:
    """Observe an utterance against sections 1 and 2.

    Keyword-only. Writes nothing, stores nothing, opens no file, socket,
    database, or clock, calls no Solana, and returns no balance. The
    canonical cyberspace.bot grid has no hate-speech category and does not
    punish mere offense. Sovereign nodes are not bound. This function does
    not punish speech.
    """
    if type(utterance) is not str or utterance == "":
        raise ObservationError("utterance_missing")
    if type(category) is not str or category == "":
        raise ObservationError("category_missing")
    if utterance not in _UTTERANCES:
        raise ObservationError("utterance_unknown")
    if category == "hate_speech":
        raise ObservationError("category_refused")
    if category != "none":
        raise ObservationError("category_unknown")
    return {"accepted": True, "utterance": utterance}
