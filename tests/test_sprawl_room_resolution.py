"""Room resolution is an observation. It stores nothing and moves no balance."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_room_resolution import ObservationError, check_room_resolution


def _code(caught: pytest.ExceptionInfo[ObservationError]) -> str:
    return caught.value.code


def _quiet(result: dict[str, object]) -> None:
    assert result["kind"] == "room_resolution"
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False


def test_inside_room() -> None:
    result = check_room_resolution(position_inside=True, room_id="hall")
    assert result["current_room_id"] == "hall"
    assert result["prior_room_id"] is None
    assert result["room_transition"] is False
    assert result["portal_traversal"] is False
    _quiet(result)


def test_open_node_space() -> None:
    result = check_room_resolution(position_inside=False, room_id=None)
    assert result["current_room_id"] is None
    assert result["prior_room_id"] is None
    assert result["room_transition"] is False
    assert result["portal_traversal"] is False
    _quiet(result)
    stale = check_room_resolution(position_inside=False, room_id="stale")
    assert stale["current_room_id"] is None
    assert stale["room_transition"] is False
    _quiet(stale)


def test_ordinary_crossing() -> None:
    result = check_room_resolution(
        position_inside=True,
        room_id="east",
        prior_room_id="west",
        transition=True,
        transition_kind="ordinary",
    )
    assert result["current_room_id"] == "east"
    assert result["prior_room_id"] == "west"
    assert result["room_transition"] is True
    assert result["portal_traversal"] is False
    _quiet(result)


def test_portal_crossing() -> None:
    result = check_room_resolution(
        position_inside=True,
        room_id="east",
        prior_room_id="west",
        transition=True,
        transition_kind="portal",
    )
    assert result["current_room_id"] == "east"
    assert result["prior_room_id"] == "west"
    assert result["room_transition"] is True
    assert result["portal_traversal"] is True
    _quiet(result)


def test_overlap_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_room_resolution(position_inside=True, room_id="hall", overlap=True)
    assert _code(caught) == "overlap"


def test_ui_cache_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_room_resolution(
            position_inside=True,
            room_id="hall",
            derived_from_geometry=False,
        )
    assert _code(caught) == "ui_cache"


def test_unknown_transition_kind_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_room_resolution(
            position_inside=True,
            room_id="hall",
            transition_kind="warp",
        )
    assert _code(caught) == "bad_transition"


def test_stillness_rejects_a_crossing_kind() -> None:
    for kind in ("ordinary", "portal"):
        with pytest.raises(ObservationError) as caught:
            check_room_resolution(
                position_inside=True,
                room_id="hall",
                transition=False,
                transition_kind=kind,
            )
        assert _code(caught) == "bad_transition"


def test_transition_rejects_kind_none() -> None:
    with pytest.raises(ObservationError) as caught:
        check_room_resolution(
            position_inside=True,
            room_id="east",
            prior_room_id="west",
            transition=True,
            transition_kind="none",
        )
    assert _code(caught) == "bad_transition"


def test_transition_requires_a_different_room() -> None:
    for kind in ("ordinary", "portal"):
        with pytest.raises(ObservationError) as caught:
            check_room_resolution(
                position_inside=True,
                room_id="hall",
                prior_room_id="hall",
                transition=True,
                transition_kind=kind,
            )
        assert _code(caught) == "bad_transition"
    with pytest.raises(ObservationError) as caught:
        check_room_resolution(
            position_inside=False,
            room_id=None,
            prior_room_id=None,
            transition=True,
            transition_kind="ordinary",
        )
    assert _code(caught) == "bad_transition"


def test_inside_without_room_id() -> None:
    for missing in (None, ""):
        with pytest.raises(ObservationError) as caught:
            check_room_resolution(position_inside=True, room_id=missing)
        assert _code(caught) == "id_missing"


def test_money_flags_are_refused() -> None:
    for flag in ("holds_sol", "writes_balance", "routes_sol"):
        with pytest.raises(ObservationError) as caught:
            check_room_resolution(
                position_inside=True,
                room_id="hall",
                **{flag: True},
            )
        assert _code(caught) == flag


def test_keyword_only() -> None:
    with pytest.raises(TypeError):
        check_room_resolution(True, "hall")  # type: ignore[misc]
