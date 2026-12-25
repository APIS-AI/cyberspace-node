"""Off stops create and edit. The same plugin turning on restores both."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_inventory_type_gate import ObservationError, check_inventory_type_gate


def _gate(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "plugin_id": "plugin-document",
        "definition_id": "def-document",
        "owner_plugin_id": "plugin-document",
        "installed": True,
        "enabled": True,
        "entries_stay": True,
        "bytes_readable": True,
        "copy_stays": True,
        "move_stays": True,
        "create": True,
        "edit": True,
    }
    payload.update(overrides)
    return check_inventory_type_gate(**payload)


def _off(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "installed": True,
        "enabled": False,
        "create": False,
        "edit": False,
    }
    payload.update(overrides)
    return _gate(**payload)


def test_on_restores_create_and_edit() -> None:
    result = _gate()
    assert result["kind"] == "inventory_type_gate"
    assert result["installed"] is True
    assert result["enabled"] is True
    assert result["create"] is True
    assert result["edit"] is True
    assert result["entries_stay"] is True
    assert result["bytes_readable"] is True
    assert result["copy_stays"] is True
    assert result["move_stays"] is True
    assert result["stored"] is False
    assert result["plugin_id"] == "plugin-document"
    assert result["definition_id"] == "def-document"


def test_installed_alone_does_not_turn_the_plugin_on() -> None:
    result = _off()
    assert result["installed"] is True
    assert result["enabled"] is False
    assert result["create"] is False
    assert result["edit"] is False
    assert result["entries_stay"] is True
    assert result["bytes_readable"] is True


def test_removed_keeps_the_rows_and_stops_create() -> None:
    result = _off(installed=False)
    assert result["installed"] is False
    assert result["enabled"] is False
    assert result["create"] is False
    assert result["copy_stays"] is True
    assert result["move_stays"] is True


@pytest.mark.parametrize("flag", ["create", "edit"])
def test_create_or_edit_while_off_is_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _off(**{flag: True})
    assert caught.value.code == "plugin_off"


def test_on_without_create_is_not_restored() -> None:
    with pytest.raises(ObservationError) as caught:
        _gate(create=False)
    assert caught.value.code == "not_restored"


def test_enabled_without_install_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _gate(installed=False, create=False, edit=False)
    assert caught.value.code == "not_installed"


def test_a_different_plugin_does_not_take_the_definition() -> None:
    with pytest.raises(ObservationError) as caught:
        _gate(plugin_id="plugin-other")
    assert caught.value.code == "different_plugin"


@pytest.mark.parametrize(
    ("flag", "code"),
    [
        ("entries_stay", "entries_stay"),
        ("bytes_readable", "bytes_stay"),
        ("copy_stays", "copy_stays"),
        ("move_stays", "move_stays"),
    ],
)
def test_dropping_what_already_exists_is_refused(flag: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _off(**{flag: False})
    assert caught.value.code == code


@pytest.mark.parametrize(
    "overrides",
    [
        {"plugin_id": ""},
        {"definition_id": None},
        {"owner_plugin_id": ""},
    ],
)
def test_a_missing_id_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _gate(**overrides)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol", "joins"])
def test_money_and_join_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _gate(**{flag: True})
    expected = "does_not_join" if flag == "joins" else flag
    assert caught.value.code == expected
