"""Observe speech and grid jurisdiction boundaries.

Cites protocol/specs/SPRAWL_CANONICAL_SPEECH_AND_GRID_POLICY_V1.md
sections 7, 8, and 9. Section 7: the canonical grid is not the police.
Section 8: a foreign speech norm is not globally binding, and others may
build their own grid. Section 9: this policy is not legal advice and this
function does not perform counsel review.
"""

from __future__ import annotations


class ObservationError(Exception):
    """Refusal from a speech-jurisdiction observation. ``code`` is the reason."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _exactly_bool(value: object) -> None:
    if value is not True and value is not False:
        raise ObservationError("dishonest_claim")


def check_speech_jurisdiction(
    *,
    replaces_police: bool,
    foreign_norm_binding: bool,
    treated_as_legal_advice: bool,
    own_grid_allowed: bool,
) -> dict:
    """Observe sections 7, 8, and 9. This function does not perform counsel review.

    Keyword-only. Writes nothing, stores nothing, calls no Solana, returns
    no balance, and does not open a file, socket, database, or clock.
    The canonical grid is not the police. A foreign speech norm is not
    globally binding. Others may build their own grid. This policy is not
    legal advice.
    """
    _exactly_bool(replaces_police)
    _exactly_bool(foreign_norm_binding)
    _exactly_bool(treated_as_legal_advice)
    _exactly_bool(own_grid_allowed)
    if replaces_police:
        raise ObservationError("not_police")
    if foreign_norm_binding:
        raise ObservationError("foreign_norm_refused")
    if treated_as_legal_advice:
        raise ObservationError("not_legal_advice")
    if not own_grid_allowed:
        raise ObservationError("grid_refused")
    return {
        "accepted": True,
        "cooperation": "where_records_exist",
        "own_grid_allowed": True,
    }
