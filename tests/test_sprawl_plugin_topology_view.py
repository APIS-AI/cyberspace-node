"""Seeing a topology field does not grant authority over it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_topology_view import ObservationError, check_plugin_topology_view


def _row(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "plugin_id": "bouncer",
        "field": "room_geometry",
        "through_host": True,
        "permission_checked": True,
    }
    payload.update(overrides)
    return payload


def test_a_geometry_field_is_visible_without_authority() -> None:
    observed = check_plugin_topology_view(**_row())
    assert observed == {
        "kind": "plugin_topology_view",
        "readable": True,
        "stored": False,
        "joins": False,
        "reads": False,
        "authority": False,
        "collects_fee": False,
        "plugin_id": "bouncer",
        "field": "room_geometry",
        "through_host": True,
        "permission_checked": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


@pytest.mark.parametrize(
    "field",
    (
        "room_geometry",
        "zone_membership",
        "portal_placement",
        "portal_visibility",
        "portal_access",
        "portal_cooldown",
        "portal_capacity",
        "portal_fee",
        "portal_fail_state",
    ),
)
def test_each_named_field_stays_a_field(field: str) -> None:
    observed = check_plugin_topology_view(**_row(field=field))
    assert observed["field"] == field
    assert observed["authority"] is False
    assert observed["collects_fee"] is False
    assert observed["holds_sol"] is False


@pytest.mark.parametrize("field", ("", "balance", "portal_fee_balance", None))
def test_the_field_is_one_of_the_named_fields(field: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_topology_view(**_row(field=field))
    assert caught.value.code == "bad_field"


def test_the_field_comes_through_a_host_surface() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_topology_view(**_row(through_host=False))
    assert caught.value.code == "not_a_host_surface"


def test_the_field_is_permission_checked() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_topology_view(**_row(permission_checked=False))
    assert caught.value.code == "permission_unchecked"


@pytest.mark.parametrize(
    ("field", "code"),
    (
        ("bypass", "permission_bypass"),
        ("authority", "no_authority"),
        ("collects_fee", "does_not_collect"),
        ("reads", "does_not_read"),
        ("joins", "does_not_join"),
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ),
)
def test_the_check_does_not_act(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_topology_view(**_row(field="portal_fee", **{field: True}))
    assert caught.value.code == code


@pytest.mark.parametrize("blank", ("", None))
def test_the_plugin_id_is_present(blank: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_topology_view(**_row(plugin_id=blank))
    assert caught.value.code == "plugin_id_missing"


@pytest.mark.parametrize(
    "field",
    (
        "through_host",
        "permission_checked",
        "bypass",
        "authority",
        "collects_fee",
        "reads",
        "joins",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    ),
)
@pytest.mark.parametrize("claim", (None, 1, "true"))
def test_a_claim_is_a_bool(field: str, claim: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_topology_view(**_row(**{field: claim}))
    assert caught.value.code == field
