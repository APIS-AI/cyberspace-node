"""Observe the room shell on the current room card.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md sections 3.2 and 8.6.
The client may extrude a shell from the bounds that card already carries.
Wall thickness, a mesh, RGB planes, and a frame rate are not on the card.
This check does not extrude. It writes nothing, stores nothing, calls no
Solana, keeps no balance, and does not import the node runtime.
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
        raise ObservationError("bad_bounds")
    return value


def _absent(value: object) -> None:
    if value is not None:
        raise ObservationError("not_on_the_card")


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_scaffold_shell(
    *,
    node_id: str,
    room_id: str,
    min_x: int | float,
    min_y: int | float,
    min_z: int | float,
    max_x: int | float,
    max_y: int | float,
    max_z: int | float,
    thickness: int | float | None = None,
    frame_rate: int | float | None = None,
    mesh: bool = False,
    planes: bool = False,
    extrudes: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one room box. Nothing is extruded."""
    node = _present_id(node_id)
    room = _present_id(room_id)
    low_x = _measure(min_x)
    low_y = _measure(min_y)
    low_z = _measure(min_z)
    high_x = _measure(max_x)
    high_y = _measure(max_y)
    high_z = _measure(max_z)
    if not (low_x < high_x and low_y < high_y and low_z < high_z):
        raise ObservationError("not_a_box")
    _absent(thickness)
    _absent(frame_rate)
    if type(mesh) is not bool:
        raise ObservationError("not_on_the_card")
    _refuse_when_true(mesh, "not_on_the_card")
    if type(planes) is not bool:
        raise ObservationError("not_on_the_card")
    _refuse_when_true(planes, "not_on_the_card")
    if type(extrudes) is not bool:
        raise ObservationError("does_not_extrude")
    _refuse_when_true(extrudes, "does_not_extrude")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "scaffold_shell",
        "readable": True,
        "stored": False,
        "joins": False,
        "extrudes": False,
        "mesh": False,
        "planes": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "room_id": room,
        "min_x": low_x,
        "min_y": low_y,
        "min_z": low_z,
        "max_x": high_x,
        "max_y": high_y,
        "max_z": high_z,
    }
