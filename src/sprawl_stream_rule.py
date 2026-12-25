"""Observe the rule hook for one room.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md section 9.
The hook runs before the tick. A granted plugin names how far the room can be
seen, how far speech carries, gravity, speed, and which objects block sight.
Physics is once per room, so every connection shares this rule. Looking does
not join. This module writes nothing, stores nothing, calls no Solana, keeps
no balance, and does not import the node runtime.
"""

from __future__ import annotations

import math


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _present_id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("id_missing")
    return value


def _room(value: object) -> str | None:
    if value is None:
        return None
    if type(value) is str and value != "":
        return value
    raise ObservationError("id_missing")


def _span(value: object) -> int | float:
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ObservationError("id_missing")
    return value


def _gravity(value: object) -> int | float:
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ObservationError("id_missing")
    return value


def _blockers(value: object) -> tuple[str, ...]:
    if type(value) is not list and type(value) is not tuple:
        raise ObservationError("bad_blocking")
    seen: set[str] = set()
    rows: list[str] = []
    for item in value:
        if type(item) is not str or item == "":
            raise ObservationError("id_missing")
        if item in seen:
            raise ObservationError("duplicate_blocker")
        seen.add(item)
        rows.append(item)
    return tuple(rows)


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_stream_rule(
    *,
    node_id: str,
    room_id: str | None,
    sight_meters: int | float,
    hearing_meters: int | float,
    gravity: int | float,
    speed_meters: int | float,
    granted: bool,
    before_tick: bool,
    blocking: list | tuple = (),
    shared: bool = True,
    per_connection: bool = False,
    joins: bool = False,
    writes_position: bool = False,
    pixels: bool = False,
    skeleton: bool = False,
    camera: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one room's shared rule for the pass. Nothing is stored."""
    node = _present_id(node_id)
    room = _room(room_id)
    sight = _span(sight_meters)
    hearing = _span(hearing_meters)
    pull = _gravity(gravity)
    speed = _span(speed_meters)
    walls = _blockers(blocking)
    if granted is not True:
        raise ObservationError("grant_required")
    if before_tick is not True:
        raise ObservationError("before_the_tick")
    if shared is not True:
        raise ObservationError("once_per_room")
    if type(per_connection) is not bool:
        raise ObservationError("once_per_room")
    _refuse_when_true(per_connection, "once_per_room")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(writes_position, "does_not_write")
    _refuse_when_true(pixels, "not_on_the_node")
    _refuse_when_true(skeleton, "not_on_the_node")
    _refuse_when_true(camera, "not_on_the_node")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "stream_rule",
        "readable": True,
        "stored": False,
        "joins": False,
        "shared": True,
        "writes_position": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "room_id": room,
        "sight_meters": sight,
        "hearing_meters": hearing,
        "gravity": pull,
        "speed_meters": speed,
        "blocking": walls,
    }
