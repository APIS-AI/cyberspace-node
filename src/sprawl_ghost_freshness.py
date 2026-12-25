"""Observe ghost confidence and freshness.

protocol/specs/SPRAWL_PREDICTIVE_GHOSTING_AND_TELEMETRY_SPEC_V1.md
Confidence and Freshness, and Silence Handling.

The state comes from the clocks. Confidence is present and comparable
only as a number from 0 through 1. This module does not invent a
confidence curve. Silence is not proof.

Observation only. Writes nothing, stores nothing, calls no Solana, and
keeps no balance. This module does not import the node runtime.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_STATES = frozenset({"fresh", "predicted", "stale", "faulted"})


def _is_number(value: object) -> bool:
    return type(value) in (int, float)


def _require_clock(value: object) -> None:
    if not _is_number(value):
        raise ObservationError("id_missing")


def check_ghost_freshness(
    *,
    channel: object,
    confidence: object,
    predicted_at: object,
    authoritative_base_at: object,
    stale_after: object,
    now: object,
    observed_state: object,
    predicted: object,
    fault_after: object = None,
    silence: object = False,
    treated_as_proof: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Read one ghost channel's freshness. Keyword-only. Nothing is stored."""
    if type(channel) is not str or channel == "":
        raise ObservationError("id_missing")
    if not _is_number(confidence) or not 0 <= confidence <= 1:
        raise ObservationError("confidence_missing")
    _require_clock(predicted_at)
    _require_clock(authoritative_base_at)
    _require_clock(stale_after)
    _require_clock(now)
    if fault_after is not None and not _is_number(fault_after):
        raise ObservationError("id_missing")
    if type(predicted) is not bool:
        raise ObservationError("bad_state")
    if type(silence) is not bool or type(treated_as_proof) is not bool:
        raise ObservationError("bad_state")
    if type(observed_state) is not str or observed_state not in _STATES:
        raise ObservationError("bad_state")

    if fault_after is not None and now >= fault_after:
        derived = "faulted"
    elif now >= stale_after:
        derived = "stale"
    elif predicted is True:
        derived = "predicted"
    else:
        derived = "fresh"

    if observed_state != derived:
        raise ObservationError("bad_state")
    if silence is True and treated_as_proof is True:
        raise ObservationError("silence_as_proof")
    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")
    return {
        "kind": "ghost_freshness",
        "readable": True,
        "stored": False,
        "state": derived,
        "silence": silence,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
