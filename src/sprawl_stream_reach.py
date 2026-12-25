"""Observe one connection's reach beside one room's physics.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md section 9.
Visual range and hearing are per connection, because they depend on who is
standing where. Physics is once per room, so every connection shares that
result. This check reads the split. It does not apply it. It writes nothing,
stores nothing, calls no Solana, keeps no balance, and does not import the
node runtime.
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


def _measure(value: object) -> int | float:
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ObservationError("id_missing")
    return value


def _span(value: object) -> int | float:
    number = _measure(value)
    if number < 0:
        raise ObservationError("id_missing")
    return number


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_stream_reach(
    *,
    node_id: str,
    connection_id: str,
    room_id: str | None,
    stand_x: int | float,
    stand_y: int | float,
    stand_z: int | float,
    visual_meters: int | float,
    hearing_meters: int | float,
    gravity: int | float,
    speed_meters: int | float,
    per_connection: bool = True,
    physics_shared: bool = True,
    shared_range: bool = False,
    physics_per_connection: bool = False,
    joins: bool = False,
    writes_position: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one person's range and the room's one physics result."""
    node = _present_id(node_id)
    connection = _present_id(connection_id)
    room = _room(room_id)
    x = _measure(stand_x)
    y = _measure(stand_y)
    z = _measure(stand_z)
    visual = _span(visual_meters)
    hearing = _span(hearing_meters)
    pull = _measure(gravity)
    speed = _span(speed_meters)
    if per_connection is not True:
        raise ObservationError("per_connection")
    if type(shared_range) is not bool:
        raise ObservationError("per_connection")
    _refuse_when_true(shared_range, "per_connection")
    if physics_shared is not True:
        raise ObservationError("physics_once")
    if type(physics_per_connection) is not bool:
        raise ObservationError("physics_once")
    _refuse_when_true(physics_per_connection, "physics_once")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(writes_position, "does_not_write")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "stream_reach",
        "readable": True,
        "stored": False,
        "joins": False,
        "writes_position": False,
        "per_connection": True,
        "physics_shared": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "connection_id": connection,
        "room_id": room,
        "stand_x": x,
        "stand_y": y,
        "stand_z": z,
        "visual_meters": visual,
        "hearing_meters": hearing,
        "gravity": pull,
        "speed_meters": speed,
    }
