from __future__ import annotations

import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_parcel_permission as perms


ACTIONS = (
    ("build", "parcel.build"),
    ("reshape", "parcel.reshape"),
    ("delete", "parcel.delete"),
    ("manage_access", "parcel.manage_access"),
    ("manage_rental", "parcel.manage_rental"),
    ("manage_teleport", "parcel.manage_teleport"),
    ("manage_audio", "parcel.manage_audio"),
    ("place_object", "parcel.place_object"),
    ("move_foreign_object", "parcel.move_foreign_object"),
    ("return_object_to_owner", "parcel.return_object_to_owner"),
)


def _allow(action: str, key: str, **overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "action": action,
        "role_keys": [key],
        "direct_user_grant": False,
        "actor_is_owner": False,
        "actor_is_group_owner": False,
        "actor_is_node_owner": False,
        "has_room_edit": False,
        "has_group_admin": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return perms.check_parcel_permission(**body)  # type: ignore[arg-type]


def _refuses(code: str, **overrides: object) -> None:
    action = overrides.pop("action", "build")
    key = "parcel.build"
    try:
        _allow(str(action), key, **overrides)
    except perms.ParcelPermissionError as exc:
        assert exc.code == code
        assert isinstance(exc, Exception)
    else:
        raise AssertionError(code)


@pytest.mark.parametrize("action,key", ACTIONS)
def test_each_key_alone(action: str, key: str) -> None:
    allowed = _allow(action, key)
    assert allowed == {
        "action": action,
        "key": key,
        "merged": False,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def test_build_key_refused_for_delete() -> None:
    try:
        _allow("delete", "parcel.build")
    except perms.ParcelPermissionError as exc:
        assert exc.code == "missing_key"
    else:
        raise AssertionError("missing_key")


def test_owner_refused_for_return_object_to_owner() -> None:
    try:
        perms.check_parcel_permission(
            action="return_object_to_owner",
            role_keys=[],
            actor_is_owner=True,
            actor_is_group_owner=True,
            actor_is_node_owner=True,
            has_group_admin=True,
            has_room_edit=True,
        )
    except perms.ParcelPermissionError as exc:
        assert exc.code == "missing_key"
    else:
        raise AssertionError("missing_key")


def test_direct_grant_refused() -> None:
    _refuses("direct_grant", direct_user_grant=True, role_keys=["parcel.build"])


def test_every_refusal_code() -> None:
    _refuses("holds_sol", holds_sol=True)
    _refuses("writes_balance", writes_balance=True)
    _refuses("routes_sol", routes_sol=True)
    _refuses("direct_grant", direct_user_grant=True)
    _refuses("bad_action", action="unknown")
    _refuses("missing_key", role_keys=[])
    _refuses("missing_key", action="delete", role_keys=["parcel.build"])


def test_keyword_only() -> None:
    try:
        perms.check_parcel_permission("build", ["parcel.build"])  # type: ignore[misc]
    except TypeError:
        return
    raise AssertionError("keyword")


def test_role_keys_are_not_stored() -> None:
    keys = ["parcel.delete"]
    allowed = perms.check_parcel_permission(action="delete", role_keys=keys)
    assert allowed["key"] == "parcel.delete"
    assert allowed["merged"] is False
    assert allowed["stored"] is False
    assert keys == ["parcel.delete"]
