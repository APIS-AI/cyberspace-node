"""Observe one custody acceptance or release.

protocol/specs/SPRAWL_OWNERSHIP_AND_CUSTODY_SPEC_V1.md sections 5.4, 6, 7.4,
10.4, and 11.
An item escrow does not hold SOL. Custody is delegated
holding. The custodian is not the owner. One asset has one active custody
contract. Offered but never accepted stays offered. Expired, defaulted, and
disputed stay visible. Release does not rewrite ownership. The module writes
nothing and keeps no balance.
"""

from __future__ import annotations


class CustodyError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_STATES = frozenset(
    {
        "offered",
        "active",
        "released",
        "expired",
        "defaulted",
        "disputed",
    }
)

_SUBJECT_TYPES = frozenset(
    {
        "canonical_identity",
        "local_actor",
        "service_principal",
    }
)

_RELEASES = frozenset(
    {
        "settlement",
        "timeout",
        "owner_recall",
        "dispute",
        "bridge_wrap",
        "bridge_unwrap",
    }
)

_TERMINAL_EVENTS = {
    "expired": "custody_expired",
    "defaulted": "custody_defaulted",
    "disputed": "custody_disputed",
}


def _text(value: object) -> str:
    if type(value) is not str or value == "":
        raise CustodyError("id_missing")
    return value


def _flag(value: object, code: str) -> None:
    if type(value) is not bool or value:
        raise CustodyError(code)


def _release(value: object, *, required: bool) -> str:
    if value is None or value == "":
        if required:
            raise CustodyError("bad_release")
        return ""
    if type(value) is not str or value not in _RELEASES:
        raise CustodyError("bad_release")
    return value


def check_custody_transition(
    *,
    custody_id: str,
    asset_ref: str,
    owner_subject_id: str,
    custodian_subject_id: str,
    custodian_subject_type: str,
    beneficiary_subject_id: str,
    release_condition_type: str,
    release_reason: str,
    record_state: str,
    accepted: bool,
    accepted_at: int | None,
    two_active: bool,
    owner_changed: bool,
    item_deleted: bool,
    holds_sol: bool,
    writes_balance: bool,
) -> dict[str, object]:
    """Accept one custody observation. The record keeps no balance."""
    custody = _text(custody_id)
    asset = _text(asset_ref)
    owner = _text(owner_subject_id)
    custodian = _text(custodian_subject_id)
    beneficiary = _text(beneficiary_subject_id)
    if type(record_state) is not str or record_state not in _STATES:
        raise CustodyError("bad_state")
    if (
        type(custodian_subject_type) is not str
        or custodian_subject_type not in _SUBJECT_TYPES
    ):
        raise CustodyError("bad_subject_type")
    if custodian == owner:
        raise CustodyError("custodian_is_owner")
    if custodian == beneficiary:
        raise CustodyError("same_party")
    _flag(holds_sol, "holds_sol")
    _flag(writes_balance, "server_balance")
    _flag(two_active, "two_custody")
    _flag(owner_changed, "owner_unchanged")
    _flag(item_deleted, "item_deleted")

    if record_state == "offered":
        if accepted is True or accepted_at is not None:
            raise CustodyError("not_yet_active")
        if accepted is not False:
            raise CustodyError("bad_state")
        reason = _release(release_reason, required=False)
        if reason != "":
            raise CustodyError("bad_release")
        condition = _release(release_condition_type, required=False)
        event = ""
    elif record_state == "active":
        if accepted is not True:
            raise CustodyError("not_yet_active")
        if type(accepted_at) is not int:
            raise CustodyError("bad_state")
        condition = _release(release_condition_type, required=True)
        reason = _release(release_reason, required=False)
        if reason != "":
            raise CustodyError("bad_release")
        event = "custody_accepted"
    elif record_state == "released":
        reason = _release(release_reason, required=True)
        condition = _release(release_condition_type, required=True)
        if condition != reason:
            raise CustodyError("bad_release")
        event = "custody_released"
    else:
        reason = _release(release_reason, required=False)
        condition = _release(release_condition_type, required=False)
        event = _TERMINAL_EVENTS[record_state]

    return {
        "kind": "custody_transition",
        "custody_id": custody,
        "asset_ref": asset,
        "owner_subject_id": owner,
        "custodian_subject_id": custodian,
        "custodian_subject_type": custodian_subject_type,
        "beneficiary_subject_id": beneficiary,
        "release_condition_type": condition,
        "release_reason": reason,
        "record_state": record_state,
        "accepted": accepted,
        "accepted_at": accepted_at,
        "event": event,
        "holds_sol": False,
        "writes_balance": False,
        "item_deleted": False,
    }
