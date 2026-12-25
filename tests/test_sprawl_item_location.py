from __future__ import annotations

import inspect
import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_item_location as location


ITEM = "item-1"
OWNER = "owner-1"
ACTOR = "actor-2"
ROOM = "room-9"
BOOTH = "booth-3"


def _move(**overrides: object) -> dict[str, object]:
    payload = {
        "item_id": ITEM,
        "owner_subject_id": OWNER,
        "to_location_type": "container",
        "location_ref": "bag-1",
        "owner_changed": False,
        "lifecycle": "active",
        "actor_is_owner": True,
    }
    payload.update(overrides)
    return location.check_location_change(**payload)


def _spawn(**overrides: object) -> dict[str, object]:
    payload = {
        "item_id": ITEM,
        "owner_subject_id": OWNER,
        "actor_subject_id": OWNER,
        "to_location_type": "room_environment",
        "location_ref": ROOM,
        "actor_is_owner": True,
        "has_permission": False,
        "lifecycle": "active",
    }
    payload.update(overrides)
    return location.check_node_spawn(**payload)


def _ret(**overrides: object) -> dict[str, object]:
    payload = {
        "item_id": ITEM,
        "owner_subject_id": OWNER,
        "mode": "return_one",
        "actor_role": "owner",
        "location_ref": OWNER,
        "owner_filter": "",
    }
    payload.update(overrides)
    return location.check_node_return(**payload)


def _refuses(call, code: str, **overrides: object) -> None:
    try:
        call(**overrides)
    except location.ItemLocationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_location_change_keeps_the_owner() -> None:
    moved = _move()
    assert moved == {
        "kind": "location_change",
        "event": "item.possession_changed",
        "item_id": ITEM,
        "owner_subject_id": OWNER,
        "location_type": "container",
        "location_ref": "bag-1",
        "lifecycle": "active",
        "actor_is_owner": True,
        "owner_changed": False,
        "holds_sol": False,
        "writes_balance": False,
    }


def test_unknown_location_may_omit_the_ref() -> None:
    blank = _move(to_location_type="unknown", location_ref="")
    assert blank["location_type"] == "unknown"
    assert blank["location_ref"] == ""
    assert blank["owner_subject_id"] == OWNER
    noted = _move(to_location_type="unknown", location_ref="unresolved")
    assert noted["location_ref"] == "unresolved"


def test_suspended_owner_may_move() -> None:
    moved = _move(
        lifecycle="suspended",
        actor_is_owner=True,
        to_location_type="vault",
        location_ref="vault-1",
    )
    assert moved["owner_subject_id"] == OWNER
    assert moved["event"] == "item.possession_changed"
    assert moved["holds_sol"] is False
    assert moved["writes_balance"] is False


def test_location_change_refusals() -> None:
    _refuses(_move, "id_missing", item_id="")
    _refuses(_move, "id_missing", owner_subject_id="")
    _refuses(_move, "bad_location", to_location_type="room")
    _refuses(_move, "ref_missing", to_location_type="lost", location_ref="")
    _refuses(_move, "ownership_changed", owner_changed=True)
    _refuses(_move, "wrapped", lifecycle="wrapped_external")
    _refuses(_move, "quarantined", lifecycle="quarantined", actor_is_owner=True)
    _refuses(_move, "suspended", lifecycle="suspended", actor_is_owner=False)


def test_spawn_keeps_the_owner() -> None:
    spawned = _spawn()
    assert spawned == {
        "kind": "node_spawn",
        "event": "item.spawned_in_node",
        "item_id": ITEM,
        "owner_subject_id": OWNER,
        "actor_subject_id": OWNER,
        "location_type": "room_environment",
        "location_ref": ROOM,
        "lifecycle": "active",
        "actor_is_owner": True,
        "has_permission": False,
        "owner_changed": False,
        "holds_sol": False,
        "writes_balance": False,
    }


def test_permission_spawns_into_a_booth() -> None:
    spawned = _spawn(
        actor_subject_id=ACTOR,
        actor_is_owner=False,
        has_permission=True,
        to_location_type="booth",
        location_ref=BOOTH,
    )
    assert spawned["owner_subject_id"] == OWNER
    assert spawned["actor_subject_id"] == ACTOR
    assert spawned["location_type"] == "booth"
    assert spawned["event"] == "item.spawned_in_node"
    assert spawned["holds_sol"] is False
    assert spawned["writes_balance"] is False


def test_suspended_owner_may_spawn() -> None:
    spawned = _spawn(lifecycle="suspended", actor_is_owner=True)
    assert spawned["owner_subject_id"] == OWNER
    assert spawned["owner_changed"] is False


def test_spawn_refusals() -> None:
    _refuses(_spawn, "not_spawn_target", to_location_type="container", location_ref="bag-1")
    _refuses(_spawn, "not_spawn_target", to_location_type="avatar_inventory", location_ref=OWNER)
    _refuses(_spawn, "ref_missing", location_ref="")
    _refuses(
        _spawn,
        "spawn_denied",
        actor_subject_id=ACTOR,
        actor_is_owner=False,
        has_permission=False,
    )
    _refuses(_spawn, "wrapped", lifecycle="wrapped_external")
    _refuses(_spawn, "quarantined", lifecycle="quarantined", actor_is_owner=True)
    _refuses(
        _spawn,
        "suspended",
        lifecycle="suspended",
        actor_is_owner=False,
        has_permission=True,
        actor_subject_id=ACTOR,
    )


def test_possessing_the_item_is_not_spawn_permission() -> None:
    params = inspect.signature(location.check_node_spawn).parameters
    assert "currently_possessing" not in params
    assert "possessor_subject_id" not in params
    _refuses(
        _spawn,
        "spawn_denied",
        actor_subject_id=ACTOR,
        actor_is_owner=False,
        has_permission=False,
    )


def test_return_one_keeps_the_owner() -> None:
    returned = _ret()
    assert returned == {
        "kind": "node_return",
        "event": "item.returned_to_owner",
        "item_id": ITEM,
        "owner_subject_id": OWNER,
        "mode": "return_one",
        "actor_role": "owner",
        "location_type": "avatar_inventory",
        "location_ref": OWNER,
        "owner_filter": "",
        "owner_changed": False,
        "holds_sol": False,
        "writes_balance": False,
    }


def test_return_batches() -> None:
    everyone = _ret(mode="return_all", actor_role="node_operator")
    assert everyone["event"] == "item.return_batch"
    assert everyone["location_type"] == "avatar_inventory"
    assert everyone["owner_subject_id"] == OWNER
    assert everyone["holds_sol"] is False
    assert everyone["writes_balance"] is False
    owned = _ret(
        mode="return_all_by_owner",
        actor_role="return_permission",
        owner_filter=OWNER,
    )
    assert owned["event"] == "item.return_batch"
    assert owned["owner_filter"] == OWNER
    assert owned["owner_changed"] is False
    assert owned["location_type"] == "avatar_inventory"


def test_return_refusals() -> None:
    _refuses(_ret, "bad_mode", mode="recall")
    _refuses(_ret, "return_denied", actor_role="bystander")
    _refuses(_ret, "bad_target", location_ref="room-9")
    _refuses(_ret, "filter_missing", mode="return_all_by_owner", owner_filter="")
