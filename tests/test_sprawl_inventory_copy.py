"""A copy needs the copy permission. A drag only changes the folder."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_inventory_copy import ObservationError, check_inventory_copy


def _place(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "action": "copy",
        "entry_id": "entry-1",
        "folder": "notes",
        "destination_folder": "notes",
        "result_entry_id": "entry-2",
        "content_hash": "hash-blank",
        "result_hash": "hash-blank",
        "permissions": ["copy"],
    }
    payload.update(overrides)
    return check_inventory_copy(**payload)


def test_a_copy_is_a_new_row_on_the_same_hash() -> None:
    result = _place()
    assert result["kind"] == "inventory_copy"
    assert result["action"] == "copy"
    assert result["needs_copy"] is True
    assert result["result_entry_id"] == "entry-2"
    assert result["content_hash"] == "hash-blank"
    assert result["stored"] is False
    assert result["permissions"] == ["copy"]


def test_a_drag_changes_the_folder_without_copy_permission() -> None:
    result = _place(
        action="drag",
        destination_folder="archive",
        result_entry_id="entry-1",
        permissions=[],
    )
    assert result["action"] == "drag"
    assert result["needs_copy"] is False
    assert result["folder"] == "notes"
    assert result["destination_folder"] == "archive"
    assert result["result_entry_id"] == "entry-1"
    assert result["permissions"] == []


def test_a_copy_without_permission_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _place(permissions=[])
    assert caught.value.code == "copy_permission"


def test_a_copy_that_reuses_the_row_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _place(result_entry_id="entry-1")
    assert caught.value.code == "own_row"


def test_a_drag_that_mints_a_row_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _place(action="drag", destination_folder="archive", result_entry_id="entry-2")
    assert caught.value.code == "same_entry"


def test_a_drag_that_stays_in_the_folder_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _place(action="drag", result_entry_id="entry-1")
    assert caught.value.code == "folder_changes"


@pytest.mark.parametrize("action", ["copy", "drag"])
def test_a_different_hash_is_refused(action: str) -> None:
    overrides: dict[str, object] = {"action": action, "result_hash": "hash-other"}
    if action == "drag":
        overrides["destination_folder"] = "archive"
        overrides["result_entry_id"] = "entry-1"
    with pytest.raises(ObservationError) as caught:
        _place(**overrides)
    assert caught.value.code == "same_hash"


@pytest.mark.parametrize("folder_field", ["folder", "destination_folder"])
def test_the_skeleton_folder_is_refused(folder_field: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _place(**{folder_field: "object"})
    assert caught.value.code == "skeleton_holds_no_items"


def test_an_unknown_action_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _place(action="clone")
    assert caught.value.code == "bad_action"


@pytest.mark.parametrize("permissions", [None, "copy", [""], ["copy", "copy"]])
def test_bad_permissions_are_refused(permissions: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _place(permissions=permissions)
    assert caught.value.code == "bad_permissions"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _place(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _place(**{flag: True})
    assert caught.value.code == flag
