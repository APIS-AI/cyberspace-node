"""Observe ordered state delta fields on a participant envelope.

protocol/specs/SPRAWL_PROTOCOL_ENVELOPE_SPEC_V1.md section 10.

These fields may ride on a participant envelope. This check does not
apply a delta, does not store one, calls no Solana, and keeps no
balance. It does not import the node runtime or any other sprawl module.
The fields do not name a renderer, a simulation engine, or a media format.
"""

from __future__ import annotations


class ObservationError(Exception):
    """Refusal from check_envelope_delta_fields. code is the refusal id."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _nonempty_str(value: object) -> bool:
    return type(value) is str and value != ""


def _plain_int(value: object) -> bool:
    return type(value) is int


def _plain_number(value: object) -> bool:
    return type(value) in (int, float)


def _optional_sequence(value: object) -> None:
    if value is None:
        return
    if _nonempty_str(value) or _plain_int(value):
        return
    raise ObservationError("bad_field")


def _optional_ref(value: object) -> None:
    if value is None:
        return
    if _nonempty_str(value):
        return
    raise ObservationError("bad_field")


def _optional_bool(value: object) -> None:
    if value is None:
        return
    if type(value) is not bool:
        raise ObservationError("bad_field")


def _optional_confidence(value: object) -> None:
    if value is None:
        return
    if not _plain_number(value):
        raise ObservationError("bad_field")
    if not 0 <= value <= 1:
        raise ObservationError("bad_confidence")


def _optional_deadline(value: object) -> None:
    if value is None:
        return
    if _nonempty_str(value) or _plain_number(value):
        return
    raise ObservationError("bad_field")


def _flag(value: object) -> bool:
    if type(value) is not bool:
        raise ObservationError("bad_field")
    return value


def check_envelope_delta_fields(
    *,
    sequence_id: object = None,
    prior_sequence_id: object = None,
    base_state_ref: object = None,
    authoritative: object = None,
    confidence: object = None,
    stale_after: object = None,
    fault_after: object = None,
    ghost: object = False,
    out_of_order: object = False,
    applied_blind: object = False,
    names_renderer: object = False,
    names_media: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Read delta fields on one envelope. Keyword-only. Nothing is applied."""
    _optional_sequence(sequence_id)
    _optional_sequence(prior_sequence_id)
    _optional_ref(base_state_ref)
    _optional_bool(authoritative)
    _optional_confidence(confidence)
    _optional_deadline(stale_after)
    _optional_deadline(fault_after)

    ghost_flag = _flag(ghost)
    out_of_order_flag = _flag(out_of_order)
    applied_blind_flag = _flag(applied_blind)
    names_renderer_flag = _flag(names_renderer)
    names_media_flag = _flag(names_media)
    holds = _flag(holds_sol)
    writes = _flag(writes_balance)
    routes = _flag(routes_sol)

    if authoritative is True and ghost_flag is True:
        raise ObservationError("ghost_as_truth")
    if out_of_order_flag is True and applied_blind_flag is True:
        raise ObservationError("blind_order")
    if names_renderer_flag is True:
        raise ObservationError("renderer")
    if names_media_flag is True:
        raise ObservationError("raw_media")
    if holds is True:
        raise ObservationError("holds_sol")
    if writes is True:
        raise ObservationError("writes_balance")
    if routes is True:
        raise ObservationError("routes_sol")

    result: dict[str, object] = {
        "kind": "envelope_delta_fields",
        "readable": True,
        "stored": False,
        "applied": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    if authoritative is not None:
        result["authoritative"] = authoritative
    if out_of_order_flag is True:
        result["ordered"] = False
    return result
