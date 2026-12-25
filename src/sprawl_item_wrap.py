"""Observe one wrap custody step.

protocol/specs/SPRAWL_CRYPTO_BRIDGE_SPEC_V1.md sections 4.3, 5.2, 5.3, 6.3,
7.1, 9, 10, and 11.
A wrap writes nothing, stores no signature, calls no chain,
and keeps no balance. Deposit and withdrawal are the retired server ledger.
The bridge is custodian, never the owner. A failed wrap does not delete the
item and does not silently return it.
"""

from __future__ import annotations


class ItemWrapError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_OWNER = "owner"
_BRIDGE = "bridge"

# custody role, lifecycle, transfer blocked, external active, event
_TRANSITIONS: dict[tuple[str, str], tuple[str, str, bool, bool, str]] = {
    ("", "wrap_requested"): (
        _OWNER,
        "active",
        False,
        False,
        "bridge.wrap_requested",
    ),
    ("wrap_requested", "wrap_custody_opened"): (
        _BRIDGE,
        "wrapped_external",
        True,
        False,
        "",
    ),
    ("wrap_custody_opened", "wrap_pending_chain"): (
        _BRIDGE,
        "wrapped_external",
        True,
        False,
        "",
    ),
    ("wrap_pending_chain", "wrap_completed"): (
        _BRIDGE,
        "wrapped_external",
        True,
        True,
        "bridge.wrap_completed",
    ),
    ("wrap_requested", "wrap_failed"): (
        _OWNER,
        "active",
        False,
        False,
        "bridge.wrap_failed",
    ),
    ("wrap_custody_opened", "wrap_failed"): (
        _BRIDGE,
        "wrapped_external",
        True,
        False,
        "bridge.wrap_failed",
    ),
    ("wrap_pending_chain", "wrap_failed"): (
        _BRIDGE,
        "wrapped_external",
        True,
        False,
        "bridge.wrap_failed",
    ),
}


def _text(value: object) -> str:
    if type(value) is not str or value == "":
        raise ItemWrapError("id_missing")
    return value


def _refuse(
    *,
    already_wrapped: object,
    writes_balance: object,
    holds_sol: object,
    item_deleted: object,
) -> None:
    if type(already_wrapped) is not bool or already_wrapped:
        raise ItemWrapError("two_wraps")
    if type(writes_balance) is not bool or writes_balance:
        raise ItemWrapError("server_balance")
    if type(holds_sol) is not bool or holds_sol:
        raise ItemWrapError("holds_sol")
    if type(item_deleted) is not bool or item_deleted:
        raise ItemWrapError("item_deleted")


def check_wrap_transition(
    *,
    wrap_id: str,
    item_id: str,
    owner_subject_id: str,
    bridge_subject_id: str,
    from_phase: str,
    to_phase: str,
    custody_subject_id: str,
    lifecycle: str,
    ordinary_transfer_blocked: bool,
    external_active: bool,
    item_deleted: bool,
    already_wrapped: bool,
    writes_balance: bool,
    holds_sol: bool,
) -> dict[str, object]:
    """Accept one wrap custody step. The record keeps no balance."""
    _refuse(
        already_wrapped=already_wrapped,
        writes_balance=writes_balance,
        holds_sol=holds_sol,
        item_deleted=item_deleted,
    )
    wrap = _text(wrap_id)
    item = _text(item_id)
    owner = _text(owner_subject_id)
    bridge = _text(bridge_subject_id)
    custody = _text(custody_subject_id)
    if owner == bridge:
        raise ItemWrapError("same_party")
    if type(from_phase) is not str or type(to_phase) is not str:
        raise ItemWrapError("bad_transition")
    rule = _TRANSITIONS.get((from_phase, to_phase))
    if rule is None:
        raise ItemWrapError("bad_transition")
    role, life, blocked, external, event = rule
    expected = owner if role == _OWNER else bridge
    if custody != expected:
        raise ItemWrapError("custody_mismatch")
    if type(lifecycle) is not str or lifecycle != life:
        raise ItemWrapError("lifecycle_mismatch")
    if (
        type(ordinary_transfer_blocked) is not bool
        or ordinary_transfer_blocked is not blocked
    ):
        raise ItemWrapError("transfer_mismatch")
    if type(external_active) is not bool or external_active is not external:
        raise ItemWrapError("external_mismatch")
    return {
        "kind": "wrap_transition",
        "wrap_id": wrap,
        "item_id": item,
        "owner_subject_id": owner,
        "bridge_subject_id": bridge,
        "from_phase": from_phase,
        "to_phase": to_phase,
        "custody_subject_id": custody,
        "lifecycle": life,
        "ordinary_transfer_blocked": blocked,
        "external_active": external,
        "event": event,
        "item_deleted": False,
        "holds_sol": False,
        "writes_balance": False,
    }
