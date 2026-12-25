"""Telemetry affordances are semantic sockets. They store nothing."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_telemetry_affordance import ObservationError, check_affordance


def _check(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "object_id": "rover-1",
        "affordance": "telemetry_socket",
        "channel": "pose",
        "subscribes": "hard",
    }
    payload.update(overrides)
    return check_affordance(**payload)


def test_accept_hard_subscription() -> None:
    result = _check()
    assert result == {
        "kind": "affordance",
        "readable": True,
        "stored": False,
        "subscribes": "hard",
        "raw_media": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "object_id": "rover-1",
        "affordance": "telemetry_socket",
        "channel": "pose",
    }


def test_accept_ghost_subscription() -> None:
    result = _check(
        object_id="artifact-9",
        affordance="heat_curve",
        channel="temperature",
        subscribes="ghost",
    )
    assert result["kind"] == "affordance"
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["subscribes"] == "ghost"
    assert result["raw_media"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert result["object_id"] == "artifact-9"
    assert result["affordance"] == "heat_curve"
    assert result["channel"] == "temperature"


@pytest.mark.parametrize(
    "affordance",
    ["telemetry_socket", "heat_curve", "state_channels", "custom_socket"],
)
def test_affordance_names_are_open(affordance: str) -> None:
    result = _check(affordance=affordance, subscribes="ghost")
    assert result["affordance"] == affordance
    assert result["subscribes"] == "ghost"
    assert result["stored"] is False


@pytest.mark.parametrize("field", ["object_id", "affordance", "channel"])
@pytest.mark.parametrize("value", [None, "", 0, False])
def test_missing_identity_is_refused(field: str, value: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _check(**{field: value})
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize(
    "subscribes",
    [None, "", "soft", "HARD", "both", True, 1],
)
def test_bad_subscribe_is_refused(subscribes: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _check(subscribes=subscribes)
    assert caught.value.code == "bad_subscribe"


@pytest.mark.parametrize("flag", ["raw_video", "full_stream"])
def test_raw_media_is_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _check(**{flag: True})
    assert caught.value.code == "raw_media"


def test_renderer_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _check(renderer_defined=True)
    assert caught.value.code == "renderer"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _check(**{flag: True})
    assert caught.value.code == flag


def test_false_flags_stay_readable() -> None:
    result = _check(
        raw_video=False,
        full_stream=False,
        renderer_defined=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["raw_media"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False


def test_keyword_only() -> None:
    with pytest.raises(TypeError):
        check_affordance("rover-1", "telemetry_socket", "pose", "hard")
