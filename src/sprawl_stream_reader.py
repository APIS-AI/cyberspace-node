"""Observe one reader of the object stream.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md section 9.
The same stream serves an agent and a human. An agent reads the positions,
the rooms, and the movement rule as facts. A human view plugin reads that
same stream and draws it. The desk keeps reading the room you stand in. The
live object stream is the wider read. This check does not act and it does
not draw. It writes nothing, stores nothing, calls no Solana, keeps no
balance, and does not import the node runtime.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_READERS = ("agent", "human")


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


def check_stream_reader(
    *,
    node_id: str,
    reader_id: str,
    stream_id: str,
    reader: str,
    stood_room_id: str | None,
    desk_room_id: str | None,
    reads_position: bool,
    reads_room: bool,
    reads_rule: bool,
    draws: bool,
    wider: bool,
    joins: bool = False,
    acts: bool = False,
    pixels_on_node: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read who is looking at one stream. Nothing is drawn or acted."""
    node = _present_id(node_id)
    who = _present_id(reader_id)
    stream = _present_id(stream_id)
    if type(reader) is not str or reader not in _READERS:
        raise ObservationError("bad_reader")
    stood = _room(stood_room_id)
    desk = _room(desk_room_id)
    if desk != stood:
        raise ObservationError("where_you_stand")
    if reads_position is not True or reads_room is not True or reads_rule is not True:
        raise ObservationError("facts_missing")
    if type(draws) is not bool:
        raise ObservationError("bad_reader")
    if reader == "agent" and draws is True:
        raise ObservationError("not_a_view")
    if reader == "human" and draws is not True:
        raise ObservationError("view_draws")
    if wider is not True:
        raise ObservationError("wider_read")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(acts, "does_not_act")
    _refuse_when_true(pixels_on_node, "not_on_the_node")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "stream_reader",
        "readable": True,
        "stored": False,
        "joins": False,
        "acts": False,
        "draws": reader == "human",
        "wider": True,
        "pixels_on_node": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "reader_id": who,
        "stream_id": stream,
        "reader": reader,
        "stood_room_id": stood,
        "desk_room_id": desk,
    }
