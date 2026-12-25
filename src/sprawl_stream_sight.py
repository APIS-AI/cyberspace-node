"""Observe whether one body is inside one viewer's sight.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md section 9.
Sight can cross an open room line. A body in the next room is in the stream
when it falls inside the sight volume. The record keeps that body's room.
Looking does not join, and it does not grant that room. A blocking wall cuts
the view. This module writes nothing, stores nothing, calls no Solana, keeps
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


def check_stream_sight(
    *,
    node_id: str,
    viewer_id: str,
    body_id: str,
    viewer_room_id: str | None,
    body_room_id: str | None,
    viewer_x: int | float,
    viewer_y: int | float,
    viewer_z: int | float,
    body_x: int | float,
    body_y: int | float,
    body_z: int | float,
    sight_meters: int | float,
    line_open: bool,
    blocking: bool,
    joins: bool = False,
    grants_room: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one sight decision. The body's room stays. Nothing is stored."""
    node = _present_id(node_id)
    viewer = _present_id(viewer_id)
    body = _present_id(body_id)
    viewer_room = _room(viewer_room_id)
    body_room = _room(body_room_id)
    ax = _measure(viewer_x)
    ay = _measure(viewer_y)
    az = _measure(viewer_z)
    bx = _measure(body_x)
    by = _measure(body_y)
    bz = _measure(body_z)
    span = _span(sight_meters)
    if type(line_open) is not bool:
        raise ObservationError("bad_line")
    if type(blocking) is not bool:
        raise ObservationError("bad_blocking")
    if type(grants_room) is not bool:
        raise ObservationError("does_not_grant")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(grants_room, "does_not_grant")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    crossed = viewer_room != body_room
    reached = math.dist((ax, ay, az), (bx, by, bz)) <= span
    in_stream = (not crossed or line_open) and reached and not blocking
    return {
        "kind": "stream_sight",
        "readable": True,
        "stored": False,
        "joins": False,
        "grants_room": False,
        "in_stream": in_stream,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "viewer_id": viewer,
        "body_id": body,
        "viewer_room_id": viewer_room,
        "body_room_id": body_room,
        "sight_meters": span,
        "blocking": blocking,
    }
