from __future__ import annotations

import inspect
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_group_role as roles


ROLE = "role-1"
GROUP = "group-1"
KEY = "guide"
OWNER_KEY = "owner"

OWNER_SET = [
    "group.admin",
    "group.profile.edit",
    "group.member.add",
    "group.member.remove",
    "group.role.create",
    "group.role.assign",
    "room.create",
    "room.edit",
    "room.delete",
    "portal.create",
    "portal.edit",
    "portal.delete",
]


def _role(**overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "role_id": ROLE,
        "group_id": GROUP,
        "role_key": KEY,
        "action": "observe",
        "protected": False,
        "permissions": ["room.mute"],
        "title": "Guide",
        "display_name": "Floor guide",
        "title_grants_permission": False,
        "second_group": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "created_at": 1_000,
        "updated_at": 1_100,
    }
    body.update(overrides)
    return roles.check_role(**body)  # type: ignore[arg-type]


def _refuses(code: str, **overrides: object) -> None:
    try:
        _role(**overrides)
    except roles.RoleError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_check_role_is_keyword_only() -> None:
    signature = inspect.signature(roles.check_role)
    assert signature.parameters
    assert all(
        item.kind is inspect.Parameter.KEYWORD_ONLY
        for item in signature.parameters.values()
    )
    with pytest.raises(TypeError):
        roles.check_role(ROLE, GROUP, KEY)  # type: ignore[misc]


def test_observe_custom_role() -> None:
    seen = _role()
    assert seen == {
        "kind": "role",
        "role_id": ROLE,
        "group_id": GROUP,
        "role_key": KEY,
        "display_name": "Floor guide",
        "title": "Guide",
        "protected": False,
        "action": "observe",
        "permissions": ["room.mute"],
        "owner_permissions_complete": False,
        "title_is_permission": False,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "would_delete": False,
        "would_detach": False,
        "removed": False,
        "created_at": 1_000,
        "updated_at": 1_100,
    }


def test_owner_permission_set_when_omitted() -> None:
    seen = _role(
        role_key=OWNER_KEY,
        protected=True,
        permissions=None,
        title="Owner",
        display_name="Owner",
    )
    assert seen["kind"] == "role"
    assert seen["protected"] is True
    assert seen["permissions"] == OWNER_SET
    assert seen["permissions"] == list(roles.OWNER_PERMISSIONS)
    assert seen["owner_permissions_complete"] is True
    assert seen["title"] == "Owner"
    assert seen["title_is_permission"] is False
    assert seen["stored"] is False
    assert seen["holds_sol"] is False
    assert seen["writes_balance"] is False
    assert seen["routes_sol"] is False
    assert seen["removed"] is False
    assert seen["would_delete"] is False


def test_owner_permission_set_accepts_a_covering_list() -> None:
    seen = _role(
        role_key=OWNER_KEY,
        protected=True,
        permissions=list(reversed(OWNER_SET)) + ["room.mute", "room.mute"],
    )
    assert seen["permissions"] == OWNER_SET + ["room.mute"]
    assert seen["owner_permissions_complete"] is True
    assert seen["stored"] is False


def test_custom_role_may_list_a_subset() -> None:
    seen = _role(permissions=["room.create", "portal.edit"])
    assert seen["protected"] is False
    assert seen["permissions"] == ["room.create", "portal.edit"]
    assert seen["owner_permissions_complete"] is False
    assert seen["stored"] is False


def test_custom_delete_stores_nothing() -> None:
    deleted = _role(action="delete", permissions=["room.kick"])
    assert deleted["action"] == "delete"
    assert deleted["would_delete"] is True
    assert deleted["would_detach"] is False
    assert deleted["stored"] is False
    assert deleted["removed"] is False
    assert deleted["kind"] == "role"
    assert deleted["role_id"] == ROLE
    assert deleted["holds_sol"] is False
    assert deleted["writes_balance"] is False
    assert deleted["routes_sol"] is False
    assert deleted["title_is_permission"] is False
    still = _role()
    assert still["action"] == "observe"
    assert still["role_id"] == ROLE
    assert still["stored"] is False
    assert still["removed"] is False


def test_custom_detach_stores_nothing() -> None:
    detached = _role(action="detach")
    assert detached["would_detach"] is True
    assert detached["would_delete"] is False
    assert detached["stored"] is False
    assert detached["removed"] is False


def test_blank_ids_are_missing() -> None:
    _refuses("id_missing", role_id=None)
    _refuses("id_missing", role_id="")
    _refuses("id_missing", role_id="   ")
    _refuses("id_missing", group_id=None)
    _refuses("id_missing", group_id="")
    _refuses("id_missing", role_key=None)
    _refuses("id_missing", role_key="")


def test_protected_owner_role_stays() -> None:
    _refuses("owner_protected", protected=True, action="delete", permissions=None)
    _refuses("owner_protected", protected=True, action="detach", permissions=OWNER_SET)


def test_bad_action() -> None:
    _refuses("bad_action", action="assign")
    _refuses("bad_action", action="")
    _refuses("bad_action", action=None)


def test_title_does_not_grant_permission() -> None:
    _refuses("title_is_permission", title="Owner", title_grants_permission=True)


@pytest.mark.parametrize("dropped", OWNER_SET)
def test_owner_permissions_must_be_complete(dropped: str) -> None:
    partial = [key for key in OWNER_SET if key != dropped]
    _refuses("owner_permissions", protected=True, permissions=partial)


def test_empty_owner_permissions() -> None:
    _refuses("owner_permissions", protected=True, permissions=[])


def test_one_group() -> None:
    _refuses("one_group", second_group=True)


def test_holds_sol() -> None:
    _refuses("holds_sol", holds_sol=True)


def test_writes_balance() -> None:
    _refuses("writes_balance", writes_balance=True)


def test_routes_sol() -> None:
    _refuses("routes_sol", routes_sol=True)
