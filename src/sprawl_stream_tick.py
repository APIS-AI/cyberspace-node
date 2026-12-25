"""Observe one shared tick of the object stream.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md section 9.
The node simulates once for a room. Every connection that can see a body gets
that resolved position, that room, and that movement rule. A client may draw
ahead between packets. That guess is not the tick. This module does not
simulate, writes nothing, stores nothing, calls no Solana, keeps no balance,
and does not import the node runtime.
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


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_stream_tick(
    *,
    node_id: str,
    room_id: str | None,
    body_id: str,
    movement_rule: str,
    position_x: int | float,
    position_y: int | float,
    position_z: int | float,
    once: bool,
    shared: bool,
    resolved: bool,
    drawn_ahead: bool = False,
    per_connection: bool = False,
    joins: bool = False,
    pixels: bool = False,
    skeleton: bool = False,
    camera: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one step the node already resolved. Nothing is simulated."""
    node = _present_id(node_id)
    room = _room(room_id)
    body = _present_id(body_id)
    rule = _present_id(movement_rule)
    x = _measure(position_x)
    y = _measure(position_y)
    z = _measure(position_z)
    if once is not True:
        raise ObservationError("once_per_room")
    if shared is not True:
        raise ObservationError("shared_tick")
    if resolved is not True:
        raise ObservationError("not_resolved")
    if type(drawn_ahead) is not bool:
        raise ObservationError("next_packet")
    if type(per_connection) is not bool:
        raise ObservationError("once_per_room")
    _refuse_when_true(drawn_ahead, "next_packet")
    _refuse_when_true(per_connection, "once_per_room")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(pixels, "not_on_the_node")
    _refuse_when_true(skeleton, "not_on_the_node")
    _refuse_when_true(camera, "not_on_the_node")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "stream_tick",
        "readable": True,
        "stored": False,
        "joins": False,
        "shared": True,
        "once": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "room_id": room,
        "body_id": body,
        "movement_rule": rule,
        "position_x": x,
        "position_y": y,
        "position_z": z,
    }
