"""Observe skeleton movement validation under section 7.3.

Observation only for protocol/specs/SPRAWL_WORLD_SKELETON_SUBSTRATE_SPEC_V1.md
section 7.3 (Required Validation). A movement attempt must be rejected when
the target exits node bounds, enters blocked room or parcel geometry, crosses
a boundary disallowed by topology or access policy, attempts portal traversal
through an inactive, inaccessible, or incompletely placed portal, or enters a
room the participant may not occupy.

This module writes nothing, stores nothing, calls no Solana, keeps no
balance, and does not move the participant. A rejection includes a
machine-usable reason on ObservationError.code.
"""

from __future__ import annotations


class ObservationError(Exception):
    """Validation observation refused with a machine-usable reason code."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_REFUSAL_OUTCOMES = frozenset(
    {
        "out_of_bounds",
        "blocked",
        "boundary_denied",
        "portal_unusable",
        "room_denied",
    }
)


def _nonempty_reason(reason: str | None) -> str | None:
    if isinstance(reason, str) and reason != "":
        return reason
    return None


def check_skeleton_move_validation(*, outcome: str, reason: str | None = None) -> dict:
    """Classify one declared skeleton move-validation outcome.

    Keyword-only. Does not inspect geometry, write state, store a result,
    call Solana, keep a balance, or move the participant.

    ``accepted`` with no reason returns ``{"accepted": True, "outcome":
    "accepted"}``. An accepted outcome that also carries a reason raises
    ObservationError with code ``reason_unexpected``.

    Refusal outcomes from SPRAWL_WORLD_SKELETON_SUBSTRATE_SPEC_V1.md section
    7.3 require a non-empty reason string and raise ObservationError with
    that outcome code:

    - ``out_of_bounds`` when the target exits node bounds
    - ``blocked`` when the target enters blocked room or parcel geometry
    - ``boundary_denied`` when topology or access policy disallows the crossing
    - ``portal_unusable`` when the portal is inactive, inaccessible, or
      incompletely placed
    - ``room_denied`` when the participant may not occupy the room

    A refusal with a missing or empty reason raises ``reason_missing``.
    An empty outcome raises ``outcome_missing``. An unknown outcome raises
    ``outcome_unknown``.
    """
    if not isinstance(outcome, str):
        raise ObservationError("outcome_unknown")
    if outcome == "":
        raise ObservationError("outcome_missing")
    supplied = _nonempty_reason(reason)
    if outcome == "accepted":
        if supplied is not None or (reason is not None and not isinstance(reason, str)):
            raise ObservationError("reason_unexpected")
        return {"accepted": True, "outcome": "accepted"}
    if outcome not in _REFUSAL_OUTCOMES:
        raise ObservationError("outcome_unknown")
    if supplied is None:
        raise ObservationError("reason_missing")
    raise ObservationError(outcome)
