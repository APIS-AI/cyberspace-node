"""A client may draw ahead. The next packet replaces that guess."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_stream_guess import ObservationError, check_stream_guess


def _guess(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "body_id": "body-1",
        "guess_x": 1,
        "guess_y": 2,
        "guess_z": 3,
        "packet_x": 4,
        "packet_y": 5,
        "packet_z": 6,
        "between_packets": True,
        "replaced": True,
        "resolved": True,
    }
    payload.update(overrides)
    return check_stream_guess(**payload)


def test_the_next_packet_replaces_the_guess() -> None:
    result = _guess()
    assert result == {
        "kind": "stream_guess",
        "readable": True,
        "stored": False,
        "joins": False,
        "replaced": True,
        "resolved": True,
        "draws": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "body_id": "body-1",
        "guess_x": 1,
        "guess_y": 2,
        "guess_z": 3,
        "position_x": 4,
        "position_y": 5,
        "position_z": 6,
    }


def test_a_correct_guess_is_still_replaced() -> None:
    result = _guess(packet_x=1, packet_y=2, packet_z=3)
    assert result["guess_x"] == 1
    assert result["position_x"] == 1
    assert result["position_y"] == 2
    assert result["position_z"] == 3
    assert result["stored"] is False
    assert result["replaced"] is True
    assert result["draws"] is False


def test_a_guess_that_is_stored_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _guess(stored=True)
    assert caught.value.code == "not_stored"


def test_a_guess_the_packet_does_not_replace_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _guess(replaced=False)
    assert caught.value.code == "next_packet"


def test_a_guess_outside_the_gap_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _guess(between_packets=False)
    assert caught.value.code == "between_packets"


def test_a_packet_the_node_did_not_resolve_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _guess(resolved=False)
    assert caught.value.code == "not_resolved"


def test_a_draw_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _guess(draws=True)
    assert caught.value.code == "does_not_draw"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _guess(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"body_id": None},
        {"guess_x": None},
        {"packet_y": float("nan")},
        {"packet_z": ""},
    ],
)
def test_a_missing_measure_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _guess(**overrides)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _guess(**{flag: True})
    assert caught.value.code == flag
