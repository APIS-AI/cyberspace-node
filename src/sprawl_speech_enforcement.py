"""Observe whether conduct is inside the canonical speech enforcement boundary.

Cites protocol/specs/SPRAWL_CANONICAL_SPEECH_AND_GRID_POLICY_V1.md
section 3. Canonical enforcement stays narrow. The grid is not a culture
police force. Section 3 names conduct the canonical grid may still act on:
true threats, unlawful incitement, fraud, coercion, impersonation, abuse of
canonical trust surfaces, infrastructure attacks, illegal trafficking or
distribution using canonical infrastructure, and other clearly unlawful
conduct where action is reasonably required. Mere offense is not enforcement.
"""

from __future__ import annotations


class ObservationError(Exception):
    """Refusal from a speech-enforcement observation. ``code`` is the reason."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_ACCEPTED = frozenset(
    (
        "true_threat",
        "unlawful_incitement",
        "fraud",
        "coercion",
        "impersonation",
        "trust_surface_abuse",
        "infrastructure_attack",
        "illegal_trafficking",
        "other_unlawful",
    )
)

_NOT_ENFORCEMENT = frozenset(
    (
        "mere_offense",
        "culture_police",
    )
)


def check_speech_enforcement(*, conduct: str) -> dict:
    """Accept only section 3 enforcement conduct.

    Keyword-only. Writes nothing, stores nothing, calls no Solana, returns
    no balance, and does not open a file, socket, database, or clock.
    """
    if type(conduct) is not str or conduct == "":
        raise ObservationError("conduct_missing")
    if conduct in _NOT_ENFORCEMENT:
        raise ObservationError("not_enforcement")
    if conduct not in _ACCEPTED:
        raise ObservationError("conduct_unknown")
    return {"accepted": True, "conduct": conduct}
