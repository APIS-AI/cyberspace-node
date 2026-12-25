"""Observe what one wall stops.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md section 9.
What a wall stops is the node owner's rule. A wall in the stream stops a step
only when that rule says it does. This check is not the view cut, and it does
not move the body. It writes nothing, stores nothing, calls no Solana, keeps
no balance, and does not import the node runtime.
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


def _room(value: object) -> str | None:
    if value is None:
        return None
    if type(value) is str and value != "":
        return value
    raise ObservationError("id_missing")


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_stream_stop(
    *,
    node_id: str,
    wall_id: str,
    owner_id: str,
    room_id: str | None,
    blocking: bool,
    stops: bool,
    in_stream: bool,
    set_by: str = "owner",
    moves: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read whether one wall stops a step. Nothing is moved."""
    node = _present_id(node_id)
    wall = _present_id(wall_id)
    owner = _present_id(owner_id)
    room = _room(room_id)
    if in_stream is not True:
        raise ObservationError("not_in_stream")
    if set_by != "owner":
        raise ObservationError("not_owner")
    if type(blocking) is not bool or type(stops) is not bool:
        raise ObservationError("bad_blocking")
    if stops is not blocking:
        raise ObservationError("not_the_mark")
    if type(moves) is not bool:
        raise ObservationError("does_not_move")
    _refuse_when_true(moves, "does_not_move")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "stream_stop",
        "readable": True,
        "stored": False,
        "joins": False,
        "moves": False,
        "in_stream": True,
        "set_by": "owner",
        "stops": blocking,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "wall_id": wall,
        "owner_id": owner,
        "room_id": room,
        "blocking": blocking,
    }
