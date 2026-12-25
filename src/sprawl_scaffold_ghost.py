"""Observe a ghost that yields when it conflicts with a hard position.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md section 8.1.
Hard facts stay authoritative. When the ghost and the stored position differ,
the presented body is the stored position. The ghost does not overwrite it.
This check does not draw. It writes nothing, stores nothing, calls no Solana,
keeps no balance, and does not import the node runtime.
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


def _refuse_flag(value: object, code: str) -> None:
    if type(value) is not bool or value is True:
        raise ObservationError(code)


def check_scaffold_ghost(
    *,
    node_id: str,
    body_id: str,
    hard_x: int | float,
    hard_y: int | float,
    hard_z: int | float,
    ghost_x: int | float,
    ghost_y: int | float,
    ghost_z: int | float,
    yields: bool,
    presented: str = "hard",
    overwrites: bool = False,
    stores: bool = False,
    draws: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one ghost beside the stored position. The hard fact is presented."""
    node = _present_id(node_id)
    body = _present_id(body_id)
    hx = _measure(hard_x)
    hy = _measure(hard_y)
    hz = _measure(hard_z)
    gx = _measure(ghost_x)
    gy = _measure(ghost_y)
    gz = _measure(ghost_z)
    conflict = hx != gx or hy != gy or hz != gz
    if type(yields) is not bool:
        raise ObservationError("ghost_yields")
    if conflict and yields is not True:
        raise ObservationError("ghost_yields")
    if not conflict and yields is True:
        raise ObservationError("no_conflict")
    if type(presented) is not str or presented != "hard":
        raise ObservationError("ghost_yields")
    _refuse_flag(overwrites, "does_not_overwrite")
    _refuse_flag(stores, "not_stored")
    _refuse_flag(draws, "does_not_draw")
    _refuse_flag(joins, "does_not_join")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "scaffold_ghost",
        "readable": True,
        "stored": False,
        "joins": False,
        "conflict": conflict,
        "yields": conflict,
        "presented": "hard",
        "overwrites": False,
        "draws": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "body_id": body,
        "position_x": hx,
        "position_y": hy,
        "position_z": hz,
        "ghost_x": gx,
        "ghost_y": gy,
        "ghost_z": gz,
    }
