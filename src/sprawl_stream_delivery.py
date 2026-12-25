"""Observe one connection's copy of the object stream.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md section 9.
The delivery hook runs after the tick, on the copy for one connection. A
granted plugin can drop a body past visual range, drop speech past hearing,
hide an object, or attach a hint a renderer can draw. The stored position
stays the one the tick wrote. This module writes nothing, stores nothing,
calls no Solana, keeps no balance, and does not import the node runtime.
"""

from __future__ import annotations

import math


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_ACTIONS = ("carry", "drop_body", "drop_speech", "hide", "hint")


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


def check_stream_delivery(
    *,
    node_id: str,
    connection_id: str,
    body_id: str,
    room_id: str | None,
    position_x: int | float,
    position_y: int | float,
    position_z: int | float,
    action: str,
    granted: bool,
    after_tick: bool,
    hint: str | None = None,
    shared: bool = False,
    rewrites_position: bool = False,
    joins: bool = False,
    pixels: bool = False,
    skeleton: bool = False,
    camera: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one connection's copy. The stored position is not rewritten."""
    node = _present_id(node_id)
    connection = _present_id(connection_id)
    body = _present_id(body_id)
    room = _room(room_id)
    x = _measure(position_x)
    y = _measure(position_y)
    z = _measure(position_z)
    if type(action) is not str or action not in _ACTIONS:
        raise ObservationError("bad_action")
    if granted is not True:
        raise ObservationError("grant_required")
    if after_tick is not True:
        raise ObservationError("after_the_tick")
    if type(shared) is not bool or shared is True:
        raise ObservationError("one_connection")
    if type(rewrites_position) is not bool:
        raise ObservationError("position_stays")
    _refuse_when_true(rewrites_position, "position_stays")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(pixels, "not_on_the_node")
    _refuse_when_true(skeleton, "not_on_the_node")
    _refuse_when_true(camera, "not_on_the_node")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    label: str | None = None
    if action == "hint":
        if type(hint) is not str or hint == "" or len(hint) > 240:
            raise ObservationError("bad_hint")
        label = hint
    elif hint is not None:
        raise ObservationError("bad_hint")
    shown = action in ("carry", "drop_speech", "hint")
    speech = action in ("carry", "hint")
    return {
        "kind": "stream_delivery",
        "readable": True,
        "stored": False,
        "joins": False,
        "shared": False,
        "position_stays": True,
        "shown": shown,
        "speech": speech,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "connection_id": connection,
        "body_id": body,
        "room_id": room,
        "position_x": x,
        "position_y": y,
        "position_z": z,
        "action": action,
        "hint": label,
    }
