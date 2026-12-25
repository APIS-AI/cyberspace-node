"""A plugin is a sandboxed package on an engine surface. This check does not install it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_definition import ObservationError, check_plugin_definition


def _plugin(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "plugin_id": "lamp",
        "self_contained": True,
        "sandboxed": True,
        "replaceable": True,
        "uses_engine_surface": True,
        "extends_world": True,
    }
    payload.update(overrides)
    return payload


def test_a_plugin_extends_the_world_through_an_engine_surface() -> None:
    observed = check_plugin_definition(**_plugin())
    assert observed == {
        "kind": "plugin_definition",
        "readable": True,
        "stored": False,
        "joins": False,
        "installs": False,
        "plugin_id": "lamp",
        "self_contained": True,
        "sandboxed": True,
        "replaceable": True,
        "uses_engine_surface": True,
        "extends_world": True,
        "mutates_kernel": False,
        "proposes_primitive": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


@pytest.mark.parametrize("blank", ("", None))
def test_the_plugin_id_is_present(blank: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_definition(**_plugin(plugin_id=blank))
    assert caught.value.code == "plugin_id_missing"


def test_a_plugin_id_is_text() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_definition(**_plugin(plugin_id=1))
    assert caught.value.code == "plugin_id_missing"


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("self_contained", "not_self_contained"),
        ("sandboxed", "not_sandboxed"),
        ("replaceable", "not_replaceable"),
        ("uses_engine_surface", "not_a_plugin"),
        ("extends_world", "does_not_extend"),
    ),
)
def test_the_definition_holds(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_definition(**_plugin(**{field: False}))
    assert caught.value.code == code


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("mutates_kernel", "mutates_kernel"),
        ("proposes_primitive", "names_a_primitive"),
        ("joins", "does_not_join"),
        ("installs", "does_not_install"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_the_check_does_not_act(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_definition(**_plugin(**{field: True}))
    assert caught.value.code == code


@pytest.mark.parametrize(
    "field",
    (
        "self_contained",
        "sandboxed",
        "replaceable",
        "uses_engine_surface",
        "extends_world",
        "mutates_kernel",
        "proposes_primitive",
        "joins",
        "installs",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    ),
)
@pytest.mark.parametrize("claim", (None, 1, "true"))
def test_a_claim_is_a_bool(field: str, claim: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_definition(**_plugin(**{field: claim}))
    assert caught.value.code == field
