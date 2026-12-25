"""Role permission and plugin policy observation."""

import builtins
import inspect
import sys
from pathlib import Path

import pytest

_NODE = Path(__file__).resolve().parent.parent
_ROOT = _NODE.parent
for _entry in (str(_ROOT), str(_NODE)):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)

try:
    from node.sprawl_role_permission import (
        PermissionError as RolePermissionError,
        check_plugin_policy,
        check_role_permission,
    )
except ImportError:
    from sprawl_role_permission import (
        PermissionError as RolePermissionError,
        check_plugin_policy,
        check_role_permission,
    )


_PERMISSIONS = (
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
    "room.kick",
    "portal.create",
    "portal.edit",
    "portal.delete",
    "item.spawn.own",
    "item.spawn.foreign",
    "item.return.one",
    "item.return.all",
    "item.return.all_by_owner",
)


def _ids(**overrides):
    values = {
        "group_id": "group-1",
        "role_id": "role-1",
        "identity_id": "identity-1",
        "membership_state": "active",
        "permission": "room.kick",
    }
    values.update(overrides)
    return values


def _accepted(result):
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "balance" not in result
    assert "signature" not in result


def _raises(code, **overrides):
    with pytest.raises(RolePermissionError) as caught:
        check_role_permission(**_ids(**overrides))
    assert caught.value.code == code
    assert isinstance(caught.value, builtins.PermissionError)


def test_functions_are_keyword_only():
    for fn in (check_role_permission, check_plugin_policy):
        for param in inspect.signature(fn).parameters.values():
            assert param.kind is inspect.Parameter.KEYWORD_ONLY


@pytest.mark.parametrize("permission", _PERMISSIONS)
def test_active_grant_keeps_only_named_permission(permission):
    result = check_role_permission(**_ids(permission=permission))
    assert result["granted"] == [permission]
    assert result["permission"] == permission
    assert result["merged"] is False
    assert result["staff_exclusion"] is False
    assert result["excluded_by_permission"] is False
    assert result["delisted"] is False
    assert result["action"] == "observe"
    _accepted(result)


def test_room_kick_does_not_grant_room_delete():
    kick = check_role_permission(**_ids(permission="room.kick"))
    delete = check_role_permission(**_ids(permission="room.delete"))
    assert kick["granted"] == ["room.kick"]
    assert "room.delete" not in kick["granted"]
    assert delete["granted"] == ["room.delete"]
    assert "room.kick" not in delete["granted"]
    _accepted(kick)
    _accepted(delete)


@pytest.mark.parametrize(
    "field",
    ["group_id", "role_id", "identity_id"],
)
@pytest.mark.parametrize("missing", [None, ""])
def test_missing_id(field, missing):
    _raises("id_missing", **{field: missing})


@pytest.mark.parametrize("state", ["invited", "suspended", "removed"])
def test_membership_not_active(state):
    _raises("not_active", membership_state=state)


@pytest.mark.parametrize("permission", ["room.ban", "group.owner", "", None])
def test_unknown_permission(permission):
    _raises("unknown_permission", permission=permission)


def test_implied_key_is_refused():
    _raises("merged_key", implied=True, permission="room.kick")


@pytest.mark.parametrize("permission", ["room.kick", "group.admin", "room.delete"])
def test_display_only_keeps_permission(permission):
    result = check_role_permission(
        **_ids(permission=permission, display_only=True)
    )
    assert result["granted"] == [permission]
    assert result["staff_exclusion"] is False
    assert result["delisted"] is False
    _accepted(result)


def test_drops_permission_refused():
    _raises("display_reduces", display_only=True, drops_permission=True)


@pytest.mark.parametrize("permission", ["room.kick", "group.admin"])
def test_staff_grant_blocks_exclude(permission):
    with pytest.raises(RolePermissionError) as caught:
        check_role_permission(
            **_ids(
                permission=permission,
                action="exclude",
                staff_grant_live=True,
                identity_id="apis-staff",
            )
        )
    assert caught.value.code == "staff_grant"
    assert isinstance(caught.value, builtins.PermissionError)


def test_observe_with_live_staff_grant_does_not_delist():
    result = check_role_permission(
        **_ids(
            permission="room.kick",
            action="observe",
            staff_grant_live=True,
            identity_id="apis-staff",
        )
    )
    assert result["granted"] == ["room.kick"]
    assert result["staff_exclusion"] is False
    assert result["excluded_by_permission"] is False
    assert result["delisted"] is False
    _accepted(result)


@pytest.mark.parametrize("permission", ["room.kick", "group.admin"])
def test_exclude_without_grant_uses_permission(permission):
    result = check_role_permission(
        **_ids(
            permission=permission,
            action="exclude",
            staff_grant_live=False,
            identity_id="apis-staff",
        )
    )
    assert result["granted"] == [permission]
    assert result["excluded_by_permission"] is True
    assert result["staff_exclusion"] is False
    assert result["delisted"] is False
    _accepted(result)


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_role_permission_refuses_balance_flags(flag):
    _raises(flag, **{flag: True})


@pytest.mark.parametrize("policy", ["allow", "deny", "inherit"])
def test_plugin_policy_is_not_a_room_permission(policy):
    result = check_plugin_policy(
        governing_group="group-1",
        role_id="role-1",
        policy=policy,
    )
    assert result["policy"] == policy
    assert result["permission_granted"] is False
    assert result["room_permission"] is False
    assert result["second_governor"] is False
    assert result["governing_group"] == "group-1"
    assert result["role_id"] == "role-1"
    _accepted(result)


@pytest.mark.parametrize("policy", ["permit", "ALLOW", "", None])
def test_bad_plugin_policy(policy):
    with pytest.raises(RolePermissionError) as caught:
        check_plugin_policy(
            governing_group="group-1",
            role_id="role-1",
            policy=policy,
        )
    assert caught.value.code == "bad_policy"


def test_second_governor_refused():
    with pytest.raises(RolePermissionError) as caught:
        check_plugin_policy(
            governing_group="group-1",
            role_id="role-1",
            policy="allow",
            second_governor=True,
        )
    assert caught.value.code == "second_governor"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_plugin_policy_refuses_balance_flags(flag):
    with pytest.raises(RolePermissionError) as caught:
        check_plugin_policy(
            governing_group="group-1",
            role_id="role-1",
            policy="deny",
            **{flag: True},
        )
    assert caught.value.code == flag
