"""A plugin surface is machine-readable first. This check does not scrape."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_agent_first import ObservationError, check_plugin_agent_first


def _surface(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "plugin_id": "lamp",
        "machine_readable": True,
        "schemas_inspectable": True,
        "permissions_explicit": True,
        "parameter_types_explicit": True,
        "visibility_explicit": True,
        "availability_explicit": True,
        "human_ui": "derived",
    }
    payload.update(overrides)
    return payload


def test_a_derived_ui_stays_behind_the_schema() -> None:
    observed = check_plugin_agent_first(**_surface())
    assert observed == {
        "kind": "plugin_agent_first",
        "readable": True,
        "stored": False,
        "joins": False,
        "installs": False,
        "grants": False,
        "plugin_id": "lamp",
        "machine_readable": True,
        "schemas_inspectable": True,
        "permissions_explicit": True,
        "parameter_types_explicit": True,
        "visibility_explicit": True,
        "availability_explicit": True,
        "human_ui": "derived",
        "scrapes_html": False,
        "hidden_verb": False,
        "ui_first": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def test_a_surface_may_have_no_human_ui() -> None:
    observed = check_plugin_agent_first(**_surface(human_ui="none"))
    assert observed["human_ui"] == "none"
    assert observed["machine_readable"] is True
    assert observed["grants"] is False


@pytest.mark.parametrize("blank", ("", None))
def test_the_plugin_id_is_present(blank: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_agent_first(**_surface(plugin_id=blank))
    assert caught.value.code == "plugin_id_missing"


def test_a_plugin_id_is_text() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_agent_first(**_surface(plugin_id=1))
    assert caught.value.code == "plugin_id_missing"


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("machine_readable", "not_machine_readable"),
        ("schemas_inspectable", "schemas_hidden"),
        ("permissions_explicit", "permissions_hidden"),
        ("parameter_types_explicit", "types_hidden"),
        ("visibility_explicit", "visibility_hidden"),
        ("availability_explicit", "availability_hidden"),
    ),
)
def test_the_surface_stays_explicit(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_agent_first(**_surface(**{field: False}))
    assert caught.value.code == code


@pytest.mark.parametrize("ui", ("browser", "client", "page", ""))
def test_the_ui_is_derived_or_absent(ui: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_agent_first(**_surface(human_ui=ui))
    assert caught.value.code == "bad_ui"


def test_a_ui_is_text() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_agent_first(**_surface(human_ui=None))
    assert caught.value.code == "bad_ui"


@pytest.mark.parametrize("ui", ("html", "scrape"))
def test_an_agent_is_not_sent_to_scrape_html(ui: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_agent_first(**_surface(human_ui=ui))
    assert caught.value.code == "scrapes_html"


def test_a_hidden_verb_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_agent_first(**_surface(human_ui="hidden"))
    assert caught.value.code == "hidden_verb"


def test_the_ui_is_not_the_source() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_agent_first(**_surface(human_ui="source"))
    assert caught.value.code == "ui_first"


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("scrapes_html", "scrapes_html"),
        ("hidden_verb", "hidden_verb"),
        ("ui_first", "ui_first"),
        ("grants", "does_not_grant"),
        ("joins", "does_not_join"),
        ("installs", "does_not_install"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_the_check_does_not_act(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_agent_first(**_surface(**{field: True}))
    assert caught.value.code == code


@pytest.mark.parametrize(
    "field",
    (
        "machine_readable",
        "schemas_inspectable",
        "permissions_explicit",
        "parameter_types_explicit",
        "visibility_explicit",
        "availability_explicit",
        "scrapes_html",
        "hidden_verb",
        "ui_first",
        "grants",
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
        check_plugin_agent_first(**_surface(**{field: claim}))
    assert caught.value.code == field
