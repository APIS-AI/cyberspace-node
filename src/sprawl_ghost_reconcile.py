"""Observe reconciliation of a ghost against later authoritative state.

protocol/specs/SPRAWL_PREDICTIVE_GHOSTING_AND_TELEMETRY_SPEC_V1.md
section Reconciliation. Authoritative state wins. A ghost must not stay
over a hard fact. This module writes nothing, stores nothing, moves no
balance, and does not rewrite ownership. It does not import the node
runtime, Solana, sqlite, or any other sprawl module.
"""

from __future__ import annotations


_OUTCOMES = frozenset({"confirmed", "diverged", "fault"})


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def _require_true(value: object, code: str) -> None:
    if value is not True:
        raise ObservationError(code)


def check_reconciliation(
    *,
    subject_id: object,
    outcome: object,
    ghost_kept_over_hard: object = False,
    merged: object = False,
    corrected: object = False,
    revision: object = False,
    alarm: object = False,
    rolled_back: object = False,
    surfaced: object = False,
    auditable: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Compare one ghost to authoritative state. Nothing is stored."""
    if type(subject_id) is not str or subject_id == "":
        raise ObservationError("id_missing")
    if type(outcome) is not str or outcome not in _OUTCOMES:
        raise ObservationError("bad_outcome")
    _refuse_when_true(ghost_kept_over_hard, "hard_rewrite")
    if outcome == "confirmed":
        _require_true(merged, "not_merged")
        _refuse_when_true(surfaced, "over_surfaced")
        _refuse_when_true(alarm, "over_surfaced")
    elif outcome == "diverged":
        if corrected is not True or revision is not True:
            raise ObservationError("not_corrected")
        _refuse_when_true(surfaced, "over_surfaced")
        _refuse_when_true(alarm, "over_surfaced")
    else:
        _require_true(alarm, "alarm_missing")
        _require_true(rolled_back, "not_rolled_back")
        _require_true(surfaced, "not_surfaced")
        _require_true(auditable, "not_auditable")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    card: dict[str, object] = {
        "kind": "reconciliation",
        "readable": True,
        "stored": False,
        "outcome": outcome,
        "authoritative_kept": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    if outcome == "confirmed":
        card["merged"] = True
        card["surfaced"] = False
        card["alarm"] = False
    elif outcome == "diverged":
        card["corrected"] = True
        card["revision"] = True
        card["surfaced"] = False
    else:
        card["alarm"] = True
        card["rolled_back"] = True
        card["surfaced"] = True
        card["auditable"] = True
    return card
