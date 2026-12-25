"""An upgrade keeps the plugin id. A replacement names another plugin."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_succession import ObservationError, check_plugin_succession

_BACKEND = ("ads", "listings", "markets", "contracts", "identity", "logins")


def _upgrade(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "surface": "scaffold",
        "plugin_id": "viewport",
        "change": "upgrade",
        "improves_with_technology": True,
        "by_public": True,
        "version": "1",
        "next_version": "2",
    }
    payload.update(overrides)
    return payload


def _replace(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "surface": "scaffold",
        "plugin_id": "viewport",
        "change": "replace",
        "improves_with_technology": True,
        "by_public": True,
        "next_plugin_id": "public-viewport",
    }
    payload.update(overrides)
    return payload


def _none(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "surface": "meter",
        "plugin_id": "meter-plugin",
        "change": "none",
        "improves_with_technology": False,
        "by_public": False,
    }
    payload.update(overrides)
    return payload


def test_an_upgrade_keeps_the_plugin_id() -> None:
    observed = check_plugin_succession(**_upgrade())
    assert observed["change"] == "upgrade"
    assert observed["plugin_id"] == "viewport"
    assert observed["next_plugin_id"] == "viewport"
    assert observed["id_kept"] is True
    assert observed["version"] == "1"
    assert observed["next_version"] == "2"
    assert observed["by_public"] is True
    assert observed["public_may_upgrade"] is True
    assert observed["public_may_replace"] is True
    assert observed["place"] == "plugin"
    assert observed["stored"] is False
    assert observed["installs"] is False
    assert observed["old_store_kept"] is True
    assert observed["copies_private_store"] is False


def test_a_replacement_names_another_plugin() -> None:
    observed = check_plugin_succession(**_replace())
    assert observed["change"] == "replace"
    assert observed["plugin_id"] == "viewport"
    assert observed["next_plugin_id"] == "public-viewport"
    assert observed["id_kept"] is False
    assert observed["next_version"] is None
    assert observed["by_public"] is True
    assert observed["old_store_kept"] is True
    assert observed["copies_private_store"] is False
    assert observed["becomes_base"] is False


def test_a_surface_that_does_not_improve_is_left_alone() -> None:
    observed = check_plugin_succession(**_none())
    assert observed["change"] == "none"
    assert observed["next_plugin_id"] is None
    assert observed["by_public"] is False
    assert observed["public_may_upgrade"] is False
    assert observed["public_may_replace"] is False
    assert observed["id_kept"] is True
    assert observed["place"] == "plugin"


def test_no_act_on_a_surface_that_can_improve_keeps_the_permission() -> None:
    observed = check_plugin_succession(
        **_none(surface="scaffold", plugin_id="viewport", improves_with_technology=True)
    )
    assert observed["change"] == "none"
    assert observed["by_public"] is False
    assert observed["public_may_upgrade"] is True
    assert observed["public_may_replace"] is True


@pytest.mark.parametrize("name", _BACKEND)
def test_a_backend_function_is_not_this_act(name: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_succession(**_upgrade(surface=name))
    assert caught.value.code == "backend_stays"


@pytest.mark.parametrize("name", ("login", "Ads", "marketplace"))
def test_a_near_name_can_be_replaced(name: str) -> None:
    observed = check_plugin_succession(**_replace(surface=name))
    assert observed["surface"] == name
    assert observed["place"] == "plugin"


@pytest.mark.parametrize("change", ("upgrade", "replace"))
def test_a_surface_that_does_not_improve_is_not_changed(change: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_succession(**_none(change=change, by_public=True, next_plugin_id="other", version="1", next_version="2"))
    assert caught.value.code == "does_not_improve"


def test_the_public_does_the_upgrade() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_succession(**_upgrade(by_public=False))
    assert caught.value.code == "public_does_it"


def test_the_public_does_the_replacement() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_succession(**_replace(by_public=False))
    assert caught.value.code == "public_does_it"


def test_an_upgrade_does_not_name_a_second_plugin() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_succession(**_upgrade(next_plugin_id="public-viewport"))
    assert caught.value.code == "second_plugin"


@pytest.mark.parametrize("nxt", (None, "viewport"))
def test_a_replacement_is_a_different_plugin(nxt: str | None) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_succession(**_replace(next_plugin_id=nxt))
    assert caught.value.code == "another_plugin"


@pytest.mark.parametrize(
    "overrides",
    (
        {"version": "1", "next_version": "1"},
        {"version": None, "next_version": "2"},
        {"version": "1", "next_version": None},
    ),
)
def test_an_upgrade_changes_the_version(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_succession(**_upgrade(**overrides))
    assert caught.value.code == "version_changes"


def test_a_replacement_is_not_a_version_bump() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_succession(**_replace(next_version="2"))
    assert caught.value.code == "id_is_the_change"


def test_no_change_does_not_name_a_public_act() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_succession(**_none(by_public=True))
    assert caught.value.code == "no_change"


def test_no_change_does_not_name_a_next_plugin() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_succession(**_none(next_plugin_id="other"))
    assert caught.value.code == "no_change"


def test_the_old_private_store_stays() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_succession(**_replace(copies_private_store=True))
    assert caught.value.code == "store_stays"


def test_the_act_does_not_touch_a_backend_function() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_succession(**_upgrade(touches_backend=True))
    assert caught.value.code == "backend_not_a_plugin"


def test_the_new_plugin_does_not_become_base() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_succession(**_replace(becomes_base=True))
    assert caught.value.code == "not_base"


@pytest.mark.parametrize("change", ("swap", "", None))
def test_an_unknown_act_is_refused(change: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_succession(**_upgrade(change=change))
    assert caught.value.code == "bad_change"


@pytest.mark.parametrize("surface", ("", None))
def test_a_missing_surface_is_refused(surface: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_succession(**_upgrade(surface=surface))
    assert caught.value.code == "name_missing"


def test_a_missing_plugin_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_succession(**_upgrade(plugin_id=""))
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("field", ("improves_with_technology", "by_public"))
def test_a_claim_has_to_be_a_bool(field: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_succession(**_upgrade(**{field: "yes"}))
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
@pytest.mark.parametrize("payload", (_upgrade, _replace, _none))
def test_money_join_and_install_are_refused(field: str, code: str, payload) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_succession(**payload(**{field: True}))
    assert caught.value.code == code
