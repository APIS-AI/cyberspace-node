"""Observe telemetry class.

protocol/specs/SPRAWL_PREDICTIVE_GHOSTING_AND_TELEMETRY_SPEC_V1.md
Telemetry Classes. Classification is by semantics, not by transport source.
Hard telemetry is authoritative. Soft telemetry is ghost state.
This module writes nothing, stores nothing, calls no Solana,
keeps no balance, and does not import the node runtime.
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


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def _confidence(value: object) -> int | float:
    if type(value) not in (int, float) or not (0 <= value <= 1):
        raise ObservationError("confidence_missing")
    return value


def _money(holds_sol: object, writes_balance: object, routes_sol: object) -> None:
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")


def check_hard_telemetry(
    *,
    channel: str,
    semantic: str,
    authoritative: bool,
    ghost: bool = False,
    transport_only: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one hard telemetry classification. Nothing is stored."""
    _present_id(channel)
    _present_id(semantic)
    if authoritative is not True:
        raise ObservationError("not_authoritative")
    _refuse_when_true(ghost, "ghost_as_truth")
    _refuse_when_true(transport_only, "classified_by_transport")
    _money(holds_sol, writes_balance, routes_sol)
    return {
        "kind": "hard_telemetry",
        "readable": True,
        "stored": False,
        "authoritative": True,
        "ghost": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def check_soft_telemetry(
    *,
    channel: str,
    semantic: str,
    authoritative: bool,
    ghost: bool,
    confidence: int | float,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one soft telemetry classification. Nothing is stored."""
    _present_id(channel)
    _present_id(semantic)
    if authoritative is not False:
        raise ObservationError("soft_as_hard")
    if ghost is not True:
        raise ObservationError("not_ghost")
    score = _confidence(confidence)
    _money(holds_sol, writes_balance, routes_sol)
    return {
        "kind": "soft_telemetry",
        "authoritative": False,
        "ghost": True,
        "confidence": score,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
