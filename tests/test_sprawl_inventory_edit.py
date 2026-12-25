"""The same hash leaves the pointer. A new hash moves only that entry."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_inventory_edit import ObservationError, check_inventory_edit


def _edit(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "plugin_id": "plugin-document",
        "entry_id": "entry-1",
        "other_entry_id": "entry-2",
        "prior_hash": "hash-blank",
        "next_hash": "hash-blank",
        "other_hash": "hash-blank",
        "pointer_moved": False,
        "new_body": False,
        "plugin_on": True,
    }
    payload.update(overrides)
    return check_inventory_edit(**payload)


def test_the_same_hash_leaves_the_pointer() -> None:
    result = _edit()
    assert result["pointer_moved"] is False
    assert result["new_body"] is False
    assert result["prior_hash"] == "hash-blank"
    assert result["next_hash"] == "hash-blank"
    assert result["other_hash"] == "hash-blank"
    assert result["stored"] is False
    assert result["plugin_on"] is True


def test_a_new_hash_moves_only_that_entry() -> None:
    result = _edit(next_hash="hash-edited", pointer_moved=True, new_body=True)
    assert result["pointer_moved"] is True
    assert result["new_body"] is True
    assert result["next_hash"] == "hash-edited"
    assert result["other_hash"] == "hash-blank"
    assert result["other_entry_id"] == "entry-2"


def test_moving_the_pointer_on_the_same_hash_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _edit(pointer_moved=True)
    assert caught.value.code == "pointer_stays"


def test_a_new_body_on_the_same_hash_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _edit(new_body=True)
    assert caught.value.code == "no_new_body"


def test_a_new_hash_that_leaves_the_pointer_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _edit(next_hash="hash-edited", pointer_moved=False, new_body=True)
    assert caught.value.code == "entry_moves"


def test_a_new_hash_without_a_new_body_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _edit(next_hash="hash-edited", pointer_moved=True, new_body=False)
    assert caught.value.code == "new_body"


def test_moving_the_other_copy_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _edit(other_hash="hash-edited")
    assert caught.value.code == "others_keep_the_hash"


def test_the_other_copy_cannot_be_the_same_row() -> None:
    with pytest.raises(ObservationError) as caught:
        _edit(other_entry_id="entry-1")
    assert caught.value.code == "other_copy"


def test_an_edit_while_the_plugin_is_off_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _edit(plugin_on=False)
    assert caught.value.code == "plugin_off"


@pytest.mark.parametrize(
    "overrides",
    [
        {"plugin_id": ""},
        {"entry_id": None},
        {"prior_hash": ""},
    ],
)
def test_a_missing_id_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _edit(**overrides)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol", "joins"])
def test_money_and_join_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _edit(**{flag: True})
    expected = "does_not_join" if flag == "joins" else flag
    assert caught.value.code == expected
