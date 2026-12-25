"""Observe an attachment group. The group is a noun for later groupwise rules.

protocol/specs/SPRAWL_ATTACHED_GOODS_AND_LICENSES_SPEC_V1.md sections 8 and 18.7.
A closed group stays readable. This check does not remove members.
This module writes nothing, keeps no balance, stores no signature, and routes no SOL.
"""

from __future__ import annotations


class AttachmentGroupError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_STATES = frozenset({"active", "closed"})
_SCOPES = frozenset({"individual", "group"})


def _id(value: object) -> str:
    if type(value) is not str or value == "":
        raise AttachmentGroupError("id_missing")
    return value


def _choice(value: object, allowed: frozenset[str], code: str) -> str:
    if type(value) is not str or value not in allowed:
        raise AttachmentGroupError(code)
    return value


def _refused_flag(value: object, code: str) -> None:
    if type(value) is not bool or value:
        raise AttachmentGroupError(code)


def _members(value: object) -> list[str]:
    if type(value) is not list or len(value) == 0:
        raise AttachmentGroupError("members_missing")
    seen: set[str] = set()
    members: list[str] = []
    for member in value:
        if type(member) is not str or member == "":
            raise AttachmentGroupError("id_missing")
        if member in seen:
            raise AttachmentGroupError("duplicate_member")
        seen.add(member)
        members.append(member)
    return members


def check_attachment_group(
    *,
    attachment_group_id: str,
    group_type: str,
    group_state: str,
    member_ids: list[str],
    detach_scope: str,
    is_license: bool,
    is_item: bool,
    holds_sol: bool,
    writes_balance: bool,
) -> dict[str, object]:
    """Record one attachment group. Neither detach scope removes a member."""
    group_id = _id(attachment_group_id)
    kind = _id(group_type)
    state = _choice(group_state, _STATES, "bad_state")
    members = _members(member_ids)
    scope = _choice(detach_scope, _SCOPES, "bad_scope")
    _refused_flag(is_license, "not_a_group")
    _refused_flag(is_item, "not_a_group")
    _refused_flag(holds_sol, "holds_sol")
    _refused_flag(writes_balance, "server_balance")
    return {
        "kind": "attachment_group",
        "event": "attachment_group.recorded",
        "attachment_group_id": group_id,
        "group_type": kind,
        "group_state": state,
        "member_ids": members,
        "detach_scope": scope,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "item_deleted": False,
        "is_license": False,
        "is_item": False,
    }
