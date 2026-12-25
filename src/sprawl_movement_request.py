"""Observe one movement request a player makes to the node.

protocol/specs/SPRAWL_PLUGIN_BOUNDARY_AND_PACKAGING_RULES_V1.md section 21.
The node controls movement. A player makes a request to
the node. A player does not dictate their movement. The numbers are the ask.
They are not the stored position. Accepting the request stays in
sprawl_move_intent. A granted write stays in sprawl_stream_write. A
draw-ahead stays in sprawl_stream_guess. This check does not accept, does
not commit, and does not draw. It writes nothing, stores nothing, calls no
Solana, and keeps no balance.
"""

from __future__ import annotations

import math


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_FORMS = frozenset({"delta", "absolute"})


def _present_id(value: object, code: str) -> str:
    if type(value) is not str or value == "":
        raise ObservationError(code)
    return value


def _measure(value: object) -> int | float:
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ObservationError("ask_missing")
    return value


def _bool(value: object, code: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(code)
    return value


def _refuse(value: object, field: str, code: str) -> None:
    if _bool(value, field) is True:
        raise ObservationError(code)


def _ask(
    form: object,
    dx: object,
    dy: object,
    dz: object,
    target_x: object,
    target_y: object,
    target_z: object,
) -> tuple[str, int | float | None, int | float | None, int | float | None, int | float | None, int | float | None, int | float | None]:
    if type(form) is not str or form not in _FORMS:
        raise ObservationError("bad_form")
    if form == "delta":
        if target_x is not None or target_y is not None or target_z is not None:
            raise ObservationError("one_form")
        if dx is None or dy is None or dz is None:
            raise ObservationError("ask_missing")
        return form, _measure(dx), _measure(dy), _measure(dz), None, None, None
    if dx is not None or dy is not None or dz is not None:
        raise ObservationError("one_form")
    if target_x is None or target_y is None or target_z is None:
        raise ObservationError("ask_missing")
    return (
        form,
        None,
        None,
        None,
        _measure(target_x),
        _measure(target_y),
        _measure(target_z),
    )


def check_movement_request(
    *,
    node_id: str,
    user_id: str,
    form: str,
    controlled_by: str,
    dx: int | float | None = None,
    dy: int | float | None = None,
    dz: int | float | None = None,
    target_x: int | float | None = None,
    target_y: int | float | None = None,
    target_z: int | float | None = None,
    dictates: bool = False,
    writes_position: bool = False,
    accepts: bool = False,
    commits: bool = False,
    guess: bool = False,
    granted_write: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one ask. The node would decide. Nothing is moved."""
    node = _present_id(node_id, "node_id_missing")
    user = _present_id(user_id, "user_id_missing")
    kind, ask_dx, ask_dy, ask_dz, ask_x, ask_y, ask_z = _ask(
        form, dx, dy, dz, target_x, target_y, target_z
    )
    if type(controlled_by) is not str or controlled_by != "node":
        raise ObservationError("not_node")
    _refuse(dictates, "dictates", "does_not_dictate")
    _refuse(writes_position, "writes_position", "request_is_not_position")
    _refuse(accepts, "accepts", "does_not_accept")
    _refuse(commits, "commits", "does_not_commit")
    _refuse(guess, "guess", "not_a_guess")
    _refuse(granted_write, "granted_write", "not_a_write")
    _refuse(joins, "joins", "does_not_join")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "movement_request",
        "readable": True,
        "stored": False,
        "joins": False,
        "accepts": False,
        "commits": False,
        "dictates": False,
        "writes_position": False,
        "guess": False,
        "granted_write": False,
        "controlled_by": "node",
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "user_id": user,
        "form": kind,
        "dx": ask_dx,
        "dy": ask_dy,
        "dz": ask_dz,
        "target_x": ask_x,
        "target_y": ask_y,
        "target_z": ask_z,
    }
