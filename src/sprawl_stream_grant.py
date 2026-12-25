"""Observe one grant that covers the object stream.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md section 9.
The node owner orders the plugins. One grant covers the stream. Revoking it
stops the next pass. A plugin may propose a speed only inside that grant.
The identity server, the registry, and KLAW do not issue it. This module
writes nothing, stores nothing, calls no Solana, keeps no balance, and does
not import the node runtime.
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


def _order(value: object) -> int:
    if type(value) is not int or value < 0:
        raise ObservationError("bad_order")
    return value


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_stream_grant(
    *,
    node_id: str,
    owner_id: str,
    plugin_id: str,
    order: int,
    covers_stream: bool,
    live: bool,
    proposes_speed: bool = False,
    inside_grant: bool = True,
    issued_by: str = "node",
    joins: bool = False,
    writes_position: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one plugin's place on the stream. Nothing is stored."""
    node = _present_id(node_id)
    owner = _present_id(owner_id)
    plugin = _present_id(plugin_id)
    place = _order(order)
    if issued_by != "node":
        raise ObservationError("not_node")
    if covers_stream is not True:
        raise ObservationError("one_grant")
    if type(live) is not bool:
        raise ObservationError("bad_grant")
    if type(proposes_speed) is not bool or type(inside_grant) is not bool:
        raise ObservationError("bad_grant")
    if proposes_speed and live is not True:
        raise ObservationError("revoked")
    if proposes_speed and inside_grant is not True:
        raise ObservationError("grant_required")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(writes_position, "does_not_write")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "stream_grant",
        "readable": True,
        "stored": False,
        "joins": False,
        "writes_position": False,
        "covers_stream": True,
        "next_pass": live,
        "proposes_speed": proposes_speed,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "issued_by": "node",
        "node_id": node,
        "owner_id": owner,
        "plugin_id": plugin,
        "order": place,
    }
