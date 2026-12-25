"""The reply is the header. The body and the skeleton stay empty of it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_inventory_header import ObservationError, check_inventory_header


def _header(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "entry_id": "entry-1",
        "folder": "notes",
        "name": "blank",
        "permissions": ["copy"],
        "definition_id": "def-document",
        "plugin_id": "plugin-document",
        "content_hash": "hash-blank",
        "skeleton_folder": "object",
        "skeleton_count": 0,
        "personal_folder": "notes",
    }
    payload.update(overrides)
    return check_inventory_header(**payload)


def test_the_reply_is_the_header() -> None:
    result = _header()
    assert result == {
        "kind": "inventory_header",
        "readable": True,
        "stored": False,
        "joins": False,
        "includes_body": False,
        "personal_in_skeleton": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "entry_id": "entry-1",
        "folder": "notes",
        "name": "blank",
        "permissions": ["copy"],
        "definition_id": "def-document",
        "plugin_id": "plugin-document",
        "content_hash": "hash-blank",
        "skeleton_folder": "object",
        "skeleton_count": 0,
        "personal_folder": "notes",
    }


def test_an_entry_with_no_permissions_is_still_a_header() -> None:
    result = _header(permissions=[])
    assert result["permissions"] == []
    assert result["includes_body"] is False


def test_a_body_in_the_reply_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _header(includes_body=True)
    assert caught.value.code == "body_stays_out"


def test_a_renamed_skeleton_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _header(skeleton_folder="items")
    assert caught.value.code == "skeleton_folder"


@pytest.mark.parametrize("count", [1, -1, None])
def test_items_in_the_skeleton_are_refused(count: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _header(skeleton_count=count)
    assert caught.value.code == "empty_skeleton"


def test_an_entry_in_the_skeleton_folder_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _header(folder="object")
    assert caught.value.code == "skeleton_holds_no_items"


@pytest.mark.parametrize(
    "overrides",
    [
        {"personal_in_skeleton": True},
        {"personal_folder": "object"},
    ],
)
def test_a_personal_folder_is_not_the_skeleton(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _header(**overrides)
    assert caught.value.code == "not_in_the_skeleton"


@pytest.mark.parametrize("permissions", [None, "copy", ["copy", "copy"]])
def test_bad_permissions_are_refused(permissions: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _header(permissions=permissions)
    assert caught.value.code == "bad_permissions"


@pytest.mark.parametrize(
    "overrides",
    [
        {"entry_id": ""},
        {"name": None},
        {"plugin_id": ""},
        {"content_hash": ""},
    ],
)
def test_a_missing_id_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _header(**overrides)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol", "joins"])
def test_money_and_join_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _header(**{flag: True})
    expected = "does_not_join" if flag == "joins" else flag
    assert caught.value.code == expected
