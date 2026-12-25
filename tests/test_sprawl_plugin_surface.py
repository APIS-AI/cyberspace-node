"""The public replaces what can improve. Backend functions stay in the base."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_surface import ObservationError, check_plugin_surface

_BACKEND = ("ads", "listings", "markets", "contracts", "identity", "logins")


def _base(name: str = "identity", **overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "name": name,
        "improves_with_technology": False,
        "public_may_replace": False,
        "plugin_touches": False,
        "stays_in_base": True,
    }
    payload.update(overrides)
    return payload


def _plugin(name: str = "scaffold", **overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "name": name,
        "improves_with_technology": True,
        "public_may_replace": True,
        "plugin_touches": True,
        "stays_in_base": False,
    }
    payload.update(overrides)
    return payload


def test_a_backend_function_stays() -> None:
    observed = check_plugin_surface(**_base())
    assert observed["place"] == "base"
    assert observed["stays_in_base"] is True
    assert observed["plugin_touches"] is False
    assert observed["public_may_replace"] is False
    assert observed["improves_with_technology"] is False
    assert observed["stored"] is False
    assert observed["installs"] is False


@pytest.mark.parametrize("name", _BACKEND)
def test_each_named_backend_function_stays(name: str) -> None:
    observed = check_plugin_surface(**_base(name))
    assert observed["name"] == name
    assert observed["place"] == "base"


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("improves_with_technology", "backend_stays"),
        ("public_may_replace", "backend_stays"),
        ("plugin_touches", "backend_not_a_plugin"),
    ),
)
def test_a_plugin_does_not_take_a_backend_function(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_surface(**_base(**{field: True}))
    assert caught.value.code == code


def test_a_backend_function_is_not_moved_out() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_surface(**_base(stays_in_base=False))
    assert caught.value.code == "backend_stays"


@pytest.mark.parametrize(
    "name",
    ("scaffold", "neural_viewport", "smelt", "inventory_type", "document"),
)
def test_a_surface_that_can_improve_is_a_plugin(name: str) -> None:
    observed = check_plugin_surface(**_plugin(name))
    assert observed["place"] == "plugin"
    assert observed["public_may_replace"] is True
    assert observed["plugin_touches"] is True
    assert observed["stays_in_base"] is False


def test_the_public_may_replace_what_improves() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_surface(**_plugin(public_may_replace=False))
    assert caught.value.code == "public_replaces"


def test_a_plugin_still_touches_a_surface_outside_the_base() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_surface(**_plugin(plugin_touches=False))
    assert caught.value.code == "plugin_touches"


def test_an_improving_surface_is_not_base_code() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_surface(**_plugin(stays_in_base=True))
    assert caught.value.code == "not_base"


def test_a_surface_that_does_not_improve_stays_touchable() -> None:
    observed = check_plugin_surface(
        **_plugin(
            "meter",
            improves_with_technology=False,
            public_may_replace=False,
        )
    )
    assert observed["place"] == "plugin"
    assert observed["improves_with_technology"] is False
    assert observed["public_may_replace"] is False
    assert observed["plugin_touches"] is True
    assert observed["stays_in_base"] is False


def test_a_surface_that_does_not_improve_is_not_replaced() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_surface(
            **_plugin(
                "meter",
                improves_with_technology=False,
                public_may_replace=True,
            )
        )
    assert caught.value.code == "public_replaces"


def test_a_touchable_surface_is_still_not_base() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_surface(
            **_plugin(
                "meter",
                improves_with_technology=False,
                public_may_replace=False,
                stays_in_base=True,
            )
        )
    assert caught.value.code == "not_base"


@pytest.mark.parametrize("name", ("login", "Ads", "marketplace", "identity "))
def test_a_near_name_is_not_the_backend_function(name: str) -> None:
    observed = check_plugin_surface(**_plugin(name))
    assert observed["place"] == "plugin"


@pytest.mark.parametrize("name", ("", None, 6))
def test_a_missing_name_is_refused(name: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_surface(**_base(name=name))
    assert caught.value.code == "name_missing"


@pytest.mark.parametrize(
    "field",
    (
        "improves_with_technology",
        "public_may_replace",
        "plugin_touches",
        "stays_in_base",
    ),
)
def test_a_claim_has_to_be_a_bool(field: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_surface(**_plugin(**{field: "yes"}))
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
@pytest.mark.parametrize("payload", (_base, _plugin))
def test_money_join_and_install_are_refused(field: str, code: str, payload) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_surface(**payload(**{field: True}))
    assert caught.value.code == code
