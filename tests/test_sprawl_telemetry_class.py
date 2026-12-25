"""Telemetry class is a semantic reading. It stores nothing and holds no balance."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_telemetry_class import (
    ObservationError,
    check_hard_telemetry,
    check_soft_telemetry,
)


def _hard(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "channel": "oxygen",
        "semantic": "level",
        "authoritative": True,
    }
    payload.update(overrides)
    return check_hard_telemetry(**payload)


def _soft(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "channel": "path",
        "semantic": "progress",
        "authoritative": False,
        "ghost": True,
        "confidence": 0.5,
    }
    payload.update(overrides)
    return check_soft_telemetry(**payload)


def test_hard_accept() -> None:
    result = _hard(ghost=False, transport_only=False)
    assert result == {
        "kind": "hard_telemetry",
        "readable": True,
        "stored": False,
        "authoritative": True,
        "ghost": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def test_soft_accept_echoes_confidence() -> None:
    result = _soft(confidence=1)
    assert result == {
        "kind": "soft_telemetry",
        "authoritative": False,
        "ghost": True,
        "confidence": 1,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    floated = _soft(confidence=0.0)
    assert floated["confidence"] == 0.0
    assert _soft(confidence=0)["confidence"] == 0
    assert _soft(confidence=1.0)["confidence"] == 1.0


def test_class_follows_semantics_not_transport() -> None:
    hard = _hard(channel="websocket", semantic="engine_temperature")
    soft = _soft(channel="sensor-bus", semantic="probable_pose", confidence=0.25)
    assert hard["kind"] == "hard_telemetry"
    assert hard["authoritative"] is True
    assert hard["ghost"] is False
    assert soft["kind"] == "soft_telemetry"
    assert soft["authoritative"] is False
    assert soft["ghost"] is True
    assert soft["confidence"] == 0.25


@pytest.mark.parametrize(
    "overrides",
    [
        {"channel": None},
        {"channel": ""},
        {"channel": 1},
        {"semantic": None},
        {"semantic": ""},
        {"semantic": 1},
    ],
)
def test_hard_missing_identity_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _hard(**overrides)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize(
    "overrides",
    [
        {"channel": None},
        {"channel": ""},
        {"channel": 1},
        {"semantic": None},
        {"semantic": ""},
        {"semantic": 1},
    ],
)
def test_soft_missing_identity_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _soft(**overrides)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("authoritative", [False, None, 1])
def test_hard_requires_authoritative(authoritative: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _hard(authoritative=authoritative)
    assert caught.value.code == "not_authoritative"


def test_hard_ghost_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _hard(ghost=True)
    assert caught.value.code == "ghost_as_truth"


def test_hard_transport_only_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _hard(transport_only=True)
    assert caught.value.code == "classified_by_transport"


@pytest.mark.parametrize("authoritative", [True, None, 1])
def test_soft_authoritative_is_refused(authoritative: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _soft(authoritative=authoritative)
    assert caught.value.code == "soft_as_hard"


@pytest.mark.parametrize("ghost", [False, None, 1])
def test_soft_requires_ghost(ghost: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _soft(ghost=ghost)
    assert caught.value.code == "not_ghost"


@pytest.mark.parametrize(
    "confidence",
    [None, "", "0.5", True, False, -0.01, 1.01, float("nan"), float("inf")],
)
def test_soft_confidence_missing(confidence: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _soft(confidence=confidence)
    assert caught.value.code == "confidence_missing"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_hard_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _hard(**{flag: True})
    assert caught.value.code == flag


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_soft_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _soft(**{flag: True})
    assert caught.value.code == flag


def test_hard_positional_is_type_error() -> None:
    with pytest.raises(TypeError):
        check_hard_telemetry("oxygen", "level", True)  # type: ignore[misc]


def test_soft_positional_is_type_error() -> None:
    with pytest.raises(TypeError):
        check_soft_telemetry("path", "progress", False, True, 0.5)  # type: ignore[misc]
