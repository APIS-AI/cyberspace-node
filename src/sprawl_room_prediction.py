"""Observe how a client enters a room it has not fully measured.

protocol/specs/SPRAWL_SHARD_COST_POLICY_V0.md section 7, Aggregate Room
Prediction. Entering a room runs static inspection first. It does not
benchmark every unseen shard before entry. Anything not yet measured
stays on the ghost scaffold.

Observation only. This module does not enter a room, does not store a
prediction, does not call Solana, and does not return a balance.
"""


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _require_bool(value):
    if type(value) is not bool:
        raise ObservationError("dishonest_claim")


def check_room_prediction(
    *,
    room_id,
    unseen_count,
    static_first=True,
    benchmark_all_first=False,
    ghost_until_measured=True,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    """Read the room-entry prediction rule. Nothing is stored."""
    if type(room_id) is not str or room_id == "":
        raise ObservationError("bad_room")
    if type(unseen_count) is not int or unseen_count < 0:
        raise ObservationError("bad_count")
    _require_bool(static_first)
    _require_bool(benchmark_all_first)
    _require_bool(ghost_until_measured)
    _require_bool(holds_sol)
    _require_bool(writes_balance)
    _require_bool(routes_sol)
    if static_first is not True:
        raise ObservationError("benchmark_first")
    if benchmark_all_first is not False or ghost_until_measured is not True:
        raise ObservationError("stall_entry")
    if holds_sol is not False:
        raise ObservationError("holds_sol")
    if writes_balance is not False:
        raise ObservationError("writes_balance")
    if routes_sol is not False:
        raise ObservationError("routes_sol")
    return {
        "kind": "room_prediction",
        "readable": True,
        "stored": False,
        "ghost_until_measured": True,
        "room_id": room_id,
    }
