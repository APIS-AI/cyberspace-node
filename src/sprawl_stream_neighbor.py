"""Observe two rooms that share a line and keep their own physics.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md section 9.
A spaceport next to a zero-gravity room is that kind of rule. The next step
uses the room the body is in. Looking across the line does not join the other
room and does not grant it. This check does not simulate. It writes nothing,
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


def _measure(value: object) -> int | float:
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ObservationError("id_missing")
    return value


def _speed(value: object) -> int | float:
    number = _measure(value)
    if number < 0:
        raise ObservationError("id_missing")
    return number


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_stream_neighbor(
    *,
    node_id: str,
    viewer_id: str,
    body_id: str,
    viewer_room_id: str,
    body_room_id: str,
    viewer_gravity: int | float,
    body_gravity: int | float,
    viewer_speed: int | float,
    body_speed: int | float,
    viewer_rule: str,
    body_rule: str,
    next_rule: str,
    line_open: bool,
    shared_gravity: bool = False,
    joins: bool = False,
    grants_room: bool = False,
    simulates: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one body beside another room. The next step stays in its room."""
    node = _present_id(node_id)
    viewer = _present_id(viewer_id)
    body = _present_id(body_id)
    viewer_room = _present_id(viewer_room_id)
    body_room = _present_id(body_room_id)
    if viewer_room == body_room:
        raise ObservationError("same_room")
    pull_here = _measure(viewer_gravity)
    pull_there = _measure(body_gravity)
    speed_here = _speed(viewer_speed)
    speed_there = _speed(body_speed)
    rule_here = _present_id(viewer_rule)
    rule_there = _present_id(body_rule)
    step = _present_id(next_rule)
    if type(line_open) is not bool:
        raise ObservationError("bad_line")
    if line_open is not True:
        raise ObservationError("line_closed")
    if type(shared_gravity) is not bool:
        raise ObservationError("own_physics")
    _refuse_when_true(shared_gravity, "own_physics")
    if step != rule_there:
        raise ObservationError("own_physics")
    if type(simulates) is not bool:
        raise ObservationError("does_not_simulate")
    _refuse_when_true(simulates, "does_not_simulate")
    if type(grants_room) is not bool:
        raise ObservationError("does_not_grant")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(grants_room, "does_not_grant")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "stream_neighbor",
        "readable": True,
        "stored": False,
        "joins": False,
        "grants_room": False,
        "simulates": False,
        "shared_gravity": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "viewer_id": viewer,
        "body_id": body,
        "viewer_room_id": viewer_room,
        "body_room_id": body_room,
        "viewer_gravity": pull_here,
        "body_gravity": pull_there,
        "viewer_speed": speed_here,
        "body_speed": speed_there,
        "viewer_rule": rule_here,
        "body_rule": rule_there,
        "next_rule": step,
    }
