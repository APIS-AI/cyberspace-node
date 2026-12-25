"""Observe a delta envelope without storing it or applying it to a world.

A delta carries changed values, not a full snapshot. sequence_id exists so an
out-of-order envelope is buffered, rebased, or faulted instead of applied.
"""

from __future__ import annotations

EVENT_KINDS = frozenset(
    {
        "state_delta",
        "threshold_crossed",
        "alarm",
        "telemetry_sample",
        "prediction",
        "reconciliation",
        "fault",
    }
)

_OUT_OF_ORDER_DISPOSITIONS = frozenset({"buffer", "rebase", "fault"})


class ObservationError(Exception):
    """Refusal from a local observation check. Reason is ``code``."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _non_empty_str(value: object) -> bool:
    return isinstance(value, str) and value != ""


def _plain_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _plain_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def check_delta_envelope(
    *,
    object_id: object = None,
    artifact_id: object = None,
    channel: object,
    event_kind: object,
    sequence_id: object,
    prior_sequence_id: object = None,
    changed: object,
    full_snapshot: object = False,
    issued_at: object,
    authoritative: object,
    confidence: object = None,
    out_of_order: object = False,
    disposition: object = None,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict:
    """Read one candidate delta envelope. Keyword-only. Nothing is stored."""
    object_ok = _non_empty_str(object_id)
    artifact_ok = _non_empty_str(artifact_id)
    if (object_id is not None and not object_ok) or (
        artifact_id is not None and not artifact_ok
    ):
        raise ObservationError("id_missing")
    if not object_ok and not artifact_ok:
        raise ObservationError("id_missing")

    if not _non_empty_str(channel):
        raise ObservationError("id_missing")

    if event_kind not in EVENT_KINDS:
        raise ObservationError("bad_kind")

    if not _plain_int(sequence_id) or sequence_id < 0:
        raise ObservationError("bad_sequence")
    if prior_sequence_id is not None and (
        not _plain_int(prior_sequence_id) or prior_sequence_id < 0
    ):
        raise ObservationError("bad_sequence")

    if not isinstance(changed, dict):
        raise ObservationError("bad_changed")

    if full_snapshot is True:
        raise ObservationError("raw_dump")

    if not (_non_empty_str(issued_at) or _plain_number(issued_at)):
        raise ObservationError("id_missing")

    if not isinstance(authoritative, bool):
        raise ObservationError("bad_kind")

    if authoritative is False:
        if (
            isinstance(confidence, bool)
            or not isinstance(confidence, (int, float))
            or not 0 <= confidence <= 1
        ):
            raise ObservationError("confidence_missing")

    if out_of_order is True:
        if disposition not in _OUT_OF_ORDER_DISPOSITIONS:
            raise ObservationError("blind_apply")
    elif disposition is not None:
        raise ObservationError("blind_apply")

    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")

    return {
        "kind": "delta_envelope",
        "readable": True,
        "stored": False,
        "applied": False,
        "authoritative": authoritative,
        "event_kind": event_kind,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
