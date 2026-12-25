"""Create points two entries at one template hash. A caller body is refused."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_inventory_stamp import ObservationError, check_inventory_stamp


def _stamp(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "plugin_id": "plugin-document",
        "definition_id": "def-document",
        "folder": "notes",
        "entry_id": "entry-1",
        "second_entry_id": "entry-2",
        "content_hash": "hash-blank",
        "second_hash": "hash-blank",
        "plugin_on": True,
    }
    payload.update(overrides)
    return check_inventory_stamp(**payload)


def test_two_entries_share_the_template_hash() -> None:
    result = _stamp()
    assert result == {
        "kind": "inventory_stamp",
        "readable": True,
        "stored": False,
        "joins": False,
        "plugin_on": True,
        "caller_body": False,
        "bytes_once": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "plugin_id": "plugin-document",
        "definition_id": "def-document",
        "folder": "notes",
        "entry_id": "entry-1",
        "second_entry_id": "entry-2",
        "content_hash": "hash-blank",
    }


def test_a_plugin_that_is_off_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _stamp(plugin_on=False)
    assert caught.value.code == "plugin_off"


def test_a_caller_body_is_not_the_template() -> None:
    with pytest.raises(ObservationError) as caught:
        _stamp(caller_body=True)
    assert caught.value.code == "not_the_template"


def test_one_row_cannot_be_both_entries() -> None:
    with pytest.raises(ObservationError) as caught:
        _stamp(second_entry_id="entry-1")
    assert caught.value.code == "own_row"


def test_a_second_hash_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _stamp(second_hash="hash-other")
    assert caught.value.code == "same_hash"


def test_the_skeleton_folder_holds_no_items() -> None:
    with pytest.raises(ObservationError) as caught:
        _stamp(folder="object")
    assert caught.value.code == "skeleton_holds_no_items"


@pytest.mark.parametrize(
    "overrides",
    [
        {"plugin_id": ""},
        {"definition_id": None},
        {"folder": ""},
        {"entry_id": ""},
        {"content_hash": None},
    ],
)
def test_a_missing_id_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _stamp(**overrides)
    assert caught.value.code == "id_missing"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _stamp(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _stamp(**{flag: True})
    assert caught.value.code == flag
