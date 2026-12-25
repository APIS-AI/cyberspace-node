"""Observe one body on the object stream.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md section 9.
The node resolved this body. Position is meters. Facing and velocity ride with
the room and the movement rule that room is applying. A client guess is not
the record. Looking does not join. This module writes nothing, stores nothing,
calls no Solana, keeps no balance, and does not import the node runtime.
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


def _measure(value: object) -> int | float:
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ObservationError("id_missing")
    return value


def _room(value: object) -> str | None:
    if value is None:
        return None
    if type(value) is str and value != "":
        return value
    raise ObservationError("id_missing")


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_object_stream_body(
    *,
    node_id: str,
    body_id: str,
    position_x: int | float,
    position_y: int | float,
    position_z: int | float,
    facing: int | float,
    velocity_x: int | float,
    velocity_y: int | float,
    velocity_z: int | float,
    room_id: str | None,
    movement_rule: str,
    resolved: bool,
    produced_by: str = "node",
    joins: bool = False,
    blocking: bool = False,
    pixels: bool = False,
    skeleton: bool = False,
    camera: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one body the node resolved. Nothing is stored."""
    node = _present_id(node_id)
    body = _present_id(body_id)
    x = _measure(position_x)
    y = _measure(position_y)
    z = _measure(position_z)
    turned = _measure(facing)
    vx = _measure(velocity_x)
    vy = _measure(velocity_y)
    vz = _measure(velocity_z)
    room = _room(room_id)
    rule = _present_id(movement_rule)
    if produced_by != "node":
        raise ObservationError("not_node")
    if resolved is not True:
        raise ObservationError("not_resolved")
    if type(blocking) is not bool:
        raise ObservationError("bad_blocking")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(pixels, "not_on_the_node")
    _refuse_when_true(skeleton, "not_on_the_node")
    _refuse_when_true(camera, "not_on_the_node")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "object_stream_body",
        "readable": True,
        "stored": False,
        "joins": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "produced_by": "node",
        "node_id": node,
        "body_id": body,
        "position_x": x,
        "position_y": y,
        "position_z": z,
        "facing": turned,
        "velocity_x": vx,
        "velocity_y": vy,
        "velocity_z": vz,
        "room_id": room,
        "movement_rule": rule,
        "blocking": blocking,
    }
