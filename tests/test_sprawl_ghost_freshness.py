"""Ghost freshness is a clock reading. It stores nothing."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_ghost_freshness import ObservationError, check_ghost_freshness


def _check(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "channel": "pose",
        "confidence": 0.75,
        "predicted_at": 10,
        "authoritative_base_at": 0,
        "stale_after": 100,
        "now": 40,
        "fault_after": 200,
        "predicted": False,
        "observed_state": "fresh",
    }
    payload.update(overrides)
    return check_ghost_freshness(**payload)


def _accepted(state: str, silence: bool = False) -> dict[str, object]:
    return {
        "kind": "ghost_freshness",
        "readable": True,
        "stored": False,
        "state": state,
        "silence": silence,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def test_accept_fresh() -> None:
    assert _check(confidence=0) == _accepted("fresh")
    assert _check(confidence=1, now=99.5, predicted_at=1.5) == _accepted("fresh")


def test_accept_predicted() -> None:
    assert _check(predicted=True, observed_state="predicted") == _accepted("predicted")


def test_accept_stale() -> None:
    assert _check(
        now=100,
        predicted=True,
        observed_state="stale",
        fault_after=None,
    ) == _accepted("stale")
    assert _check(now=150.0, observed_state="stale") == _accepted("stale")


def test_accept_faulted() -> None:
    assert _check(
        now=200,
        predicted=True,
        observed_state="faulted",
    ) == _accepted("faulted")
    assert _check(now=500, fault_after=200.0, observed_state="faulted") == _accepted(
        "faulted"
    )


def test_silence_stays_predicted() -> None:
    result = _check(
        silence=True,
        treated_as_proof=False,
        predicted=True,
        now=40,
        observed_state="predicted",
    )
    assert result == _accepted("predicted", silence=True)


def test_silence_is_stale() -> None:
    result = _check(
        silence=True,
        now=100,
        predicted=True,
        observed_state="stale",
    )
    assert result == _accepted("stale", silence=True)


def test_silence_at_fault_is_faulted() -> None:
    result = _check(
        silence=True,
        now=200,
        predicted=True,
        observed_state="faulted",
    )
    assert result == _accepted("faulted", silence=True)


def test_confidence_does_not_rewrite_clocks() -> None:
    assert _check(
        confidence=1,
        now=100,
        predicted=True,
        observed_state="stale",
    ) == _accepted("stale")
    assert _check(confidence=0, observed_state="fresh") == _accepted("fresh")


def test_fault_precedes_stale() -> None:
    assert _check(
        stale_after=300,
        fault_after=150,
        now=150,
        predicted=True,
        observed_state="faulted",
    ) == _accepted("faulted")


@pytest.mark.parametrize("value", [None, "", 0, False, "pose "])
def test_channel_identity(value: object) -> None:
    if value == "pose ":
        assert _check(channel=value)["state"] == "fresh"
        return
    with pytest.raises(ObservationError) as caught:
        _check(channel=value)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize(
    "field",
    ["predicted_at", "authoritative_base_at", "stale_after", "now"],
)
@pytest.mark.parametrize("value", [None, "", True, False, "10"])
def test_clock_identity(field: str, value: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _check(**{field: value})
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("value", ["", True, False, "200"])
def test_bad_fault_after(value: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _check(fault_after=value)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize(
    "value",
    [None, "", True, False, -0.01, 1.01, 2, "0.5"],
)
def test_confidence_missing(value: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _check(confidence=value)
    assert caught.value.code == "confidence_missing"


@pytest.mark.parametrize(
    "overrides",
    [
        {"observed_state": None},
        {"observed_state": ""},
        {"observed_state": "FRESH"},
        {"observed_state": "live"},
        {"predicted": "yes"},
        {"predicted": 1},
        {"silence": 1},
        {"treated_as_proof": "yes"},
        {"predicted": True, "observed_state": "fresh"},
        {"observed_state": "predicted"},
        {"observed_state": "stale"},
        {"observed_state": "faulted"},
        {"now": 100, "observed_state": "fresh"},
        {"now": 100, "predicted": True, "observed_state": "predicted"},
        {"now": 200, "observed_state": "stale"},
        {
            "silence": True,
            "now": 100,
            "predicted": True,
            "observed_state": "fresh",
        },
    ],
)
def test_bad_state(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _check(**overrides)
    assert caught.value.code == "bad_state"


def test_silence_treated_as_proof() -> None:
    with pytest.raises(ObservationError) as caught:
        _check(
            silence=True,
            treated_as_proof=True,
            predicted=True,
            observed_state="predicted",
        )
    assert caught.value.code == "silence_as_proof"


def test_proof_flag_without_silence_is_not_proof() -> None:
    assert _check(silence=False, treated_as_proof=True) == _accepted("fresh")


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _check(**{flag: True})
    assert caught.value.code == flag


def test_keyword_only() -> None:
    with pytest.raises(TypeError):
        check_ghost_freshness(  # type: ignore[misc]
            "pose",
            0.75,
            10,
            0,
            100,
            40,
            "fresh",
            False,
        )
