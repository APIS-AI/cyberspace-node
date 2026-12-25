"""A granted write names the position the node commits. The check does not commit it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_stream_write import ObservationError, check_stream_write


def _write(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "plugin_id": "plugin-1",
        "body_id": "body-1",
        "room_id": "room-9",
        "position_x": 1,
        "position_y": 2,
        "position_z": 3,
        "carried_x": 1,
        "carried_y": 2,
        "carried_z": 3,
        "granted": True,
        "carried": True,
    }
    payload.update(overrides)
    return check_stream_write(**payload)


def test_accept_echoes_the_position_the_stream_carries() -> None:
    result = _write()
    assert result == {
        "kind": "stream_write",
        "readable": True,
        "stored": False,
        "joins": False,
        "commits": False,
        "carried": True,
        "committed_by": "node",
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "plugin_id": "plugin-1",
        "body_id": "body-1",
        "room_id": "room-9",
        "position_x": 1,
        "position_y": 2,
        "position_z": 3,
    }


def test_open_node_space_still_carries_the_position() -> None:
    result = _write(room_id=None, position_x=0, position_y=0.0, position_z=0, carried_x=0, carried_y=0.0, carried_z=0)
    assert result["room_id"] is None
    assert result["position_x"] == 0
    assert result["position_y"] == 0.0
    assert result["carried"] is True
    assert result["commits"] is False
    assert result["stored"] is False


def test_a_write_without_a_grant_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _write(granted=False)
    assert caught.value.code == "grant_required"


@pytest.mark.parametrize("source", ["identity", "registry", "klaw", "plugin"])
def test_only_the_node_commits_the_position(source: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _write(committed_by=source)
    assert caught.value.code == "not_node"


def test_a_different_carried_position_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _write(carried_x=4)
    assert caught.value.code == "stream_mismatch"


def test_a_stream_that_does_not_carry_the_position_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _write(carried=False)
    assert caught.value.code == "not_carried"


def test_the_check_does_not_commit() -> None:
    with pytest.raises(ObservationError) as caught:
        _write(commits=True)
    assert caught.value.code == "does_not_commit"


def test_looking_does_not_join() -> None:
    with pytest.raises(ObservationError) as caught:
        _write(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"plugin_id": None},
        {"body_id": ""},
        {"position_x": None},
        {"position_z": float("nan")},
        {"carried_y": float("inf")},
    ],
)
def test_a_missing_identity_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _write(**overrides)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _write(**{flag: True})
    assert caught.value.code == flag


def test_the_check_does_not_import_the_runtime() -> None:
    text = Path(__file__).resolve().parents[1].joinpath("sprawl_stream_write.py").read_text(encoding="utf-8")
    assert "sprawl_node_runtime" not in text
    assert "import sprawl_stream_" not in text
