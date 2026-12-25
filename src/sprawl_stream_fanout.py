"""Observe the shared copy of one resolved body.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md section 9.
The node simulates once. Every connection that can see a body gets that
position, that room, and that movement rule. A connection that cannot see
is not on the copy. This check does not send. It writes nothing, stores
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


def _copies(
    value: object,
    position: tuple[int | float, int | float, int | float],
    room: str | None,
    rule: str,
) -> tuple[str, ...]:
    if type(value) is not list and type(value) is not tuple:
        raise ObservationError("bad_copy")
    seen: set[str] = set()
    rows: list[str] = []
    for item in value:
        if (type(item) is not list and type(item) is not tuple) or len(item) != 6:
            raise ObservationError("bad_copy")
        connection = _present_id(item[0])
        x = _measure(item[1])
        y = _measure(item[2])
        z = _measure(item[3])
        copy_room = _room(item[4])
        copy_rule = _present_id(item[5])
        if connection in seen:
            raise ObservationError("duplicate_connection")
        seen.add(connection)
        if (x, y, z) != position or copy_room != room or copy_rule != rule:
            raise ObservationError("shared_copy")
        rows.append(connection)
    return tuple(rows)


def _blind(value: object, seen: set[str]) -> tuple[str, ...]:
    if type(value) is not list and type(value) is not tuple:
        raise ObservationError("bad_copy")
    rows: list[str] = []
    named: set[str] = set()
    for item in value:
        connection = _present_id(item)
        if connection in named:
            raise ObservationError("duplicate_connection")
        named.add(connection)
        if connection in seen:
            raise ObservationError("not_seen")
        rows.append(connection)
    return tuple(rows)


def check_stream_fanout(
    *,
    node_id: str,
    body_id: str,
    room_id: str | None,
    movement_rule: str,
    position_x: int | float,
    position_y: int | float,
    position_z: int | float,
    copies: list | tuple = (),
    blind: list | tuple = (),
    once: bool = True,
    sends: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one resolved body as every seeing connection would. Nothing is sent."""
    node = _present_id(node_id)
    body = _present_id(body_id)
    room = _room(room_id)
    rule = _present_id(movement_rule)
    x = _measure(position_x)
    y = _measure(position_y)
    z = _measure(position_z)
    if once is not True:
        raise ObservationError("once_per_room")
    if type(sends) is not bool:
        raise ObservationError("does_not_send")
    _refuse_when_true(sends, "does_not_send")
    seen = _copies(copies, (x, y, z), room, rule)
    hidden = _blind(blind, set(seen))
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "stream_fanout",
        "readable": True,
        "stored": False,
        "joins": False,
        "once": True,
        "sends": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "body_id": body,
        "room_id": room,
        "movement_rule": rule,
        "position_x": x,
        "position_y": y,
        "position_z": z,
        "connection_ids": seen,
        "blind": hidden,
    }
