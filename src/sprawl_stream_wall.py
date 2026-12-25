"""Observe one wall on the object stream.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md section 9.
A wall is an object in the stream. The node marks it as blocking, and that
mark is what cuts the view. A wall that is not in the stream does not cut.
This check does not hide a body. It writes nothing, stores nothing, calls no
Solana, keeps no balance, and does not import the node runtime.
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


def check_stream_wall(
    *,
    node_id: str,
    wall_id: str,
    room_id: str | None,
    in_stream: bool,
    blocking: bool,
    cuts_view: bool,
    marked_by: str = "node",
    joins: bool = False,
    hides: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one wall the node marked. The mark is what cuts the view."""
    node = _present_id(node_id)
    wall = _present_id(wall_id)
    room = _room(room_id)
    if in_stream is not True:
        raise ObservationError("not_in_stream")
    if marked_by != "node":
        raise ObservationError("not_node")
    if type(blocking) is not bool or type(cuts_view) is not bool:
        raise ObservationError("bad_blocking")
    if cuts_view is not blocking:
        raise ObservationError("not_the_mark")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(hides, "does_not_hide")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "stream_wall",
        "readable": True,
        "stored": False,
        "joins": False,
        "hides": False,
        "in_stream": True,
        "cuts_view": blocking,
        "marked_by": "node",
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "wall_id": wall,
        "room_id": room,
        "blocking": blocking,
    }
