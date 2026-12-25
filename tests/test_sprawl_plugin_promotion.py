"""A useful primitive is a generic surface. This check does not promote it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_promotion import ObservationError, check_plugin_promotion


def _idea(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "plugin_id": "lamp",
        "need": "persistence",
        "primitive": "shared_clock",
        "described": True,
        "generally_useful": True,
        "generic_surface": True,
        "plugins_may_use": True,
    }
    payload.update(overrides)
    return payload


def test_a_useful_primitive_is_a_generic_surface() -> None:
    observed = check_plugin_promotion(**_idea())
    assert observed == {
        "kind": "plugin_promotion",
        "readable": True,
        "stored": False,
        "joins": False,
        "installs": False,
        "promotes": False,
        "plugin_id": "lamp",
        "need": "persistence",
        "primitive": "shared_clock",
        "described": True,
        "generally_useful": True,
        "generic_surface": True,
        "plugins_may_use": True,
        "disguise": False,
        "hardcoded": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


@pytest.mark.parametrize("need", ("enforcement", "transport"))
def test_enforcement_and_transport_follow_the_same_workflow(need: str) -> None:
    observed = check_plugin_promotion(**_idea(need=need))
    assert observed["need"] == need
    assert observed["generic_surface"] is True
    assert observed["plugins_may_use"] is True
    assert observed["promotes"] is False


def test_a_primitive_that_is_not_useful_is_not_promoted() -> None:
    observed = check_plugin_promotion(
        **_idea(generally_useful=False, generic_surface=False, plugins_may_use=False)
    )
    assert observed["generally_useful"] is False
    assert observed["generic_surface"] is False
    assert observed["plugins_may_use"] is False
    assert observed["described"] is True
    assert observed["promotes"] is False


@pytest.mark.parametrize("blank", ("", None))
def test_the_plugin_id_is_present(blank: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_promotion(**_idea(plugin_id=blank))
    assert caught.value.code == "plugin_id_missing"


def test_a_plugin_id_is_text() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_promotion(**_idea(plugin_id=1))
    assert caught.value.code == "plugin_id_missing"


@pytest.mark.parametrize("need", ("schema", "rendering", "plugin", "balance", ""))
def test_the_need_is_persistence_enforcement_or_transport(need: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_promotion(**_idea(need=need))
    assert caught.value.code == "bad_need"


def test_a_need_is_text() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_promotion(**_idea(need=None))
    assert caught.value.code == "bad_need"


@pytest.mark.parametrize("blank", ("", None))
def test_the_primitive_is_described(blank: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_promotion(**_idea(primitive=blank))
    assert caught.value.code == "primitive_missing"


def test_a_primitive_is_text() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_promotion(**_idea(primitive=1))
    assert caught.value.code == "primitive_missing"


@pytest.mark.parametrize(
    "surface",
    ("room", "object", "channel", "position", "manifest", "permission", "client_view"),
)
def test_an_existing_surface_is_not_a_new_primitive(surface: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_promotion(**_idea(primitive=surface))
    assert caught.value.code == "existing_surface"


@pytest.mark.parametrize("name", ("plugin", "just_a_plugin", "just a plugin"))
def test_the_primitive_is_not_named_a_plugin(name: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_promotion(**_idea(primitive=name))
    assert caught.value.code == "not_just_a_plugin"


def test_the_primitive_is_described_before_it_is_judged() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_promotion(**_idea(described=False))
    assert caught.value.code == "not_described"


def test_a_useful_primitive_is_generic() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_promotion(**_idea(generic_surface=False))
    assert caught.value.code == "not_generic"


def test_plugins_may_use_a_useful_surface() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_promotion(**_idea(plugins_may_use=False))
    assert caught.value.code == "not_usable"


def test_a_primitive_that_is_not_useful_is_not_a_surface() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_promotion(
            **_idea(generally_useful=False, generic_surface=True, plugins_may_use=False)
        )
    assert caught.value.code == "not_useful"


def test_a_primitive_that_is_not_useful_is_not_handed_to_plugins() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_promotion(
            **_idea(generally_useful=False, generic_surface=False, plugins_may_use=True)
        )
    assert caught.value.code == "not_useful"


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("disguise", "disguise"),
        ("hardcoded", "hardcoded"),
        ("promotes", "does_not_promote"),
        ("joins", "does_not_join"),
        ("installs", "does_not_install"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_the_check_does_not_act(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_promotion(**_idea(**{field: True}))
    assert caught.value.code == code


@pytest.mark.parametrize(
    "field",
    (
        "described",
        "generally_useful",
        "generic_surface",
        "plugins_may_use",
        "disguise",
        "hardcoded",
        "promotes",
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
        check_plugin_promotion(**_idea(**{field: claim}))
    assert caught.value.code == field
