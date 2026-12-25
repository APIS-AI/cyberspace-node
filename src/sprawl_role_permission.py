"""Observe one group-role permission, or one node plugin role policy.

protocol/specs/SPRAWL_GROUPS_AND_ROLE_GOVERNANCE_SPEC_V1.md
sections Role Permissions, Node Plugin Role Policies, Role Assignment,
and Display Model.

Keys stay separate. Display does not drop a grant. A plugin policy is
not a room permission. This module writes nothing, keeps no balance,
stores no signature, and does not delist a node.
"""

from __future__ import annotations

_BuiltinPermissionError = PermissionError


class PermissionError(_BuiltinPermissionError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_PERMISSIONS = frozenset(
    {
        "group.admin",
        "group.profile.edit",
        "group.member.add",
        "group.member.remove",
        "group.role.create",
        "group.role.assign",
        "room.create",
        "room.edit",
        "room.delete",
        "room.mute",
        "chat.images.manage",
        "room.join_request_inspect",
        "room.kick",
        "portal.create",
        "portal.edit",
        "portal.delete",
        "item.spawn.own",
        "item.spawn.foreign",
        "item.return.one",
        "item.return.all",
        "item.return.all_by_owner",
    }
)

# Live staff entry grants block only these keys from keeping someone off.
_STAFF_GRANT_KEYS = frozenset({"room.kick", "group.admin"})

_POLICIES = frozenset({"allow", "deny", "inherit"})


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise PermissionError(code)


def _require_id(value: object) -> None:
    if type(value) is not str or value == "":
        raise PermissionError("id_missing")


def _refuse_balance(
    *,
    holds_sol: object,
    writes_balance: object,
    routes_sol: object,
) -> None:
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")


def check_role_permission(
    *,
    group_id: object,
    role_id: object,
    identity_id: object,
    membership_state: object,
    permission: object,
    action: object = "observe",
    display_only: object = False,
    drops_permission: object = False,
    implied: object = False,
    staff_grant_live: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Observe one named permission key. Nothing is stored."""
    _refuse_balance(
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    _require_id(group_id)
    _require_id(role_id)
    _require_id(identity_id)
    if membership_state != "active":
        raise PermissionError("not_active")
    if type(permission) is not str or permission not in _PERMISSIONS:
        raise PermissionError("unknown_permission")
    _refuse_when_true(implied, "merged_key")
    _refuse_when_true(drops_permission, "display_reduces")

    excluded_by_permission = False
    if action == "exclude" and permission in _STAFF_GRANT_KEYS:
        if staff_grant_live is True:
            raise PermissionError("staff_grant")
        excluded_by_permission = True

    # display_only is presentation. The named key stays granted alone.
    _ = display_only
    return {
        "action": action,
        "permission": permission,
        "granted": [permission],
        "merged": False,
        "staff_exclusion": False,
        "excluded_by_permission": excluded_by_permission,
        "delisted": False,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def check_plugin_policy(
    *,
    governing_group: object,
    role_id: object,
    policy: object,
    second_governor: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Observe one plugin policy. It does not grant a room permission."""
    _refuse_balance(
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    _require_id(governing_group)
    _require_id(role_id)
    _refuse_when_true(second_governor, "second_governor")
    if type(policy) is not str or policy not in _POLICIES:
        raise PermissionError("bad_policy")
    return {
        "governing_group": governing_group,
        "role_id": role_id,
        "policy": policy,
        "permission_granted": False,
        "room_permission": False,
        "second_governor": False,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
