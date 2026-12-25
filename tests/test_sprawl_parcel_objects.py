from __future__ import annotations

import inspect
import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_parcel_objects as parcel_objects


QUIET = {
    "stored": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
    "destroyed": False,
    "orphaned": False,
}


def _obj(
    object_id: str,
    owner_id: str,
    *,
    room_id: str = "room-1",
    kind: str = "chair",
    covered: bool = True,
) -> dict[str, object]:
    return {
        "object_id": object_id,
        "owner_id": owner_id,
        "room_id": room_id,
        "kind": kind,
        "covered": covered,
    }


def _refuses(code: str, call) -> None:
    try:
        call()
    except parcel_objects.ParcelObjectError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_public_functions_are_keyword_only() -> None:
    names = [
        "check_object_node",
        "check_parcel_delete",
        "check_owner_pickup",
        "check_foreign_return",
        "check_rental_end_objects",
        "check_access_change",
    ]
    for name in names:
        signature = inspect.signature(getattr(parcel_objects, name))
        for parameter in signature.parameters.values():
            assert parameter.kind is inspect.Parameter.KEYWORD_ONLY


def test_object_node_refuses_missing_vault() -> None:
    _refuses(
        "vault_required",
        lambda: parcel_objects.check_object_node(
            supports_objects=True,
            vault_ready=False,
        ),
    )


def test_object_node_with_vault_is_valid() -> None:
    observed = parcel_objects.check_object_node(
        supports_objects=True,
        vault_ready=True,
    )
    assert observed == {"valid": True, **QUIET}


def test_node_without_objects_is_valid_without_a_vault() -> None:
    observed = parcel_objects.check_object_node(
        supports_objects=False,
        vault_ready=False,
    )
    assert observed["valid"] is True
    assert observed["stored"] is False


def test_delete_blocked_by_objects() -> None:
    _refuses(
        "objects_remain",
        lambda: parcel_objects.check_parcel_delete(object_count=2),
    )


def test_delete_with_zero_objects_would_delete() -> None:
    observed = parcel_objects.check_parcel_delete(object_count=0)
    assert observed == {"would_delete": True, **QUIET}


def test_owner_pickup() -> None:
    observed = parcel_objects.check_owner_pickup(
        actor_owns=True,
        object_kind="chair",
        walls_locked=True,
    )
    assert observed == {"recovered": True, "used_return_key": False, **QUIET}


def test_locked_wall_refuses_the_owner() -> None:
    _refuses(
        "wall_locked",
        lambda: parcel_objects.check_owner_pickup(
            actor_owns=True,
            object_kind="wall",
            walls_locked=True,
        ),
    )


def test_locked_wall_refuses_a_non_owner() -> None:
    _refuses(
        "wall_locked",
        lambda: parcel_objects.check_owner_pickup(
            actor_owns=False,
            object_kind="wall",
            walls_locked=True,
        ),
    )


def test_unlocked_wall_returns_to_the_owner() -> None:
    observed = parcel_objects.check_owner_pickup(
        actor_owns=True,
        object_kind="wall",
        walls_locked=False,
    )
    assert observed["recovered"] is True
    assert observed["used_return_key"] is False


def test_pickup_refuses_a_non_owner() -> None:
    _refuses(
        "not_owner",
        lambda: parcel_objects.check_owner_pickup(
            actor_owns=False,
            object_kind="chair",
            walls_locked=False,
        ),
    )


def test_foreign_return_uses_the_parcel_key() -> None:
    observed = parcel_objects.check_foreign_return(
        has_return_key=True,
        actor_is_group_owner=True,
        has_room_edit=True,
        actor_is_node_owner=True,
        has_group_admin=True,
    )
    assert observed == {
        "returned": True,
        "return_key": "parcel.return_object_to_owner",
        "used_return_key": True,
        **QUIET,
    }


def test_foreign_return_refuses_roles_without_the_key() -> None:
    roles = [
        {"actor_is_group_owner": True},
        {"has_group_admin": True},
        {"has_room_edit": True},
        {"actor_is_node_owner": True},
        {},
    ]
    for role in roles:
        _refuses(
            "missing_key",
            lambda role=role: parcel_objects.check_foreign_return(
                has_return_key=False,
                **role,
            ),
        )


def test_rental_end_filters_objects() -> None:
    source = [
        _obj("chair-1", "renter-1", kind="chair", covered=True),
        _obj("wall-1", "renter-1", kind="wall", covered=True),
        _obj("lamp-1", "other-1", kind="lamp", covered=True),
        _obj("table-1", "renter-1", kind="table", covered=False),
        _obj("rug-1", "renter-1", room_id="room-2", kind="rug", covered=True),
    ]
    snapshot = [dict(item) for item in source]
    observed = parcel_objects.check_rental_end_objects(
        renter_id="renter-1",
        objects=source,
    )
    assert observed == {
        "returned_object_ids": ["chair-1", "rug-1"],
        **QUIET,
    }
    assert source == snapshot


def test_rental_end_missing_renter() -> None:
    objects = [_obj("chair-1", "renter-1")]
    _refuses(
        "missing_renter",
        lambda: parcel_objects.check_rental_end_objects(
            renter_id="",
            objects=objects,
        ),
    )
    _refuses(
        "missing_renter",
        lambda: parcel_objects.check_rental_end_objects(
            renter_id=None,
            objects=objects,
        ),
    )


