"""Observe a possession change that leaves ownership where it is.

protocol/specs/SPRAWL_OWNERSHIP_AND_CUSTODY_SPEC_V1.md sections 5.2, 7.2, and 10.2.
Possession may change without an ownership change. A move into a container, a
handoff to another participant, a booth, or a vault is possession only.
This module keeps no balance.
"""

from __future__ import annotations


class PossessionError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_STATES = frozenset(
    {
        "present",
        "reserved",
        "in_transit",
        "lost",
        "quarantined",
    }
)

_SUBJECT_TYPES = frozenset(
    {
        "canonical_identity",
        "local_actor",
        "service_principal",
    }
)

_LOCATIONS = frozenset(
    {
        "inventory",
        "container",
        "room",
        "booth",
        "vault",
    }
)


def _id(value: object) -> str:
    if type(value) is not str or value == "":
        raise PossessionError("id_missing")
    return value


def _choice(value: object, allowed: frozenset[str], code: str) -> str:
    if type(value) is not str or value not in allowed:
        raise PossessionError(code)
    return value


def _flag(value: object, code: str) -> None:
    if type(value) is not bool or value:
        raise PossessionError(code)


def check_possession_change(
    *,
    possession_id: str,
    asset_ref: str,
    owner_subject_id: str,
    possessor_subject_id: str,
    possessor_subject_type: str,
    location_type: str,
    location_ref: str,
    record_state: str,
    effective_from: int,
    owner_changed: bool,
    item_deleted: bool,
    holds_sol: bool,
    writes_balance: bool,
) -> dict[str, object]:
    """Accept one possession change. The returned owner is the owner passed in."""
    possession = _id(possession_id)
    asset = _id(asset_ref)
    owner = _id(owner_subject_id)
    possessor = _id(possessor_subject_id)
    place = _id(location_ref)
    subject_type = _choice(possessor_subject_type, _SUBJECT_TYPES, "bad_subject_type")
    place_type = _choice(location_type, _LOCATIONS, "bad_location")
    state = _choice(record_state, _STATES, "bad_state")
    if type(effective_from) is not int:
        raise PossessionError("bad_time")
    _flag(owner_changed, "owner_unchanged")
    _flag(item_deleted, "item_deleted")
    _flag(holds_sol, "holds_sol")
    _flag(writes_balance, "server_balance")
    return {
        "kind": "possession_change",
        "event": "possession_changed",
        "possession_id": possession,
        "asset_ref": asset,
        "owner_subject_id": owner,
        "possessor_subject_id": possessor,
        "possessor_subject_type": subject_type,
        "location_type": place_type,
        "location_ref": place,
        "record_state": state,
        "effective_from": effective_from,
        "owner_changed": False,
        "item_deleted": False,
        "holds_sol": False,
        "writes_balance": False,
    }
