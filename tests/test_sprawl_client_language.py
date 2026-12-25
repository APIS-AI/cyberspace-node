"""The user controls client UI and text. Messages and voice may be model plugins."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_client_language import ObservationError, check_client_language

_BACKEND = ("ads", "listings", "markets", "contracts", "identity", "logins")
_NEAR = ("ui", "text", "chat", "speech", "locale", "login", "client_language")


def _client(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "harbor",
        "user_id": "mina",
        "surface": "client_ui",
        "universal": True,
        "way": "control",
        "handler": "client",
        "language": "es",
        "ai_model_plugin": False,
    }
    payload.update(overrides)
    return payload


def _stream(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "harbor",
        "user_id": "mina",
        "surface": "voice",
        "universal": True,
        "way": None,
        "handler": "plugin",
        "language": None,
        "ai_model_plugin": True,
    }
    payload.update(overrides)
    return payload


def test_the_user_controls_the_client_ui() -> None:
    observed = check_client_language(**_client())
    assert observed["kind"] == "client_language"
    assert observed["surface"] == "client_ui"
    assert observed["client_surface"] is True
    assert observed["stream_plugin"] is False
    assert observed["way"] == "control"
    assert observed["handler"] == "client"
    assert observed["language"] == "es"
    assert observed["universal"] is True
    assert observed["protocol_picks_language"] is False
    assert observed["user_can_control"] is True
    assert observed["ai_model_plugin"] is False
    assert observed["sets_client_language"] is False
    assert observed["node_dictates_client"] is False
    assert observed["original_stays"] is True
    assert observed["control_kept"] is True
    assert observed["stays_in_base"] is False
    assert observed["improves_with_technology"] is True
    assert observed["public_may_replace"] is True
    assert observed["runs_model"] is False
    assert observed["translates"] is False
    assert observed["changes_ui"] is False
    assert observed["stored"] is False
    assert observed["installs"] is False


def test_the_user_controls_the_client_text() -> None:
    observed = check_client_language(**_client(surface="client_text", language="ja"))
    assert observed["surface"] == "client_text"
    assert observed["client_surface"] is True
    assert observed["language"] == "ja"
    assert observed["way"] == "control"
    assert observed["handler"] == "client"
    assert observed["protocol_picks_language"] is False


def test_another_user_names_another_language() -> None:
    first = check_client_language(**_client(language="es"))
    second = check_client_language(**_client(user_id="kip", language="ja"))
    assert first["language"] == "es"
    assert second["language"] == "ja"
    assert first["protocol_picks_language"] is False
    assert second["protocol_picks_language"] is False
    assert second["user_id"] == "kip"


def test_a_named_language_is_optional() -> None:
    observed = check_client_language(**_client(language=None))
    assert observed["language"] is None
    assert observed["user_can_control"] is True
    assert observed["universal"] is True


def test_the_user_makes_a_plugin_for_the_client_ui() -> None:
    observed = check_client_language(
        **_client(way="make", handler="plugin", ai_model_plugin=True)
    )
    assert observed["way"] == "make"
    assert observed["handler"] == "plugin"
    assert observed["ai_model_plugin"] is True
    assert observed["user_can_control"] is True
    assert observed["changes_ui"] is False
    assert observed["runs_model"] is False


def test_the_user_uses_a_plugin_for_the_client_text() -> None:
    observed = check_client_language(
        **_client(
            surface="client_text",
            way="use",
            handler="plugin",
            ai_model_plugin=False,
        )
    )
    assert observed["way"] == "use"
    assert observed["handler"] == "plugin"
    assert observed["ai_model_plugin"] is False
    assert observed["surface"] == "client_text"
    assert observed["public_may_replace"] is True


def test_the_model_does_not_have_to_be_chosen_for_a_plugin_they_use() -> None:
    observed = check_client_language(
        **_client(way="use", handler="plugin", ai_model_plugin=False, language=None)
    )
    assert observed["ai_model_plugin"] is False
    assert observed["handler"] == "plugin"
    assert observed["translates"] is False


def test_a_client_with_no_way_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_client_language(**_client(way=None))
    assert caught.value.code == "language_control"


def test_controlling_the_client_is_not_a_model() -> None:
    with pytest.raises(ObservationError) as caught:
        check_client_language(**_client(ai_model_plugin=True))
    assert caught.value.code == "control_is_the_client"


def test_control_names_the_client() -> None:
    with pytest.raises(ObservationError) as caught:
        check_client_language(**_client(handler="plugin"))
    assert caught.value.code == "way_is_the_client"


def test_a_made_plugin_is_a_plugin() -> None:
    with pytest.raises(ObservationError) as caught:
        check_client_language(**_client(way="make", handler="client"))
    assert caught.value.code == "plugin_handles_it"


@pytest.mark.parametrize("surface", ("messages", "voice"))
def test_messages_and_voice_may_be_a_model_plugin(surface: str) -> None:
    observed = check_client_language(**_stream(surface=surface))
    assert observed["surface"] == surface
    assert observed["stream_plugin"] is True
    assert observed["client_surface"] is False
    assert observed["handler"] == "plugin"
    assert observed["ai_model_plugin"] is True
    assert observed["user_can_control"] is False
    assert observed["sets_client_language"] is False
    assert observed["original_stays"] is True
    assert observed["runs_model"] is False
    assert observed["translates"] is False
    assert observed["way"] is None


def test_a_stream_model_does_not_have_to_be_chosen() -> None:
    observed = check_client_language(
        **_stream(surface="messages", ai_model_plugin=False)
    )
    assert observed["ai_model_plugin"] is False
    assert observed["handler"] == "plugin"
    assert observed["stream_plugin"] is True


def test_the_user_may_make_the_voice_plugin() -> None:
    observed = check_client_language(**_stream(way="make"))
    assert observed["way"] == "make"
    assert observed["handler"] == "plugin"
    assert observed["sets_client_language"] is False


def test_the_user_may_use_the_message_plugin() -> None:
    observed = check_client_language(**_stream(surface="messages", way="use"))
    assert observed["way"] == "use"
    assert observed["surface"] == "messages"
    assert observed["user_can_control"] is False


def test_a_voice_plugin_does_not_control_the_client() -> None:
    with pytest.raises(ObservationError) as caught:
        check_client_language(**_stream(way="control", handler="client"))
    assert caught.value.code == "not_the_client"


def test_a_message_plugin_does_not_set_the_client_language() -> None:
    with pytest.raises(ObservationError) as caught:
        check_client_language(**_stream(surface="messages", sets_client_language=True))
    assert caught.value.code == "not_the_client"


def test_this_reading_does_not_set_the_client_language() -> None:
    with pytest.raises(ObservationError) as caught:
        check_client_language(**_client(sets_client_language=True))
    assert caught.value.code == "does_not_set"


def test_the_protocol_does_not_pick_the_language() -> None:
    with pytest.raises(ObservationError) as caught:
        check_client_language(**_client(protocol_picks_language=True))
    assert caught.value.code == "one_language"


def test_cyberspace_stays_universal() -> None:
    with pytest.raises(ObservationError) as caught:
        check_client_language(**_client(universal=False))
    assert caught.value.code == "not_universal"


@pytest.mark.parametrize("surface", ("client_ui", "client_text"))
def test_the_node_does_not_dictate_the_client(surface: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_client_language(**_client(surface=surface, node_dictates_client=True))
    assert caught.value.code == "client_stays_with_user"


def test_a_stream_plugin_does_not_dictate_the_client() -> None:
    with pytest.raises(ObservationError) as caught:
        check_client_language(**_stream(node_dictates_client=True))
    assert caught.value.code == "client_stays_with_user"


def test_replacing_a_plugin_keeps_the_control() -> None:
    with pytest.raises(ObservationError) as caught:
        check_client_language(**_client(way="use", handler="plugin", removes_control=True))
    assert caught.value.code == "control_stays"


def test_the_original_stays() -> None:
    with pytest.raises(ObservationError) as caught:
        check_client_language(**_stream(rewrites_original=True))
    assert caught.value.code == "original_stays"


def test_a_client_reading_does_not_rewrite_the_text() -> None:
    with pytest.raises(ObservationError) as caught:
        check_client_language(**_client(surface="client_text", rewrites_original=True))
    assert caught.value.code == "original_stays"


def test_it_does_not_open_what_they_cannot_read() -> None:
    with pytest.raises(ObservationError) as caught:
        check_client_language(**_stream(opens_unreadable=True))
    assert caught.value.code == "privacy"


def test_it_does_not_take_ownership() -> None:
    with pytest.raises(ObservationError) as caught:
        check_client_language(**_client(takes_ownership=True))
    assert caught.value.code == "ownership"


@pytest.mark.parametrize("handler", _BACKEND)
def test_a_backend_function_is_not_the_language(handler: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_client_language(**_client(way="use", handler=handler))
    assert caught.value.code == "backend_stays"


@pytest.mark.parametrize("surface", _NEAR)
def test_a_near_name_is_not_the_surface(surface: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_client_language(**_client(surface=surface))
    assert caught.value.code == "bad_surface"


def test_a_login_handler_is_not_the_plugin() -> None:
    with pytest.raises(ObservationError) as caught:
        check_client_language(**_client(way="make", handler="login"))
    assert caught.value.code == "plugin_handles_it"


def test_the_surface_is_not_base() -> None:
    with pytest.raises(ObservationError) as caught:
        check_client_language(**_client(stays_in_base=True))
    assert caught.value.code == "not_base"


def test_a_surface_that_does_not_improve_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_client_language(**_stream(improves_with_technology=False))
    assert caught.value.code == "does_not_improve"


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("runs_model", "does_not_run"),
        ("translates", "does_not_translate"),
        ("changes_ui", "does_not_change"),
        ("between_base_models", "not_base_models"),
        ("dictates_movement", "does_not_dictate"),
        ("joins", "does_not_join"),
        ("installs", "does_not_install"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_the_reading_does_not_do_the_work(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_client_language(**_client(**{field: True}))
    assert caught.value.code == code


@pytest.mark.parametrize(
    "field",
    (
        "universal",
        "ai_model_plugin",
        "protocol_picks_language",
        "node_dictates_client",
        "sets_client_language",
        "rewrites_original",
        "opens_unreadable",
        "takes_ownership",
        "removes_control",
        "stays_in_base",
        "improves_with_technology",
        "runs_model",
        "translates",
        "changes_ui",
        "between_base_models",
        "dictates_movement",
        "joins",
        "installs",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    ),
)
def test_a_claim_has_to_be_a_bool(field: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_client_language(**_client(**{field: "yes"}))
    assert caught.value.code == field


def test_an_empty_language_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_client_language(**_client(language=""))
    assert caught.value.code == "language_missing"


def test_a_bad_way_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_client_language(**_client(way="locale"))
    assert caught.value.code == "bad_way"


def test_a_missing_node_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_client_language(**_client(node_id=""))
    assert caught.value.code == "node_id_missing"


def test_a_missing_user_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_client_language(**_client(user_id=""))
    assert caught.value.code == "user_id_missing"


def test_a_missing_handler_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_client_language(**_client(handler=""))
    assert caught.value.code == "handler_missing"
