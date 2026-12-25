from __future__ import annotations

import inspect
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_attachment as attachment


_ID_FIELDS = (
    "attachment_id",
    "parent_asset_ref",
    "attached_good_id",
    "attach_point",
    "attached_at",
    "local_position",
    "local_rotation",
    "local_scale",
)

_STATES = (
    "active",
    "pending_attach",
    "pending_detach",
    "detached",
    "consumed",
    "suspended",
)

_KEEP_BINDINGS = (
    "permanent",
    "owner_detachable",
    "creator_only_detachable",
    "freely_detachable",
    "license_gated_detachable",
    "custody_locked",
)


def _attach(**overrides: object) -> dict[str, object]:
    payload = {
        "attachment_id": "att-1",
        "parent_asset_ref": "item-1",
        "parent_class": "item_instance",
        "attached_good_id": "good-1",
        "attach_point": "left_hand",
        "attached_at": "2026-10-06T00:00:00Z",
        "local_position": "0,1,0",
        "local_rotation": "0,0,0,1",
        "local_scale": "1,1,1",
        "attachment_state": "active",
        "depth": 1,
        "parent_is_attached_good": False,
        "good_destroyed": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    payload.update(overrides)
    return attachment.check_attachment(**payload)


def _detach(**overrides: object) -> dict[str, object]:
    payload = {
        "attachment_id": "att-1",
        "binding_class": "owner_detachable",
        "child_active": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    payload.update(overrides)
    return attachment.check_detach(**payload)


def _refuses_attach(code: str, **overrides: object) -> None:
    with pytest.raises(attachment.AttachmentError) as caught:
        _attach(**overrides)
    assert caught.value.code == code


def _refuses_detach(code: str, **overrides: object) -> None:
    with pytest.raises(attachment.AttachmentError) as caught:
        _detach(**overrides)
    assert caught.value.code == code


def test_functions_are_keyword_only() -> None:
    for fn in (attachment.check_attachment, attachment.check_detach):
        for param in inspect.signature(fn).parameters.values():
            assert param.kind is inspect.Parameter.KEYWORD_ONLY
    with pytest.raises(TypeError):
        attachment.check_attachment(  # type: ignore[misc]
            "att-1",
            "item-1",
            "item_instance",
            "good-1",
            "left_hand",
            "2026-10-06T00:00:00Z",
            "0,1,0",
            "0,0,0,1",
            "1,1,1",
            "active",
            1,
            False,
            False,
            False,
            False,
        )
    with pytest.raises(TypeError):
        attachment.check_detach("att-1", "owner_detachable", False, False, False)  # type: ignore[misc]


@pytest.mark.parametrize("state", _STATES)
def test_accepted_states_stay_readable(state: str) -> None:
    seen = _attach(attachment_state=state)
    assert seen == {
        "kind": "attachment",
        "event": "attachment." + state,
        "attachment_id": "att-1",
        "parent_asset_ref": "item-1",
        "parent_class": "item_instance",
        "attached_good_id": "good-1",
        "attach_point": "left_hand",
        "attached_at": "2026-10-06T00:00:00Z",
        "local_position": "0,1,0",
        "local_rotation": "0,0,0,1",
        "local_scale": "1,1,1",
        "attachment_state": state,
        "depth": 1,
        "readable": True,
        "owner_changed": False,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "item_deleted": False,
    }


def test_depth_one_keeps_mount_and_time_apart() -> None:
    seen = _attach(attach_point="engine_socket", attached_at="t-9")
    assert attachment.MAX_ATTACHMENT_DEPTH == 1
    assert seen["depth"] == 1
    assert seen["attach_point"] == "engine_socket"
    assert seen["attached_at"] == "t-9"
    assert seen["event"] == "attachment.active"
    assert seen["stored"] is False
    assert seen["routes_sol"] is False


def test_detached_good_stays_addressable() -> None:
    seen = _attach(attachment_state="detached")
    assert seen["attachment_state"] == "detached"
    assert seen["readable"] is True
    assert seen["event"] == "attachment.detached"
    assert seen["item_deleted"] is False


def test_consumed_history_stays() -> None:
    seen = _attach(attachment_state="consumed")
    assert seen["event"] == "attachment.consumed"
    assert seen["readable"] is True
    assert seen["item_deleted"] is False
    assert seen["owner_changed"] is False


@pytest.mark.parametrize("field", _ID_FIELDS)
@pytest.mark.parametrize("blank", ["", None, 1, True])
def test_missing_ids(field: str, blank: object) -> None:
    _refuses_attach("id_missing", **{field: blank})


def test_self_attach() -> None:
    _refuses_attach("self_attach", parent_asset_ref="good-1", attached_good_id="good-1")


@pytest.mark.parametrize("parent_class", ["attached_good", "item", "", None, 1, True])
def test_bad_parent(parent_class: object) -> None:
    _refuses_attach("bad_parent", parent_class=parent_class)


@pytest.mark.parametrize("state", ["deleted", "", "ACTIVE", None, 1])
def test_bad_state(state: object) -> None:
    _refuses_attach("bad_state", attachment_state=state)


@pytest.mark.parametrize("depth", [0, 2, 3, -1, None, True, 1.0, "1"])
def test_depth_cap_on_depth(depth: object) -> None:
    _refuses_attach("depth_cap", depth=depth)


@pytest.mark.parametrize("parent_is_attached_good", [True, None, 1, "yes"])
def test_depth_cap_when_parent_is_attached_good(parent_is_attached_good: object) -> None:
    _refuses_attach("depth_cap", parent_is_attached_good=parent_is_attached_good)


@pytest.mark.parametrize("state", _STATES)
def test_destroyed_good_is_missing(state: str) -> None:
    _refuses_attach("good_missing", attachment_state=state, good_destroyed=True)


@pytest.mark.parametrize("good_destroyed", [None, 0, 1, "no", "false"])
def test_good_destroyed_must_be_bool(good_destroyed: object) -> None:
    _refuses_attach("good_missing", good_destroyed=good_destroyed)


@pytest.mark.parametrize("holds_sol", [True, None, 1, "yes"])
def test_attach_refuses_holds_sol(holds_sol: object) -> None:
    _refuses_attach("holds_sol", holds_sol=holds_sol)


@pytest.mark.parametrize("writes_balance", [True, None, 1, "yes"])
def test_attach_refuses_server_balance(writes_balance: object) -> None:
    _refuses_attach("server_balance", writes_balance=writes_balance)


def test_detach_missing_id() -> None:
    _refuses_detach("id_missing", attachment_id="")
    _refuses_detach("id_missing", attachment_id=None)


@pytest.mark.parametrize("child_active", [True, None, 1, "yes"])
def test_child_first(child_active: object) -> None:
    _refuses_detach("child_first", child_active=child_active)
    _refuses_detach(
        "child_first",
        binding_class="consumed_on_detach",
        child_active=child_active,
    )


@pytest.mark.parametrize("binding_class", _KEEP_BINDINGS)
def test_detach_leaves_good_addressable(binding_class: str) -> None:
    seen = _detach(binding_class=binding_class)
    assert seen == {
        "kind": "attachment",
        "event": "attachment.detached",
        "attachment_id": "att-1",
        "binding_class": binding_class,
        "attachment_state": "detached",
        "readable": True,
        "owner_changed": False,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "item_deleted": False,
    }


def test_consumed_on_detach_keeps_history() -> None:
    seen = _detach(binding_class="consumed_on_detach")
    assert seen["attachment_state"] == "consumed"
    assert seen["readable"] is True
    assert seen["item_deleted"] is False
    assert seen["event"] == "attachment.consumed"
    assert seen["owner_changed"] is False
    assert seen["stored"] is False
    assert seen["holds_sol"] is False
    assert seen["writes_balance"] is False
    assert seen["routes_sol"] is False


@pytest.mark.parametrize(
    "binding_class",
    ["", None, "temporary", "owner", "CONSUMED_ON_DETACH", 1, True],
)
def test_bad_binding(binding_class: object) -> None:
    _refuses_detach("bad_binding", binding_class=binding_class)


@pytest.mark.parametrize("holds_sol", [True, None, 1, "yes"])
def test_detach_refuses_holds_sol(holds_sol: object) -> None:
    _refuses_detach("holds_sol", holds_sol=holds_sol)


@pytest.mark.parametrize("writes_balance", [True, None, 1, "yes"])
def test_detach_refuses_server_balance(writes_balance: object) -> None:
    _refuses_detach("server_balance", writes_balance=writes_balance)


def test_module_does_not_import_sprawl_or_chain() -> None:
    source = (NODE / "src" / "sprawl_attachment.py").read_text(encoding="utf-8")
    assert "import sprawl_" not in source
    assert "sqlite" not in source.lower()
    assert "solana" not in source.lower()
