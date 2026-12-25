"""An agent reads the JSON. Neither visual layer runs."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_scaffold_agent import ObservationError, check_scaffold_agent


def _agent(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "reader_id": "agent-1",
        "room_id": "room-1",
        "reads_scene": True,
        "reads_messages": True,
        "reads_positions": True,
    }
    payload.update(overrides)
    return check_scaffold_agent(**payload)


def test_an_agent_reads_the_same_room_from_json() -> None:
    result = _agent()
    assert result == {
        "kind": "scaffold_agent",
        "readable": True,
        "stored": False,
        "joins": False,
        "reads_scene": True,
        "reads_messages": True,
        "reads_positions": True,
        "runs_scaffold": False,
        "runs_neural": False,
        "draws": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "reader_id": "agent-1",
        "room_id": "room-1",
    }


@pytest.mark.parametrize(
    "overrides",
    [
        {"reads_scene": False},
        {"reads_messages": False},
        {"reads_positions": False},
    ],
)
def test_a_missing_json_surface_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _agent(**overrides)
    assert caught.value.code == "json_missing"


@pytest.mark.parametrize("flag", ["runs_scaffold", "runs_neural"])
def test_a_visual_layer_is_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _agent(**{flag: True})
    assert caught.value.code == "no_visual_layer"


def test_a_draw_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _agent(draws=True)
    assert caught.value.code == "does_not_draw"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _agent(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"reader_id": None},
        {"room_id": ""},
    ],
)
def test_a_missing_id_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _agent(**overrides)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _agent(**{flag: True})
    assert caught.value.code == flag
