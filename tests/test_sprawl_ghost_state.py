"""Ghost state is a local observation. It stores nothing and is not signed truth."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_ghost_state import ObservationError, check_ghost_state


def _ghost(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "subject_id": "subject-1",
        "confidence": 0.5,
        "freshness": "fresh",
        "local": True,
        "yields": True,
    }
    payload.update(overrides)
    return check_ghost_state(**payload)


@pytest.mark.parametrize("confidence", [0, 1, 0.5])
@pytest.mark.parametrize(
    "freshness",
    ["fresh", "predicted", "stale", "faulted"],
)
def test_accepts_confidence_for_each_freshness(
    confidence: int | float,
    freshness: str,
) -> None:
    result = _ghost(confidence=confidence, freshness=freshness)
    assert result == {
        "kind": "ghost_state",
        "readable": True,
        "stored": False,
        "authoritative": False,
        "yields": True,
        "local": True,
        "confidence": confidence,
        "freshness": freshness,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def test_explicit_false_flags_still_accept() -> None:
    result = _ghost(
        marked_authoritative=False,
        signed_as_truth=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    assert result["kind"] == "ghost_state"
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["authoritative"] is False
    assert result["yields"] is True
    assert result["local"] is True
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False


@pytest.mark.parametrize("subject_id", [None, "", 1, b"subject-1", True])
def test_subject_id_missing(subject_id: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _ghost(subject_id=subject_id)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize(
    "confidence",
    [None, "", "0.5", True, False, -0.01, 1.01, 2, -1],
)
def test_confidence_missing(confidence: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _ghost(confidence=confidence)
    assert caught.value.code == "confidence_missing"


@pytest.mark.parametrize(
    "freshness",
    [None, "", "live", "Fresh", "FRESH", 1, True],
)
def test_bad_freshness(freshness: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _ghost(freshness=freshness)
    assert caught.value.code == "bad_state"


@pytest.mark.parametrize("local", [False, None, 1, "true"])
def test_not_local(local: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _ghost(local=local)
    assert caught.value.code == "not_local"


@pytest.mark.parametrize("flag", [False, None, 0, "true"])
def test_does_not_yield(flag: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _ghost(yields=flag)
    assert caught.value.code == "does_not_yield"


def test_marked_authoritative_is_ghost_as_truth() -> None:
    with pytest.raises(ObservationError) as caught:
        _ghost(marked_authoritative=True)
    assert caught.value.code == "ghost_as_truth"


def test_signed_as_truth_is_ghost_as_truth() -> None:
    with pytest.raises(ObservationError) as caught:
        _ghost(signed_as_truth=True)
    assert caught.value.code == "ghost_as_truth"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _ghost(**{flag: True})
    assert caught.value.code == flag


def test_positional_arguments_are_rejected() -> None:
    with pytest.raises(TypeError):
        check_ghost_state("subject-1", 1, "fresh", True, True)  # type: ignore[misc]
