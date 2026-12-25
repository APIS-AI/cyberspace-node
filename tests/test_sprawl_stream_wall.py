"""A wall in the stream cuts the view only when the node marks it blocking."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_stream_wall import ObservationError, check_stream_wall


def _wall(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "wall_id": "wall-1",
        "room_id": "room-9",
        "in_stream": True,
        "blocking": True,
        "cuts_view": True,
    }
    payload.update(overrides)
    return check_stream_wall(**payload)


def test_a_blocking_wall_cuts_the_view() -> None:
    result = _wall()
    assert result == {
        "kind": "stream_wall",
        "readable": True,
        "stored": False,
        "joins": False,
        "hides": False,
        "in_stream": True,
        "cuts_view": True,
        "marked_by": "node",
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "wall_id": "wall-1",
        "room_id": "room-9",
        "blocking": True,
    }


def test_a_wall_the_node_did_not_mark_does_not_cut() -> None:
    result = _wall(blocking=False, cuts_view=False)
    assert result["in_stream"] is True
    assert result["blocking"] is False
    assert result["cuts_view"] is False
    assert result["marked_by"] == "node"
    assert result["hides"] is False
    assert result["stored"] is False


def test_open_node_space_can_hold_a_wall() -> None:
    result = _wall(room_id=None)
    assert result["room_id"] is None
    assert result["cuts_view"] is True
    assert result["joins"] is False


def test_a_wall_outside_the_stream_does_not_cut() -> None:
    with pytest.raises(ObservationError) as caught:
        _wall(in_stream=False)
    assert caught.value.code == "not_in_stream"


def test_a_cut_without_the_mark_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _wall(blocking=False, cuts_view=True)
    assert caught.value.code == "not_the_mark"


def test_a_mark_that_does_not_cut_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _wall(blocking=True, cuts_view=False)
    assert caught.value.code == "not_the_mark"


@pytest.mark.parametrize("source", ["client", "identity", "registry", "klaw"])
def test_only_the_node_marks_the_wall(source: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _wall(marked_by=source)
    assert caught.value.code == "not_node"


def test_the_check_does_not_hide_a_body() -> None:
    with pytest.raises(ObservationError) as caught:
        _wall(hides=True)
    assert caught.value.code == "does_not_hide"


def test_looking_does_not_join() -> None:
    with pytest.raises(ObservationError) as caught:
        _wall(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize(
    "overrides",
    [
        {"wall_id": ""},
        {"node_id": None},
        {"room_id": ""},
    ],
)
def test_a_missing_identity_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _wall(**overrides)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _wall(**{flag: True})
    assert caught.value.code == flag


def test_the_check_does_not_import_the_runtime() -> None:
    text = Path(__file__).resolve().parents[1].joinpath("sprawl_stream_wall.py").read_text(encoding="utf-8")
    assert "sprawl_node_runtime" not in text
    assert "import sprawl_stream_" not in text
