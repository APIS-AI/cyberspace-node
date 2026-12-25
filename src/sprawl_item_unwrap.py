"""Observe one item unwrap transition.

protocol/specs/SPRAWL_CRYPTO_BRIDGE_SPEC_V1.md sections 4.4, 5.2, 5.3, 6.4, 7.2, 9, 10, and 11.
This check writes nothing and calls no chain. It stores no
signature and keeps no balance. The bridge is custodian, not owner. A failed
unwrap does not activate the native item while the external representation is
still active. Deposit and withdrawal are not this module.
"""

from __future__ import annotations


class ItemUnwrapError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_BRIDGE = "bridge"
_OWNER = "owner"
_WRAPPED = "wrapped_external"
_ACTIVE = "active"

# custody who, lifecycle, transfer blocked, external active, native active, event
_STEPS: dict[tuple[str, str], tuple[str, str, bool, bool, bool, str]] = {
    ("", "unwrap_requested"): (
        _BRIDGE,
        _WRAPPED,
        True,
        True,
        False,
        "bridge.unwrap_requested",
    ),
    ("unwrap_requested", "unwrap_pending_chain"): (
        _BRIDGE,
        _WRAPPED,
        True,
        True,
        False,
        "",
    ),
    ("unwrap_pending_chain", "unwrap_custody_released"): (
        _OWNER,
        _WRAPPED,
        True,
        False,
        False,
        "",
    ),
    ("unwrap_custody_released", "unwrap_completed"): (
        _OWNER,
        _ACTIVE,
        False,
        False,
        True,
        "bridge.unwrap_completed",
    ),
    ("unwrap_requested", "unwrap_failed"): (
        _BRIDGE,
        _WRAPPED,
        True,
        True,
        False,
        "bridge.unwrap_failed",
    ),
    ("unwrap_pending_chain", "unwrap_failed"): (
        _BRIDGE,
        _WRAPPED,
        True,
        True,
        False,
        "bridge.unwrap_failed",
    ),
}


def _refuse(
    *,
    writes_balance: object,
    holds_sol: object,
    item_deleted: object,
) -> None:
    if type(writes_balance) is not bool or writes_balance:
        raise ItemUnwrapError("server_balance")
    if type(holds_sol) is not bool or holds_sol:
        raise ItemUnwrapError("holds_sol")
    if type(item_deleted) is not bool or item_deleted:
        raise ItemUnwrapError("item_deleted")


def _id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ItemUnwrapError("id_missing")
    return value


def _flag(value: object, expected: bool, code: str) -> bool:
    if type(value) is not bool or value is not expected:
        raise ItemUnwrapError(code)
    return value


def check_unwrap_transition(
    *,
    unwrap_id: str,
    item_id: str,
    owner_subject_id: str,
    bridge_subject_id: str,
    wrap_status: str,
    from_status: str,
    to_status: str,
    custody_subject_id: str,
    lifecycle: str,
    ordinary_transfer_blocked: bool,
    external_active: bool,
    native_active: bool,
    item_deleted: bool = False,
    writes_balance: bool = False,
    holds_sol: bool = False,
) -> dict[str, object]:
    """Accept one unwrap step. One representation is live. No balance is written."""
    _refuse(
        writes_balance=writes_balance,
        holds_sol=holds_sol,
        item_deleted=item_deleted,
    )
    unwrap = _id(unwrap_id)
    item = _id(item_id)
    owner = _id(owner_subject_id)
    bridge = _id(bridge_subject_id)
    custody = _id(custody_subject_id)
    if owner == bridge:
        raise ItemUnwrapError("same_party")
    if type(wrap_status) is not str or wrap_status != "wrap_completed":
        raise ItemUnwrapError("wrap_not_complete")
    if type(external_active) is bool and type(native_active) is bool:
        if external_active is True and native_active is True:
            raise ItemUnwrapError("two_active")
    if type(from_status) is not str or type(to_status) is not str:
        raise ItemUnwrapError("bad_transition")
    rule = _STEPS.get((from_status, to_status))
    if rule is None:
        raise ItemUnwrapError("bad_transition")
    who, life, blocked, external, native, event = rule
    expected_custody = bridge if who == _BRIDGE else owner
    if custody != expected_custody:
        raise ItemUnwrapError("custody_mismatch")
    if type(lifecycle) is not str or lifecycle != life:
        raise ItemUnwrapError("lifecycle_mismatch")
    _flag(ordinary_transfer_blocked, blocked, "transfer_mismatch")
    _flag(external_active, external, "external_mismatch")
    _flag(native_active, native, "native_mismatch")
    return {
        "kind": "unwrap_transition",
        "unwrap_id": unwrap,
        "item_id": item,
        "owner_subject_id": owner,
        "bridge_subject_id": bridge,
        "from_status": from_status,
        "status": to_status,
        "custody_subject_id": custody,
        "lifecycle": lifecycle,
        "ordinary_transfer_blocked": blocked,
        "external_active": external,
        "native_active": native,
        "event": event,
        "item_deleted": False,
        "holds_sol": False,
        "writes_balance": False,
    }
