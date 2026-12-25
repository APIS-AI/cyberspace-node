"""Observe one granted write on the object stream.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md section 9.
A plugin that needs to move something does it as a granted write. The node
commits that position, and the following stream carries it. This check reads
that record. It does not commit the position. It writes nothing, stores
nothing, calls no Solana, keeps no balance, and does not import the node
runtime.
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


def check_stream_write(
    *,
    node_id: str,
    plugin_id: str,
    body_id: str,
    room_id: str | None,
    position_x: int | float,
    position_y: int | float,
    position_z: int | float,
    carried_x: int | float,
    carried_y: int | float,
    carried_z: int | float,
    granted: bool,
    carried: bool,
    committed_by: str = "node",
    commits: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one granted write the node would commit. Nothing is committed."""
    node = _present_id(node_id)
    plugin = _present_id(plugin_id)
    body = _present_id(body_id)
    room = _room(room_id)
    x = _measure(position_x)
    y = _measure(position_y)
    z = _measure(position_z)
    sx = _measure(carried_x)
    sy = _measure(carried_y)
    sz = _measure(carried_z)
    if granted is not True:
        raise ObservationError("grant_required")
    if committed_by != "node":
        raise ObservationError("not_node")
    if type(carried) is not bool:
        raise ObservationError("not_carried")
    if carried is not True:
        raise ObservationError("not_carried")
    if sx != x or sy != y or sz != z:
        raise ObservationError("stream_mismatch")
    if type(commits) is not bool:
        raise ObservationError("does_not_commit")
    _refuse_when_true(commits, "does_not_commit")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "stream_write",
        "readable": True,
        "stored": False,
        "joins": False,
        "commits": False,
        "carried": True,
        "committed_by": "node",
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "plugin_id": plugin,
        "body_id": body,
        "room_id": room,
        "position_x": x,
        "position_y": y,
        "position_z": z,
    }
