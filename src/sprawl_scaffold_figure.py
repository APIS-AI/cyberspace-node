"""Observe one participant on the scene card.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md sections 3.2 and 8.6.
The card carries the participant and a position. A status may sit beside that.
A joint list, a movement mode, a yaw, a pitch, and a look target are not on
the card. A 15-joint skeleton is not stored. This check does not articulate.
It writes nothing, stores nothing, calls no Solana, keeps no balance, and
does not import the node runtime.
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
        raise ObservationError("bad_position")
    return value


def _status(value: object) -> str | None:
    if value is None:
        return None
    if type(value) is str and value != "" and len(value) <= 32:
        return value
    raise ObservationError("bad_status")


def _absent(value: object) -> None:
    if value is not None:
        raise ObservationError("not_on_the_card")


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_scaffold_figure(
    *,
    node_id: str,
    participant_id: str,
    x: int | float,
    y: int | float,
    z: int | float,
    status: str | None = None,
    joints: int | None = None,
    movement_mode: str | None = None,
    yaw: int | float | None = None,
    pitch: int | float | None = None,
    look_target: str | None = None,
    articulates: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one figure. The skeleton stays off the card."""
    node = _present_id(node_id)
    participant = _present_id(participant_id)
    px = _measure(x)
    py = _measure(y)
    pz = _measure(z)
    label = _status(status)
    _absent(joints)
    _absent(movement_mode)
    _absent(yaw)
    _absent(pitch)
    _absent(look_target)
    if type(articulates) is not bool:
        raise ObservationError("does_not_articulate")
    _refuse_when_true(articulates, "does_not_articulate")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "scaffold_figure",
        "readable": True,
        "stored": False,
        "joins": False,
        "articulates": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "participant_id": participant,
        "x": px,
        "y": py,
        "z": pz,
        "status": label,
    }
