"""Room membership: half-open cuboids, open space, and boundary crossing."""

from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_room_membership import (
    RoomMembershipError,
    check_boundary_crossing,
    check_room_authoring,
    check_room_membership,
)


NODE_MIN = [0, 0, 0]
NODE_MAX = [10, 10, 10]

WEST = {"room_id": "west", "min": [0, 0, 0], "max": [2, 2, 2]}
EAST = {"room_id": "east", "min": [2, 0, 0], "max": [4, 2, 2]}
OVERLAP = {"room_id": "east", "min": [1, 0, 0], "max": [3, 2, 2]}


def _code(caught: pytest.ExceptionInfo[RoomMembershipError]) -> str:
    return caught.value.code


def _quiet(result: dict[str, object]) -> None:
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert result["owner_moved"] is False


def test_shared_face_is_not_an_overlap() -> None:
    rooms = [copy.deepcopy(WEST), copy.deepcopy(EAST)]
    snapshot = copy.deepcopy(rooms)
    for axis in (0, 1, 2):
        left = {"room_id": "west", "min": [0, 0, 0], "max": [4, 4, 4]}
        right = {"room_id": "east", "min": [0, 0, 0], "max": [4, 4, 4]}
        right["min"][axis] = 4
        right["max"][axis] = 8
        result = check_room_authoring(rooms=[left, right])
        _quiet(result)
    result = check_room_authoring(rooms=rooms)
    _quiet(result)
    assert rooms == snapshot


def test_interior_overlap_is_refused() -> None:
    with pytest.raises(RoomMembershipError) as caught:
        check_room_authoring(rooms=[WEST, OVERLAP])
    assert _code(caught) == "overlap"
    for axis in (0, 1, 2):
        left = {"room_id": "west", "min": [0, 0, 0], "max": [4, 4, 4]}
        right = {"room_id": "east", "min": [0, 0, 0], "max": [4, 4, 4]}
        right["min"][axis] = 3
        right["max"][axis] = 6
        with pytest.raises(RoomMembershipError) as axis_caught:
            check_room_authoring(rooms=[left, right])
        assert _code(axis_caught) == "overlap"


def test_point_in_one_room() -> None:
    rooms = [WEST, EAST]
    result = check_room_membership(
        point=[1, 1, 1],
        rooms=rooms,
        node_min=NODE_MIN,
        node_max=NODE_MAX,
    )
    assert result["room_id"] == "west"
    assert result["home_fallback"] is False
    assert result["outside_room"] is False
    assert result["ejected"] is False
    _quiet(result)
    on_face = check_room_membership(
        point=[2, 1, 1],
        rooms=rooms,
        node_min=NODE_MIN,
        node_max=NODE_MAX,
    )
    assert on_face["room_id"] == "east"
    assert on_face["ejected"] is False
    _quiet(on_face)


def test_open_space_inside_the_node_is_not_ejection() -> None:
    result = check_room_membership(
        point=[5, 1, 1],
        rooms=[WEST, EAST],
        node_min=NODE_MIN,
        node_max=NODE_MAX,
    )
    assert result["room_id"] is None
    assert result["outside_room"] is True
    assert result["home_fallback"] is False
    assert result["ejected"] is False
    _quiet(result)


def test_point_outside_the_node_falls_home() -> None:
    for point in ([-1, 1, 1], [10, 1, 1], [1, 10, 1], [1, 1, 10]):
        result = check_room_membership(
            point=point,
            rooms=[WEST, EAST],
            node_min=NODE_MIN,
            node_max=NODE_MAX,
        )
        assert result["room_id"] is None
        assert result["home_fallback"] is True
        assert result["ejected"] is False
        _quiet(result)
    on_min = check_room_membership(
        point=[0, 0, 0],
        rooms=[],
        node_min=NODE_MIN,
        node_max=NODE_MAX,
    )
    assert on_min["outside_room"] is True
    assert on_min["home_fallback"] is False
    assert on_min["ejected"] is False


def test_adjacency_does_not_cross() -> None:
    with pytest.raises(RoomMembershipError) as caught:
        check_boundary_crossing(boundary_mode="solid", adjacency_only=True)
    assert _code(caught) == "not_traversable"
    with pytest.raises(RoomMembershipError) as portal_caught:
        check_boundary_crossing(
            boundary_mode="portal",
            portal_valid=True,
            adjacency_only=True,
        )
    assert _code(portal_caught) == "not_traversable"


