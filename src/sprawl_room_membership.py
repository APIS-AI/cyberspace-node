"""Observe room membership from a point inside a node.

protocol/specs/SPRAWL_WORLD_TOPOLOGY_SPEC_V1.md sections 7 and 8.
Rooms are half-open cuboids: min is inclusive and max is exclusive.
A shared face is not an overlap. Adjacency alone does not cross a boundary.
This module writes nothing, keeps no balance, stores no geometry, and does
not move an owner.
"""

from __future__ import annotations


class RoomMembershipError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_BOUNDARY_MODES = frozenset(
    {
        "solid",
        "visible_non_colliding",
        "invisible_colliding",
        "passable",
        "portal",
    }
)

_AXES = (0, 1, 2)


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise RoomMembershipError(code)


def _money(*, holds_sol: bool, writes_balance: bool, routes_sol: bool) -> None:
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")


def _quiet(extra: dict[str, object] | None = None) -> dict[str, object]:
    result: dict[str, object] = {
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "owner_moved": False,
    }
    if extra:
        result.update(extra)
    return result


def _number(value: object) -> int | float:
    if type(value) not in (int, float):
        raise RoomMembershipError("bad_room")
    return value


def _corner(value: object) -> tuple[int | float, int | float, int | float]:
    if type(value) not in (list, tuple) or len(value) != 3:
        raise RoomMembershipError("bad_room")
    return (_number(value[0]), _number(value[1]), _number(value[2]))


def _strict_box(
    low: object, high: object
) -> tuple[tuple[int | float, int | float, int | float], tuple[int | float, int | float, int | float]]:
    minimum = _corner(low)
    maximum = _corner(high)
    if any(not minimum[axis] < maximum[axis] for axis in _AXES):
        raise RoomMembershipError("bad_room")
    return minimum, maximum


def _room_id(value: object) -> str:
    if type(value) is not str or value == "":
        raise RoomMembershipError("bad_room")
    return value


def _read_rooms(
    rooms: object,
) -> list[tuple[str, tuple[int | float, int | float, int | float], tuple[int | float, int | float, int | float]]]:
    if type(rooms) is not list:
        raise RoomMembershipError("bad_room")
    parsed: list[
        tuple[str, tuple[int | float, int | float, int | float], tuple[int | float, int | float, int | float]]
    ] = []
    for room in rooms:
        if type(room) is not dict or "room_id" not in room or "min" not in room or "max" not in room:
            raise RoomMembershipError("bad_room")
        parsed.append((_room_id(room["room_id"]), *_strict_box(room["min"], room["max"])))
    return parsed


def _contains(
    point: tuple[int | float, int | float, int | float],
    minimum: tuple[int | float, int | float, int | float],
    maximum: tuple[int | float, int | float, int | float],
) -> bool:
    return all(minimum[axis] <= point[axis] < maximum[axis] for axis in _AXES)


def _interiors_overlap(
    left: tuple[tuple[int | float, int | float, int | float], tuple[int | float, int | float, int | float]],
    right: tuple[tuple[int | float, int | float, int | float], tuple[int | float, int | float, int | float]],
) -> bool:
    left_min, left_max = left
    right_min, right_max = right
    return all(
        left_min[axis] < right_max[axis] and right_min[axis] < left_max[axis] for axis in _AXES
    )


def check_room_authoring(
    *,
    rooms: object,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Reject overlapping cuboids. A shared face is valid. Nothing is stored."""
    _money(holds_sol=holds_sol, writes_balance=writes_balance, routes_sol=routes_sol)
    parsed = _read_rooms(rooms)
    for index, left in enumerate(parsed):
        left_box = (left[1], left[2])
        for right in parsed[index + 1 :]:
            if _interiors_overlap(left_box, (right[1], right[2])):
                raise RoomMembershipError("overlap")
    return _quiet()


def check_room_membership(
    *,
    point: object,
    rooms: object,
    node_min: object,
    node_max: object,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Resolve the one room that contains a point. Outside the node goes home."""
    _money(holds_sol=holds_sol, writes_balance=writes_balance, routes_sol=routes_sol)
    where = _corner(point)
    node_box = _strict_box(node_min, node_max)
    parsed = _read_rooms(rooms)
    if not _contains(where, node_box[0], node_box[1]):
        return _quiet(
            {
                "room_id": None,
                "home_fallback": True,
                "outside_room": False,
                "ejected": False,
            }
        )
    contained = [
        room_id
        for room_id, minimum, maximum in parsed
        if _contains(where, minimum, maximum)
    ]
    if len(contained) > 1:
        raise RoomMembershipError("ambiguous")
    if len(contained) == 1:
        return _quiet(
            {
                "room_id": contained[0],
                "home_fallback": False,
                "outside_room": False,
                "ejected": False,
            }
        )
    return _quiet(
        {
            "room_id": None,
            "home_fallback": False,
            "outside_room": True,
            "ejected": False,
        }
    )


def check_boundary_crossing(
    *,
    boundary_mode: object,
    portal_valid: bool = False,
    adjacency_only: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Allow a crossing only through a passable side or a valid portal."""
    _money(holds_sol=holds_sol, writes_balance=writes_balance, routes_sol=routes_sol)
    if type(boundary_mode) is not str or boundary_mode not in _BOUNDARY_MODES:
        raise RoomMembershipError("bad_boundary")
    if boundary_mode != "passable" and adjacency_only is True:
        raise RoomMembershipError("not_traversable")
    if boundary_mode == "passable":
        return _quiet({"traversable": True})
    if boundary_mode == "portal":
        if portal_valid is not True:
            raise RoomMembershipError("not_traversable")
        return _quiet({"traversable": True})
    raise RoomMembershipError("not_traversable")
