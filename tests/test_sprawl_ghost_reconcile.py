"""Reconciliation observation: one accept per outcome, and every refusal."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_ghost_reconcile import ObservationError, check_reconciliation


_COMMON = {
    "kind": "reconciliation",
    "readable": True,
    "stored": False,
    "authoritative_kept": True,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _code(caught: pytest.ExceptionInfo[ObservationError]) -> str:
    return caught.value.code


def _confirmed(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "subject_id": "subject-1",
        "outcome": "confirmed",
        "merged": True,
    }
    payload.update(overrides)
    return check_reconciliation(**payload)


def _diverged(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "subject_id": "subject-1",
        "outcome": "diverged",
        "corrected": True,
        "revision": True,
    }
    payload.update(overrides)
    return check_reconciliation(**payload)


def _fault(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "subject_id": "subject-1",
        "outcome": "fault",
        "alarm": True,
        "rolled_back": True,
        "surfaced": True,
        "auditable": True,
    }
    payload.update(overrides)
    return check_reconciliation(**payload)


def test_confirmed_merges_without_surfacing() -> None:
    assert _confirmed() == {
        **_COMMON,
        "outcome": "confirmed",
        "merged": True,
        "surfaced": False,
        "alarm": False,
    }


def test_diverged_corrects_with_revision() -> None:
    assert _diverged() == {
        **_COMMON,
        "outcome": "diverged",
        "corrected": True,
        "revision": True,
        "surfaced": False,
    }


def test_fault_rolls_back_and_surfaces() -> None:
    assert _fault() == {
        **_COMMON,
        "outcome": "fault",
        "alarm": True,
        "rolled_back": True,
        "surfaced": True,
        "auditable": True,
    }


@pytest.mark.parametrize("subject_id", ["", None, 1])
def test_refuses_id_missing(subject_id: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_reconciliation(subject_id=subject_id, outcome="confirmed", merged=True)
    assert _code(caught) == "id_missing"


@pytest.mark.parametrize("outcome", ["", None, "Confirmed", "critical", "ok"])
def test_refuses_bad_outcome(outcome: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_reconciliation(subject_id="subject-1", outcome=outcome, merged=True)
    assert _code(caught) == "bad_outcome"


def test_refuses_hard_rewrite_on_every_outcome() -> None:
    with pytest.raises(ObservationError) as confirmed:
        _confirmed(ghost_kept_over_hard=True)
    assert _code(confirmed) == "hard_rewrite"
    with pytest.raises(ObservationError) as diverged:
        _diverged(ghost_kept_over_hard=True)
    assert _code(diverged) == "hard_rewrite"
    with pytest.raises(ObservationError) as fault:
        _fault(ghost_kept_over_hard=True)
    assert _code(fault) == "hard_rewrite"


def test_refuses_confirmed_not_merged() -> None:
    with pytest.raises(ObservationError) as caught:
        _confirmed(merged=False)
    assert _code(caught) == "not_merged"


def test_refuses_confirmed_over_surfaced() -> None:
    with pytest.raises(ObservationError) as surfaced:
        _confirmed(surfaced=True)
    assert _code(surfaced) == "over_surfaced"
    with pytest.raises(ObservationError) as alarm:
        _confirmed(alarm=True)
    assert _code(alarm) == "over_surfaced"


def test_refuses_diverged_not_corrected() -> None:
    with pytest.raises(ObservationError) as corrected:
        _diverged(corrected=False)
    assert _code(corrected) == "not_corrected"
    with pytest.raises(ObservationError) as revision:
        _diverged(revision=False)
    assert _code(revision) == "not_corrected"
    with pytest.raises(ObservationError) as both:
        _diverged(corrected=False, revision=False)
    assert _code(both) == "not_corrected"


def test_refuses_diverged_over_surfaced() -> None:
    with pytest.raises(ObservationError) as surfaced:
        _diverged(surfaced=True)
    assert _code(surfaced) == "over_surfaced"
    with pytest.raises(ObservationError) as alarm:
        _diverged(alarm=True)
    assert _code(alarm) == "over_surfaced"


def test_refuses_fault_alarm_missing() -> None:
    with pytest.raises(ObservationError) as caught:
        _fault(alarm=False)
    assert _code(caught) == "alarm_missing"


def test_refuses_fault_not_rolled_back() -> None:
    with pytest.raises(ObservationError) as caught:
        _fault(rolled_back=False)
    assert _code(caught) == "not_rolled_back"


def test_refuses_fault_that_stays_local() -> None:
    with pytest.raises(ObservationError) as caught:
        _fault(surfaced=False)
    assert _code(caught) == "not_surfaced"


def test_refuses_fault_not_auditable() -> None:
    with pytest.raises(ObservationError) as caught:
        _fault(auditable=False)
    assert _code(caught) == "not_auditable"


def test_refuses_holds_sol() -> None:
    with pytest.raises(ObservationError) as caught:
        _confirmed(holds_sol=True)
    assert _code(caught) == "holds_sol"


def test_refuses_writes_balance() -> None:
    with pytest.raises(ObservationError) as caught:
        _diverged(writes_balance=True)
    assert _code(caught) == "writes_balance"


def test_refuses_routes_sol() -> None:
    with pytest.raises(ObservationError) as caught:
        _fault(routes_sol=True)
    assert _code(caught) == "routes_sol"


def test_keyword_only() -> None:
    with pytest.raises(TypeError):
        check_reconciliation("subject-1", outcome="confirmed")  # type: ignore[misc]
