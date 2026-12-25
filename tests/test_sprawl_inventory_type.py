"""Each inventory type is one plugin. The core does not ship it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_inventory_type import ObservationError, check_inventory_type


def _type(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "plugin_id": "plugin-document",
        "definition_id": "def-document",
        "label": "document",
    }
    payload.update(overrides)
    return check_inventory_type(**payload)


def test_a_type_is_one_unbuilt_plugin() -> None:
    result = _type()
    assert result == {
        "kind": "inventory_type",
        "readable": True,
        "stored": False,
        "joins": False,
        "built": False,
        "handles": False,
        "core_template": False,
        "core_handler": False,
        "template_in_list": False,
        "reject_unknown": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "plugin_id": "plugin-document",
        "definition_id": "def-document",
        "label": "document",
    }


@pytest.mark.parametrize("label", ["material", "container", "plane", "unknown-kind"])
def test_a_label_stays_a_plugin_and_is_not_rejected(label: str) -> None:
    result = _type(label=label, plugin_id=f"plugin-{label}")
    assert result["label"] == label
    assert result["built"] is False
    assert result["core_handler"] is False
    assert result["reject_unknown"] is False


@pytest.mark.parametrize(
    ("flag", "code"),
    [
        ("core_template", "core_ships_no_template"),
        ("core_handler", "not_in_core"),
        ("built", "unbuilt"),
        ("handles", "does_not_handle"),
        ("template_in_list", "template_stays_out"),
        ("reject_unknown", "unknown_stays"),
        ("joins", "does_not_join"),
    ],
)
def test_core_and_build_claims_are_refused(flag: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _type(**{flag: True})
    assert caught.value.code == code


@pytest.mark.parametrize(
    "overrides",
    [
        {"plugin_id": ""},
        {"definition_id": None},
        {"label": ""},
    ],
)
def test_a_missing_id_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _type(**overrides)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _type(**{flag: True})
    assert caught.value.code == flag
