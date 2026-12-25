"""Observe local ghost state.

protocol/specs/SPRAWL_PREDICTIVE_GHOSTING_AND_TELEMETRY_SPEC_V1.md section 2.
Ghost state is local, may be wrong, carries confidence and freshness, and
yields to authoritative state. It is not signed truth. This module writes
nothing, stores nothing, calls no Solana, keeps no balance, and does not
import the node runtime.
"""

from __future__ import annotations


_FRESHNESS = frozenset({"fresh", "predicted", "stale", "faulted"})


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _subject_id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("id_missing")
    return value


def _confidence(value: object) -> int | float:
    if type(value) not in (int, float):
        raise ObservationError("confidence_missing")
    if not 0 <= value <= 1:
        raise ObservationError("confidence_missing")
    return value


def _freshness(value: object) -> str:
    if type(value) is not str or value not in _FRESHNESS:
        raise ObservationError("bad_state")
    return value


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_ghost_state(
    *,
    subject_id: str,
    confidence: int | float,
    freshness: str,
    local: bool,
    yields: bool,
    marked_authoritative: bool = False,
    signed_as_truth: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one local ghost state. Nothing is stored."""
    _subject_id(subject_id)
    seen_confidence = _confidence(confidence)
    seen_freshness = _freshness(freshness)
    if local is not True:
        raise ObservationError("not_local")
    if yields is not True:
        raise ObservationError("does_not_yield")
    _refuse_when_true(marked_authoritative, "ghost_as_truth")
    _refuse_when_true(signed_as_truth, "ghost_as_truth")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "ghost_state",
        "readable": True,
        "stored": False,
        "authoritative": False,
        "yields": True,
        "local": True,
        "confidence": seen_confidence,
        "freshness": seen_freshness,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