def test_access_change_order() -> None:
    source = [
        _obj("guest-chair", "guest-1"),
        _obj("guest-wall", "guest-1", kind="wall", covered=False),
        _obj("tenant-lamp", "tenant-1"),
        _obj("owner-sofa", "owner-1"),
        _obj("kept-stool", "visitor-1"),
    ]
    observed = parcel_objects.check_access_change(
        ejected_user_ids=["guest-1", "tenant-1", "owner-1"],
        parcel_owner_id="owner-1",
        tenant_id="tenant-1",
        rental_active=True,
        objects=source,
        vault_ready=True,
    )
    assert observed == {
        "returned_object_ids": ["guest-chair", "guest-wall"],
        "steps": ["evaluate", "eject", "return", "commit"],
        "committed": False,
        **QUIET,
    }


def test_tenant_objects_stay_during_a_rental() -> None:
    observed = parcel_objects.check_access_change(
        ejected_user_ids=["tenant-1", "owner-1"],
        parcel_owner_id="owner-1",
        tenant_id="tenant-1",
        rental_active=True,
        objects=[
            _obj("tenant-chair", "tenant-1"),
            _obj("owner-wall", "owner-1", kind="wall"),
        ],
        vault_ready=False,
    )
    assert observed["returned_object_ids"] == []
    assert observed["committed"] is False
    assert observed["stored"] is False
    assert observed["destroyed"] is False
    assert observed["orphaned"] is False


def test_tenant_objects_return_after_the_rental() -> None:
    observed = parcel_objects.check_access_change(
        ejected_user_ids=["tenant-1"],
        parcel_owner_id="owner-1",
        tenant_id="tenant-1",
        rental_active=False,
        objects=[_obj("tenant-chair", "tenant-1")],
        vault_ready=True,
    )
    assert observed["returned_object_ids"] == ["tenant-chair"]
    assert observed["committed"] is False


def test_access_change_refuses_without_a_vault() -> None:
    _refuses(
        "vault_required",
        lambda: parcel_objects.check_access_change(
            ejected_user_ids=["guest-1"],
            parcel_owner_id="owner-1",
            tenant_id="tenant-1",
            rental_active=True,
            objects=[_obj("guest-chair", "guest-1")],
            vault_ready=False,
        ),
    )


def test_every_refusal_code() -> None:
    cases = [
        (
            "vault_required",
            lambda: parcel_objects.check_object_node(
                supports_objects=True,
                vault_ready=False,
            ),
        ),
        (
            "objects_remain",
            lambda: parcel_objects.check_parcel_delete(object_count=1),
        ),
        (
            "wall_locked",
            lambda: parcel_objects.check_owner_pickup(
                actor_owns=True,
                object_kind="wall",
                walls_locked=True,
            ),
        ),
        (
            "not_owner",
            lambda: parcel_objects.check_owner_pickup(
                actor_owns=False,
                object_kind="chair",
                walls_locked=False,
            ),
        ),
        (
            "missing_key",
            lambda: parcel_objects.check_foreign_return(
                has_return_key=False,
                actor_is_node_owner=True,
            ),
        ),
        (
            "missing_renter",
            lambda: parcel_objects.check_rental_end_objects(
                renter_id="",
                objects=[],
            ),
        ),
        (
            "holds_sol",
            lambda: parcel_objects.check_object_node(
                supports_objects=True,
                vault_ready=True,
                holds_sol=True,
            ),
        ),
        (
            "writes_balance",
            lambda: parcel_objects.check_parcel_delete(
                object_count=0,
                writes_balance=True,
            ),
        ),
        (
            "routes_sol",
            lambda: parcel_objects.check_owner_pickup(
                actor_owns=True,
                object_kind="chair",
                walls_locked=False,
                routes_sol=True,
            ),
        ),
    ]
    seen: list[str] = []
    for code, call in cases:
        _refuses(code, call)
        seen.append(code)
    assert seen == [
        "vault_required",
        "objects_remain",
        "wall_locked",
        "not_owner",
        "missing_key",
        "missing_renter",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    ]


def test_movement_flags_refuse_on_every_check() -> None:
    calls = [
        lambda **flags: parcel_objects.check_object_node(
            supports_objects=False,
            vault_ready=False,
            **flags,
        ),
        lambda **flags: parcel_objects.check_parcel_delete(object_count=0, **flags),
        lambda **flags: parcel_objects.check_owner_pickup(
            actor_owns=True,
            object_kind="chair",
            walls_locked=False,
            **flags,
        ),
        lambda **flags: parcel_objects.check_foreign_return(
            has_return_key=True,
            **flags,
        ),
        lambda **flags: parcel_objects.check_rental_end_objects(
            renter_id="renter-1",
            objects=[],
            **flags,
        ),
        lambda **flags: parcel_objects.check_access_change(
            ejected_user_ids=[],
            parcel_owner_id="owner-1",
            tenant_id="tenant-1",
            rental_active=False,
            objects=[],
            vault_ready=False,
            **flags,
        ),
    ]
    for call in calls:
        for code in ("holds_sol", "writes_balance", "routes_sol"):
            _refuses(code, lambda call=call, code=code: call(**{code: True}))
