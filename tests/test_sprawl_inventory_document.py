"""Document is the first inventory type. The package stays unbuilt."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_inventory_document import ObservationError, check_inventory_document

_PACKAGE = "client/plugins/packages/document"


def _document(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "plugin_id": "plugin-document",
        "definition_id": "def-document",
        "package_path": _PACKAGE,
        "template_text": "",
        "editor": "text",
        "installed": True,
        "enabled": False,
    }
    payload.update(overrides)
    return check_inventory_document(**payload)


def test_the_package_alone_does_not_enable_the_type() -> None:
    result = _document()
    assert result == {
        "kind": "inventory_document",
        "readable": True,
        "stored": False,
        "joins": False,
        "built": False,
        "installed": True,
        "enabled": False,
        "template_text": "",
        "editor": "text",
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "plugin_id": "plugin-document",
        "definition_id": "def-document",
        "package_path": _PACKAGE,
    }


def test_turning_it_on_is_a_separate_step_and_still_unbuilt() -> None:
    result = _document(enabled=True)
    assert result["installed"] is True
    assert result["enabled"] is True
    assert result["built"] is False
    assert result["template_text"] == ""
    assert result["editor"] == "text"


def test_creating_the_package_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _document(creates_package=True)
    assert caught.value.code == "unbuilt"


def test_a_different_package_path_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _document(package_path="client/plugins/packages/other")
    assert caught.value.code == "package_path"


def test_a_template_with_text_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _document(template_text="hello")
    assert caught.value.code == "blank_template"


def test_a_second_editor_field_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _document(editor="text+canvas")
    assert caught.value.code == "one_field"


def test_enabled_without_the_package_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _document(installed=False, enabled=True)
    assert caught.value.code == "not_installed"


@pytest.mark.parametrize(
    "overrides",
    [
        {"plugin_id": ""},
        {"definition_id": None},
    ],
)
def test_a_missing_id_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _document(**overrides)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol", "joins"])
def test_money_and_join_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _document(**{flag: True})
    expected = "does_not_join" if flag == "joins" else flag
    assert caught.value.code == expected
