"""Observe one agent action read from the object stream.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md section 9.
An agent reads the position, the room, and the movement rule as facts and
acts on those. The action names the room on the record. It does not draw,
it does not change the room the agent stands in, and it does not join. This
check does not perform the action. It writes nothing, stores nothing, calls
no Solana, keeps no balance, and does not import the node runtime.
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


def check_stream_act(
    *,
    node_id: str,
    reader_id: str,
    body_id: str,
    room_id: str | None,
    action_room_id: str | None,
    stood_room_id: str | None,
    movement_rule: str,
    reads_position: bool,
    reads_room: bool,
    reads_rule: bool,
    acts: bool,
    performs: bool = False,
    moves_stand: bool = False,
    draws: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one action named from the facts. Nothing is performed."""
    node = _present_id(node_id)
    reader = _present_id(reader_id)
    body = _present_id(body_id)
    room = _room(room_id)
    action_room = _room(action_room_id)
    stood = _room(stood_room_id)
    rule = _present_id(movement_rule)
    if acts is not True:
        raise ObservationError("not_an_act")
    if reads_position is not True or reads_room is not True or reads_rule is not True:
        raise ObservationError("facts_missing")
    if action_room != room:
        raise ObservationError("fact_mismatch")
    if type(performs) is not bool:
        raise ObservationError("does_not_perform")
    _refuse_when_true(performs, "does_not_perform")
    if type(moves_stand) is not bool:
        raise ObservationError("does_not_join")
    _refuse_when_true(moves_stand, "does_not_join")
    if type(draws) is not bool:
        raise ObservationError("not_a_view")
    _refuse_when_true(draws, "not_a_view")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "stream_act",
        "readable": True,
        "stored": False,
        "joins": False,
        "acts": True,
        "performs": False,
        "draws": False,
        "moves_stand": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "reader_id": reader,
        "body_id": body,
        "room_id": room,
        "action_room_id": action_room,
        "stood_room_id": stood,
        "movement_rule": rule,
    }
