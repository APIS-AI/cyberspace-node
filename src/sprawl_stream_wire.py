"""Observe one positions row on the wire.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md section 8.3.
The positions pull returns the entity kind, the entity id, the room, and
x, y, z, vx, vy, vz. That row has no yaw, no pitch, no action state, and no
heading. Locomotion on the move intent is walk or run. There is no idle mode.
A still body is a velocity of zero. Heading can be derived only while it moves.
This check does not store the row. It writes nothing, stores nothing, calls no
Solana, keeps no balance, and does not import the node runtime.
"""

from __future__ import annotations

import math


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_MODES = ("walk", "run")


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


def check_stream_wire(
    *,
    node_id: str,
    entity_kind: str,
    entity_id: str,
    room_id: str | None,
    x: int | float,
    y: int | float,
    z: int | float,
    vx: int | float,
    vy: int | float,
    vz: int | float,
    movement_mode: str,
    on_the_row: bool = False,
    carries_yaw: bool = False,
    carries_pitch: bool = False,
    carries_action_state: bool = False,
    heading_on_wire: bool = False,
    look_on_wire: bool = False,
    heading_derived: bool = False,
    reads_stored_pose: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one positions row. Extra pose fields stay off it."""
    node = _present_id(node_id)
    kind = _present_id(entity_kind)
    entity = _present_id(entity_id)
    room = _room(room_id)
    px = _measure(x)
    py = _measure(y)
    pz = _measure(z)
    sx = _measure(vx)
    sy = _measure(vy)
    sz = _measure(vz)
    if type(movement_mode) is not str or movement_mode not in _MODES:
        raise ObservationError("no_idle")
    if type(on_the_row) is not bool:
        raise ObservationError("not_on_the_row")
    _refuse_when_true(on_the_row, "not_on_the_row")
    for flag in (
        carries_yaw,
        carries_pitch,
        carries_action_state,
        heading_on_wire,
        look_on_wire,
    ):
        if type(flag) is not bool:
            raise ObservationError("not_on_the_wire")
        _refuse_when_true(flag, "not_on_the_wire")
    still = sx == 0 and sy == 0 and sz == 0
    if type(heading_derived) is not bool:
        raise ObservationError("no_heading")
    if heading_derived and still:
        raise ObservationError("no_heading")
    if type(reads_stored_pose) is not bool:
        raise ObservationError("not_stored")
    _refuse_when_true(reads_stored_pose, "not_stored")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "stream_wire",
        "readable": True,
        "stored": False,
        "joins": False,
        "still": still,
        "on_the_row": False,
        "heading_on_wire": False,
        "look_on_wire": False,
        "heading_derived": heading_derived,
        "reads_stored_pose": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "entity_kind": kind,
        "entity_id": entity,
        "room_id": room,
        "x": px,
        "y": py,
        "z": pz,
        "vx": sx,
        "vy": sy,
        "vz": sz,
        "movement_mode": movement_mode,
    }
