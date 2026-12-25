"""Observe one authoritative state fact.

protocol/specs/SPRAWL_PREDICTIVE_GHOSTING_AND_TELEMETRY_SPEC_V1.md
section 1, Authoritative State.
Hard facts are readable here. This check writes nothing, stores nothing,
calls no Solana, keeps no balance, and does not import the node runtime.
A balance in the spec list is not a server balance that stands in for SOL.
Authoritative money is a Solana transaction elsewhere.
"""

from __future__ import annotations

_ACCEPTED_KINDS = frozenset(
    {
        "ownership",
        "object_lock",
        "machine_telemetry",
        "committed_position",
        "device_sensor",
    }
)


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_authoritative_state(
    *,
    fact_kind: object,
    subject_id: object = None,
    committed: object = None,
    integrity_protected: object = None,
    replay_safe: object = None,
    delayed: object = False,
    ghost: object = False,
    rewrites_hard: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Read one authoritative fact. Nothing is stored."""
    if fact_kind == "balance":
        raise ObservationError("server_balance")
    if type(fact_kind) is not str or fact_kind not in _ACCEPTED_KINDS:
        raise ObservationError("bad_kind")
    if type(subject_id) is not str or subject_id == "":
        raise ObservationError("id_missing")
    if committed is not True:
        raise ObservationError("not_committed")
    if integrity_protected is not True:
        raise ObservationError("integrity_missing")
    if replay_safe is not True:
        raise ObservationError("replay_unsafe")
    _refuse_when_true(ghost, "ghost_as_truth")
    _refuse_when_true(rewrites_hard, "hard_rewrite")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "authoritative_state",
        "readable": True,
        "stored": False,
        "authoritative": True,
        "ghost": False,
        "delayed": delayed,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "fact_kind": fact_kind,
        "subject_id": subject_id,
    }