def test_passable_side_crosses() -> None:
    result = check_boundary_crossing(boundary_mode="passable")
    assert result["traversable"] is True
    _quiet(result)
    adjacent = check_boundary_crossing(boundary_mode="passable", adjacency_only=True)
    assert adjacent["traversable"] is True
    _quiet(adjacent)


def test_valid_portal_crosses() -> None:
    result = check_boundary_crossing(boundary_mode="portal", portal_valid=True)
    assert result["traversable"] is True
    _quiet(result)


@pytest.mark.parametrize(
    ("caller", "kwargs", "code"),
    [
        (check_room_authoring, {"rooms": [WEST], "holds_sol": True}, "holds_sol"),
        (
            check_room_authoring,
            {"rooms": [WEST], "writes_balance": True},
            "writes_balance",
        ),
        (check_room_authoring, {"rooms": [WEST], "routes_sol": True}, "routes_sol"),
        (
            check_room_membership,
            {
                "point": [1, 1, 1],
                "rooms": [WEST],
                "node_min": NODE_MIN,
                "node_max": NODE_MAX,
                "holds_sol": True,
            },
            "holds_sol",
        ),
        (
            check_room_membership,
            {
                "point": [1, 1, 1],
                "rooms": [WEST],
                "node_min": NODE_MIN,
                "node_max": NODE_MAX,
                "writes_balance": True,
            },
            "writes_balance",
        ),
        (
            check_room_membership,
            {
                "point": [1, 1, 1],
                "rooms": [WEST],
                "node_min": NODE_MIN,
                "node_max": NODE_MAX,
                "routes_sol": True,
            },
            "routes_sol",
        ),
        (
            check_boundary_crossing,
            {"boundary_mode": "passable", "holds_sol": True},
            "holds_sol",
        ),
        (
            check_boundary_crossing,
            {"boundary_mode": "passable", "writes_balance": True},
            "writes_balance",
        ),
        (
            check_boundary_crossing,
            {"boundary_mode": "passable", "routes_sol": True},
            "routes_sol",
        ),
        (check_room_authoring, {"rooms": [{"min": [0, 0, 0], "max": [1, 1, 1]}]}, "bad_room"),
        (
            check_room_authoring,
            {"rooms": [{"room_id": "", "min": [0, 0, 0], "max": [1, 1, 1]}]},
            "bad_room",
        ),
        (
            check_room_authoring,
            {"rooms": [{"room_id": "flat", "min": [0, 0, 0], "max": [1, 1, 0]}]},
            "bad_room",
        ),
        (
            check_room_authoring,
            {"rooms": [{"room_id": "backwards", "min": [2, 0, 0], "max": [1, 1, 1]}]},
            "bad_room",
        ),
        (check_room_authoring, {"rooms": [WEST, OVERLAP]}, "overlap"),
        (
            check_room_membership,
            {
                "point": [1, 1, 1],
                "rooms": [WEST, OVERLAP],
                "node_min": NODE_MIN,
                "node_max": NODE_MAX,
            },
            "ambiguous",
        ),
        (check_boundary_crossing, {"boundary_mode": "open"}, "bad_boundary"),
        (check_boundary_crossing, {"boundary_mode": ""}, "bad_boundary"),
        (check_boundary_crossing, {"boundary_mode": "solid"}, "not_traversable"),
        (
            check_boundary_crossing,
            {"boundary_mode": "visible_non_colliding"},
            "not_traversable",
        ),
        (
            check_boundary_crossing,
            {"boundary_mode": "invisible_colliding"},
            "not_traversable",
        ),
        (
            check_boundary_crossing,
            {"boundary_mode": "portal", "portal_valid": False},
            "not_traversable",
        ),
    ],
)
def test_refusal_codes(caller: object, kwargs: dict[str, object], code: str) -> None:
    with pytest.raises(RoomMembershipError) as caught:
        caller(**kwargs)  # type: ignore[operator]
    assert _code(caught) == code
    assert caught.value.code == code
