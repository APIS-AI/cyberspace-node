"""Observe an agent reading the room without either visual layer.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md section 2.3.
An agent uses the scene card, the room messages, and the positions JSON for
the same room. It does not run the scaffold view or the neural viewport. This
check does not draw. It writes nothing, stores nothing, calls no Solana, keeps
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


def _refuse_flag(value: object, code: str) -> None:
    if type(value) is not bool or value is True:
        raise ObservationError(code)


def check_scaffold_agent(
    *,
    node_id: str,
    reader_id: str,
    room_id: str,
    reads_scene: bool,
    reads_messages: bool,
    reads_positions: bool,
    runs_scaffold: bool = False,
    runs_neural: bool = False,
    draws: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one agent on the JSON. Neither visual layer runs."""
    node = _present_id(node_id)
    reader = _present_id(reader_id)
    room = _present_id(room_id)
    if reads_scene is not True or reads_messages is not True or reads_positions is not True:
        raise ObservationError("json_missing")
    _refuse_flag(runs_scaffold, "no_visual_layer")
    _refuse_flag(runs_neural, "no_visual_layer")
    _refuse_flag(draws, "does_not_draw")
    _refuse_flag(joins, "does_not_join")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "scaffold_agent",
        "readable": True,
        "stored": False,
        "joins": False,
        "reads_scene": True,
        "reads_messages": True,
        "reads_positions": True,
        "runs_scaffold": False,
        "runs_neural": False,
        "draws": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "reader_id": reader,
        "room_id": room,
    }
