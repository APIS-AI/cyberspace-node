"""A normal plugin may take one allowed act. This check does not perform it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_may import ObservationError, check_plugin_may


def _act(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "plugin_id": "lamp",
        "act": "manifest",
    }
    payload.update(overrides)
    return payload


def test_a_plugin_may_declare_a_manifest() -> None:
    observed = check_plugin_may(**_act())
    assert observed == {
        "kind": "plugin_may",
        "readable": True,
        "stored": False,
        "joins": False,
        "installs": False,
        "performs": False,
        "plugin_id": "lamp",
        "act": "manifest",
        "replaces_class": False,
        "destroys_instances": False,
        "gets_balance": False,
        "pays": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


@pytest.mark.parametrize(
    "act",
    (
        "object_kind",
        "item_class",
        "item_addition",
        "control_surface",
        "room",
        "object",
        "channel",
        "position",
        "relay",
        "render",
        "client_command",
        "client_view",
        "subscribe",
        "local_data",
    ),
)
def test_each_allowed_act_is_one_reading(act: str) -> None:
    observed = check_plugin_may(**_act(act=act))
    assert observed["act"] == act
    assert observed["performs"] is False
    assert observed["replaces_class"] is False
    assert observed["destroys_instances"] is False
    assert observed["gets_balance"] is False
    assert observed["pays"] is False


@pytest.mark.parametrize("blank", ("", None))
def test_the_plugin_id_is_present(blank: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_may(**_act(plugin_id=blank))
    assert caught.value.code == "plugin_id_missing"


def test_a_plugin_id_is_text() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_may(**_act(plugin_id=1))
    assert caught.value.code == "plugin_id_missing"


@pytest.mark.parametrize("act", ("kernel_edit", "schema", "balance_write", ""))
def test_an_unknown_act_is_refused(act: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_may(**_act(act=act))
    assert caught.value.code == "bad_act"


def test_an_act_is_text() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_may(**_act(act=None))
    assert caught.value.code == "bad_act"


@pytest.mark.parametrize(
    ("act", "code"),
    (
        ("balance", "gets_balance"),
        ("service_token", "not_a_balance"),
        ("sol_payment", "fee_program"),
        ("payment", "fee_program"),
        ("core_table", "core_table"),
        ("custom_route", "custom_route"),
        ("private_transport", "private_transport"),
        ("kernel", "mutates_kernel"),
    ),
)
def test_a_refused_act_is_named(act: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_may(**_act(act=act))
    assert caught.value.code == code


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("replaces_class", "replaces_class"),
        ("destroys_instances", "destroys_instances"),
        ("gets_balance", "gets_balance"),
        ("pays", "fee_program"),
        ("performs", "does_not_perform"),
        ("joins", "does_not_join"),
        ("installs", "does_not_install"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_the_check_does_not_act(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_may(**_act(**{field: True}))
    assert caught.value.code == code


@pytest.mark.parametrize("act", ("item_class", "item_addition"))
def test_an_item_act_does_not_replace_or_destroy(act: str) -> None:
    observed = check_plugin_may(**_act(act=act))
    assert observed["replaces_class"] is False
    assert observed["destroys_instances"] is False
    assert observed["gets_balance"] is False


@pytest.mark.parametrize(
    "field",
    (
        "replaces_class",
        "destroys_instances",
        "gets_balance",
        "pays",
        "performs",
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
        check_plugin_may(**_act(**{field: claim}))
    assert caught.value.code == field
