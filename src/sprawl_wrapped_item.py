"""Observe whether one action is allowed on a wrapped native item.

protocol/specs/SPRAWL_CRYPTO_BRIDGE_SPEC_V1.md sections 5.2, 5.3, 7.1, and 11.
This check writes nothing and calls no chain. It stores no
signature and keeps no balance. The bridge is custodian, not owner. A wrapped
native item is not transferable through ordinary inventory flow. One item has
one active external wrap. A failed path does not delete the item and does not
leave two active representations. Deposit and withdrawal are not this module.
"""

from __future__ import annotations


class WrappedItemError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_ACTIVE = "active"
_WRAPPED = "wrapped_external"
_ACTIONS = frozenset({"ordinary_transfer", "second_wrap", "wear", "place"})


def _id(value: object) -> str:
    if type(value) is not str or value == "":
        raise WrappedItemError("id_missing")
    return value


def _refuse_bool(value: object, code: str) -> None:
    if type(value) is not bool or value:
        raise WrappedItemError(code)


def _flag(value: object, expected: bool, code: str) -> None:
    if type(value) is not bool or value is not expected:
        raise WrappedItemError(code)


def check_wrapped_action(
    *,
    wrap_id: str,
    item_id: str,
    owner_subject_id: str,
    bridge_subject_id: str,
    lifecycle: str,
    action: str,
    external_active: bool,
    native_active: bool,
    owner_changed: bool,
    item_deleted: bool,
    holds_sol: bool,
    writes_balance: bool,
) -> dict[str, object]:
    """Accept one inventory action. The bridge stays custodian. No balance is written."""
    _refuse_bool(holds_sol, "holds_sol")
    _refuse_bool(writes_balance, "server_balance")
    _refuse_bool(item_deleted, "item_deleted")
    _refuse_bool(owner_changed, "owner_unchanged")
    wrap = _id(wrap_id)
    item = _id(item_id)
    owner = _id(owner_subject_id)
    bridge = _id(bridge_subject_id)
    if owner == bridge:
        raise WrappedItemError("same_party")
    if type(external_active) is bool and type(native_active) is bool:
        if external_active is True and native_active is True:
            raise WrappedItemError("two_active")
    if type(lifecycle) is not str or lifecycle not in (_WRAPPED, _ACTIVE):
        raise WrappedItemError("bad_lifecycle")
    if type(action) is not str or action not in _ACTIONS:
        raise WrappedItemError("bad_action")
    if lifecycle == _WRAPPED:
        blocked = True
        external = True
        native = False
    else:
        blocked = False
        external = False
        native = True
    _flag(external_active, external, "external_mismatch")
    _flag(native_active, native, "native_mismatch")
    if lifecycle == _ACTIVE and action == "second_wrap":
        raise WrappedItemError("not_wrapped")
    if lifecycle == _WRAPPED and action == "ordinary_transfer":
        raise WrappedItemError("ordinary_transfer_blocked")
    if lifecycle == _WRAPPED and action == "second_wrap":
        raise WrappedItemError("two_wraps")
    return {
        "kind": "wrapped_action",
        "wrap_id": wrap,
        "item_id": item,
        "owner_subject_id": owner,
        "bridge_subject_id": bridge,
        "action": action,
        "lifecycle": lifecycle,
        "ordinary_transfer_blocked": blocked,
        "external_active": external,
        "native_active": native,
        "holds_sol": False,
        "writes_balance": False,
        "item_deleted": False,
    }
