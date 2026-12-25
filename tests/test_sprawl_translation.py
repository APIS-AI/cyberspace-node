"""Language translation is a plugin. A small AI model may be that plugin."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_translation import ObservationError, check_translation

_BACKEND = ("ads", "listings", "markets", "contracts", "identity", "logins")


def _reading(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "harbor",
        "user_id": "mina",
        "handler": "plugin",
        "scope": "self",
        "small_ai_model": True,
        "improves_with_technology": True,
        "public_may_replace": True,
        "stays_in_base": False,
        "rewrites_speech": False,
        "opens_unreadable": False,
        "takes_ownership": False,
        "runs_model": False,
        "translates": False,
        "between_base_models": False,
        "dictates_movement": False,
    }
    payload.update(overrides)
    return payload


def test_a_small_model_may_translate_for_the_user() -> None:
    observed = check_translation(**_reading())
    assert observed["kind"] == "translation"
    assert observed["place"] == "plugin"
    assert observed["handler"] == "plugin"
    assert observed["scope"] == "self"
    assert observed["for_self"] is True
    assert observed["covers_connected"] is False
    assert observed["small_ai_model"] is True
    assert observed["improves_with_technology"] is True
    assert observed["public_may_replace"] is True
    assert observed["stays_in_base"] is False
    assert observed["rewrites_speech"] is False
    assert observed["opens_unreadable"] is False
    assert observed["takes_ownership"] is False
    assert observed["runs_model"] is False
    assert observed["translates"] is False
    assert observed["between_base_models"] is False
    assert observed["stored"] is False
    assert observed["installs"] is False


def test_a_node_plugin_may_offer_translation() -> None:
    observed = check_translation(**_reading(scope="node"))
    assert observed["scope"] == "node"
    assert observed["covers_connected"] is True
    assert observed["for_self"] is False
    assert observed["small_ai_model"] is True
    assert observed["place"] == "plugin"


def test_the_model_does_not_have_to_be_chosen() -> None:
    observed = check_translation(**_reading(small_ai_model=False))
    assert observed["small_ai_model"] is False
    assert observed["place"] == "plugin"
    assert observed["public_may_replace"] is True
    assert observed["translates"] is False


@pytest.mark.parametrize("handler", _BACKEND)
def test_a_backend_function_is_not_the_translator(handler: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_translation(**_reading(handler=handler))
    assert caught.value.code == "backend_stays"


@pytest.mark.parametrize("handler", ("base", "protocol", "node", "model", "translation"))
def test_the_handler_is_a_plugin(handler: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_translation(**_reading(handler=handler))
    assert caught.value.code == "plugin_handles_it"


def test_translation_is_not_base_code() -> None:
    with pytest.raises(ObservationError) as caught:
        check_translation(**_reading(stays_in_base=True))
    assert caught.value.code == "not_base"


def test_a_surface_that_does_not_improve_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_translation(
            **_reading(improves_with_technology=False, public_may_replace=False)
        )
    assert caught.value.code == "does_not_improve"


def test_the_public_may_replace_what_improves() -> None:
    with pytest.raises(ObservationError) as caught:
        check_translation(**_reading(public_may_replace=False))
    assert caught.value.code == "public_replaces"


def test_a_replacement_claim_on_a_fixed_surface_is_still_not_this() -> None:
    with pytest.raises(ObservationError) as caught:
        check_translation(
            **_reading(improves_with_technology=False, public_may_replace=True)
        )
    assert caught.value.code == "does_not_improve"


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("rewrites_speech", "speech_stays"),
        ("opens_unreadable", "privacy"),
        ("takes_ownership", "ownership"),
        ("runs_model", "does_not_run"),
        ("translates", "does_not_translate"),
        ("between_base_models", "not_base_models"),
        ("dictates_movement", "does_not_dictate"),
    ),
)
def test_the_speech_stays_with_the_speaker(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_translation(**_reading(**{field: True}))
    assert caught.value.code == code


@pytest.mark.parametrize("scope", ("", "room", "base", "plugin", None, 6))
def test_a_scope_names_the_user_or_the_node(scope: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_translation(**_reading(scope=scope))
    assert caught.value.code == "bad_scope"


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("node_id", "node_id_missing"),
        ("user_id", "user_id_missing"),
        ("handler", "handler_missing"),
    ),
)
@pytest.mark.parametrize("value", ("", None, 6))
def test_an_id_is_required(field: str, code: str, value: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_translation(**_reading(**{field: value}))
    assert caught.value.code == code


@pytest.mark.parametrize(
    "field",
    (
        "small_ai_model",
        "improves_with_technology",
        "public_may_replace",
        "stays_in_base",
        "rewrites_speech",
        "opens_unreadable",
        "takes_ownership",
        "runs_model",
        "translates",
        "between_base_models",
        "dictates_movement",
    ),
)
def test_a_claim_has_to_be_a_bool(field: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_translation(**_reading(**{field: "yes"}))
    assert caught.value.code == field


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("joins", "does_not_join"),
        ("installs", "does_not_install"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
@pytest.mark.parametrize("scope", ("self", "node"))
def test_money_join_and_install_are_refused(field: str, code: str, scope: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_translation(**_reading(scope=scope, **{field: True}))
    assert caught.value.code == code
