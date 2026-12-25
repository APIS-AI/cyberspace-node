"""Three yes answers are a normal plugin. A kernel no names the primitive."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_decision import ObservationError, check_plugin_decision


def _decision(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "plugin_id": "lamp",
        "uses_existing": True,
        "surface": "room",
        "plugin_owned_store": True,
        "inspectable_actions": True,
        "needs_kernel_persistence": False,
        "needs_kernel_enforcement": False,
        "normal_plugin": True,
    }
    payload.update(overrides)
    return payload


def test_three_yes_answers_are_a_normal_plugin() -> None:
    observed = check_plugin_decision(**_decision())
    assert observed == {
        "kind": "plugin_decision",
        "readable": True,
        "stored": False,
        "joins": False,
        "installs": False,
        "builds": False,
        "promotes": False,
        "plugin_id": "lamp",
        "surface": "room",
        "uses_existing": True,
        "plugin_owned_store": True,
        "inspectable_actions": True,
        "needs_kernel_persistence": False,
        "needs_kernel_enforcement": False,
        "normal_plugin": True,
        "kernel_proposal": False,
        "primitive": None,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


@pytest.mark.parametrize(
    "surface",
    ("room", "object", "channel", "position", "manifest", "permission", "client_view"),
)
def test_each_existing_surface_is_a_normal_plugin(surface: str) -> None:
    observed = check_plugin_decision(**_decision(surface=surface))
    assert observed["surface"] == surface
    assert observed["uses_existing"] is True
    assert observed["normal_plugin"] is True
    assert observed["kernel_proposal"] is False
    assert observed["primitive"] is None
    assert observed["builds"] is False
    assert observed["promotes"] is False


def test_a_store_no_that_needs_persistence_names_the_primitive() -> None:
    observed = check_plugin_decision(
        **_decision(
            plugin_owned_store=False,
            needs_kernel_persistence=True,
            normal_plugin=False,
            primitive="shared_index",
        )
    )
    assert observed["surface"] == "room"
    assert observed["uses_existing"] is True
    assert observed["plugin_owned_store"] is False
    assert observed["inspectable_actions"] is True
    assert observed["needs_kernel_persistence"] is True
    assert observed["needs_kernel_enforcement"] is False
    assert observed["normal_plugin"] is False
    assert observed["kernel_proposal"] is True
    assert observed["primitive"] == "shared_index"
    assert observed["promotes"] is False
    assert observed["builds"] is False
    assert observed["stored"] is False


def test_an_expression_no_that_needs_enforcement_names_the_primitive() -> None:
    observed = check_plugin_decision(
        **_decision(
            uses_existing=False,
            surface=None,
            needs_kernel_enforcement=True,
            normal_plugin=False,
            primitive="hidden_rule",
        )
    )
    assert observed["surface"] is None
    assert observed["uses_existing"] is False
    assert observed["plugin_owned_store"] is True
    assert observed["needs_kernel_persistence"] is False
    assert observed["needs_kernel_enforcement"] is True
    assert observed["normal_plugin"] is False
    assert observed["kernel_proposal"] is True
    assert observed["primitive"] == "hidden_rule"
    assert observed["promotes"] is False


def test_an_actions_no_can_need_both_kernel_reasons() -> None:
    observed = check_plugin_decision(
        **_decision(
            plugin_owned_store=False,
            inspectable_actions=False,
            needs_kernel_persistence=True,
            needs_kernel_enforcement=True,
            normal_plugin=False,
            primitive="gate",
        )
    )
    assert observed["plugin_owned_store"] is False
    assert observed["inspectable_actions"] is False
    assert observed["needs_kernel_persistence"] is True
    assert observed["needs_kernel_enforcement"] is True
    assert observed["kernel_proposal"] is True
    assert observed["primitive"] == "gate"
    assert observed["normal_plugin"] is False


@pytest.mark.parametrize("blank", ("", None))
def test_the_plugin_id_is_present(blank: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_decision(**_decision(plugin_id=blank))
    assert caught.value.code == "plugin_id_missing"


def test_a_plugin_id_is_text() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_decision(**_decision(plugin_id=1))
    assert caught.value.code == "plugin_id_missing"


@pytest.mark.parametrize("surface", ("node", "kernel", "rooms", "objects", "Room", "", None))
def test_a_yes_names_one_existing_surface(surface: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_decision(**_decision(surface=surface))
    assert caught.value.code == "bad_surface"


def test_a_surface_on_a_yes_is_text() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_decision(**_decision(surface=1))
    assert caught.value.code == "bad_surface"


def test_a_no_on_expression_does_not_name_an_existing_surface() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_decision(
            **_decision(
                uses_existing=False,
                surface="room",
                needs_kernel_enforcement=True,
                normal_plugin=False,
                primitive="hidden_rule",
            )
        )
    assert caught.value.code == "not_existing"


def test_three_yes_answers_are_not_labeled_as_something_else() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_decision(**_decision(normal_plugin=False))
    assert caught.value.code == "normal_plugin"


@pytest.mark.parametrize(
    "field",
    ("needs_kernel_persistence", "needs_kernel_enforcement"),
)
def test_a_yes_does_not_also_need_the_kernel(field: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_decision(**_decision(**{field: True}))
    assert caught.value.code == "already_a_plugin"


def test_a_normal_plugin_does_not_name_a_missing_primitive() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_decision(**_decision(primitive="shared_index"))
    assert caught.value.code == "no_primitive"


def test_a_no_without_a_kernel_reason_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_decision(
            **_decision(
                plugin_owned_store=False,
                normal_plugin=False,
                primitive="shared_index",
            )
        )
    assert caught.value.code == "reason_missing"


def test_a_kernel_no_is_not_just_a_plugin() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_decision(
            **_decision(
                plugin_owned_store=False,
                needs_kernel_persistence=True,
                normal_plugin=True,
                primitive="shared_index",
            )
        )
    assert caught.value.code == "not_just_a_plugin"


@pytest.mark.parametrize("blank", (None, ""))
def test_a_kernel_no_names_the_primitive(blank: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_decision(
            **_decision(
                plugin_owned_store=False,
                needs_kernel_persistence=True,
                normal_plugin=False,
                primitive=blank,
            )
        )
    assert caught.value.code == "primitive_missing"


def test_a_primitive_is_text() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_decision(
            **_decision(
                uses_existing=False,
                surface=None,
                needs_kernel_enforcement=True,
                normal_plugin=False,
                primitive=1,
            )
        )
    assert caught.value.code == "primitive_missing"


@pytest.mark.parametrize(
    "surface",
    ("room", "object", "channel", "position", "manifest", "permission", "client_view"),
)
def test_the_missing_primitive_is_not_an_existing_surface(surface: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_decision(
            **_decision(
                uses_existing=False,
                surface=None,
                needs_kernel_enforcement=True,
                normal_plugin=False,
                primitive=surface,
            )
        )
    assert caught.value.code == "existing_surface"


@pytest.mark.parametrize("name", ("plugin", "just_a_plugin", "just a plugin"))
def test_the_missing_primitive_is_not_called_a_plugin(name: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_decision(
            **_decision(
                plugin_owned_store=False,
                needs_kernel_persistence=True,
                normal_plugin=False,
                primitive=name,
            )
        )
    assert caught.value.code == "not_just_a_plugin"


def test_a_store_that_is_already_owned_is_not_new_persistence() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_decision(
            **_decision(
                inspectable_actions=False,
                needs_kernel_persistence=True,
                normal_plugin=False,
                primitive="shared_index",
            )
        )
    assert caught.value.code == "store_already_owned"


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("builds", "does_not_build"),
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
        check_plugin_decision(**_decision(**{field: True}))
    assert caught.value.code == code


@pytest.mark.parametrize(
    "field",
    (
        "uses_existing",
        "plugin_owned_store",
        "inspectable_actions",
        "needs_kernel_persistence",
        "needs_kernel_enforcement",
        "normal_plugin",
        "builds",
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
        check_plugin_decision(**_decision(**{field: claim}))
    assert caught.value.code == field
