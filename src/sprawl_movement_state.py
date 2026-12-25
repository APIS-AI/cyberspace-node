"""Observe participant movement state.

protocol/specs/SPRAWL_WORLD_SKELETON_SUBSTRATE_SPEC_V1.md section 7.1.
current_room_id comes from geometry, not a UI cache. A null room is open
node space. This module writes nothing, stores nothing, calls no Solana,
keeps no balance, and does not import the node runtime.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _present_id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("id_missing")
    return value


def _position(value: object) -> int | float:
    if type(value) not in (int, float):
        raise ObservationError("id_missing")
    return value


def _moment(value: object) -> str | int | float:
    if type(value) is str and value != "":
        return value
    if type(value) in (int, float):
        return value
    raise ObservationError("id_missing")


def _room(value: object) -> str | None:
    if value is None:
        return None
    if type(value) is str:
        return value
    raise ObservationError("id_missing")


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_movement_state(
    *,
    node_id: str,
    position_x: int | float,
    position_y: int | float,
    position_z: int | float,
    current_room_id: str | None,
    last_movement_at: str | int | float,
    derived_from_geometry: bool,
    ui_cached: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one participant's movement state. Nothing is stored."""
    node = _present_id(node_id)
    x = _position(position_x)
    y = _position(position_y)
    z = _position(position_z)
    moved_at = _moment(last_movement_at)
    _refuse_when_true(ui_cached, "ui_cache")
    if derived_from_geometry is not True:
        raise ObservationError("not_authoritative")
    room = _room(current_room_id)
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "movement_state",
        "readable": True,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "position_x": x,
        "position_y": y,
        "position_z": z,
        "current_room_id": room,
        "last_movement_at": moved_at,
    }
