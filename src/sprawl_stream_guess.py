"""Observe a client draw-ahead between packets.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md section 9.
A client may draw ahead between packets. That guess is not the stored
position. The next packet is the position the node resolved, and it replaces
the guess. This check does not draw. It writes nothing, stores nothing, calls
no Solana, keeps no balance, and does not import the node runtime.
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


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_stream_guess(
    *,
    node_id: str,
    body_id: str,
    guess_x: int | float,
    guess_y: int | float,
    guess_z: int | float,
    packet_x: int | float,
    packet_y: int | float,
    packet_z: int | float,
    between_packets: bool,
    replaced: bool,
    resolved: bool,
    stored: bool = False,
    draws: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one guess the next packet replaces. Nothing is drawn."""
    node = _present_id(node_id)
    body = _present_id(body_id)
    gx = _measure(guess_x)
    gy = _measure(guess_y)
    gz = _measure(guess_z)
    px = _measure(packet_x)
    py = _measure(packet_y)
    pz = _measure(packet_z)
    if between_packets is not True:
        raise ObservationError("between_packets")
    if replaced is not True:
        raise ObservationError("next_packet")
    if resolved is not True:
        raise ObservationError("not_resolved")
    if type(stored) is not bool:
        raise ObservationError("not_stored")
    _refuse_when_true(stored, "not_stored")
    if type(draws) is not bool:
        raise ObservationError("does_not_draw")
    _refuse_when_true(draws, "does_not_draw")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "stream_guess",
        "readable": True,
        "stored": False,
        "joins": False,
        "replaced": True,
        "resolved": True,
        "draws": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "body_id": body,
        "guess_x": gx,
        "guess_y": gy,
        "guess_z": gz,
        "position_x": px,
        "position_y": py,
        "position_z": pz,
    }
