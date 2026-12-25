"""Observe one attachment binding.

protocol/specs/SPRAWL_ATTACHED_GOODS_AND_LICENSES_SPEC_V1.md sections 9, 10,
11, and 18.1 through 18.3.

Binding class, transfer behavior, and lock authority are observed here. This
module writes nothing. A royalty is not a debit of a server balance. The check
keeps no balance, stores no signature, and routes no SOL. Detach does not
delete the good. Consumed history stays readable.
"""

from __future__ import annotations


class AttachmentBindingError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_BINDING = frozenset(
    {
        "permanent",
        "owner_detachable",
        "creator_only_detachable",
        "freely_detachable",
        "license_gated_detachable",
        "custody_locked",
        "consumed_on_detach",
    }
)

_TRANSFER = frozenset(
    {
        "bound_to_owner",
        "bound_to_item",
        "non_transferable",
        "requires_relicense",
    }
)

_LOCK = frozenset(
    {
        "owner_imposed",
        "creator_imposed",
        "protocol_imposed",
        "custody_imposed",
    }
)

_ACTIONS = frozenset({"observe", "detach", "transfer"})


def _choice(value: object, allowed: frozenset[str], code: str) -> str:
    if type(value) is not str or value not in allowed:
        raise AttachmentBindingError(code)
    return value


def _closed_flag(value: object, code: str) -> None:
    if type(value) is not bool or value:
        raise AttachmentBindingError(code)


def check_binding(
    *,
    attachment_id: str,
    binding_class: str,
    transfer_behavior: str,
    lock_authority: str,
    terms_accepted: bool,
    custody_active: bool,
    action: str,
    execute_before: bool,
    holds_sol: bool,
    writes_balance: bool,
) -> dict[str, object]:
    """Accept one binding observation. The record keeps no balance."""
    if type(attachment_id) is not str or attachment_id == "":
        raise AttachmentBindingError("id_missing")
    binding = _choice(binding_class, _BINDING, "bad_binding")
    transfer = _choice(transfer_behavior, _TRANSFER, "bad_transfer")
    lock = _choice(lock_authority, _LOCK, "bad_lock")
    if type(terms_accepted) is not bool or (
        lock == "creator_imposed" and terms_accepted is not True
    ):
        raise AttachmentBindingError("silent_veto")
    if type(custody_active) is not bool:
        raise AttachmentBindingError("custody_block")
    act = _choice(action, _ACTIONS, "bad_action")
    if type(execute_before) is not bool:
        raise AttachmentBindingError("bad_execute")
    _closed_flag(holds_sol, "holds_sol")
    _closed_flag(writes_balance, "server_balance")

    consumed = False
    attachment_remains = True
    rights_move = False
    execute_after = execute_before
    readable = True

    if act == "detach":
        if binding == "permanent":
            raise AttachmentBindingError("permanent")
        if binding == "custody_locked" and custody_active is True:
            raise AttachmentBindingError("custody_block")
        if binding == "consumed_on_detach":
            consumed = True
            attachment_remains = True
            execute_after = False
            rights_move = False
            readable = True
        else:
            consumed = False
            attachment_remains = False
            execute_after = False
            rights_move = False
            readable = True
    elif act == "transfer":
        if transfer == "bound_to_item":
            rights_move = True
            attachment_remains = True
            execute_after = execute_before
            consumed = False
        else:
            rights_move = False
            attachment_remains = True
            execute_after = False
            consumed = False

    return {
        "kind": "binding",
        "attachment_id": attachment_id,
        "binding_class": binding,
        "transfer_behavior": transfer,
        "lock_authority": lock,
        "terms_accepted": terms_accepted,
        "custody_active": custody_active,
        "action": act,
        "execute_before": execute_before,
        "execute_after": execute_after,
        "consumed": consumed,
        "attachment_remains": attachment_remains,
        "rights_move": rights_move,
        "readable": readable,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "owner_changed": False,
        "item_deleted": False,
    }
