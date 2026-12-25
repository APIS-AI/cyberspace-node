"""Node plugins cover everyone connected. A user keeps privacy, ownership, and themselves."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_priority import ObservationError, check_plugin_priority


def _reading(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "user_id": "user-1",
        "connected": True,
        "node_plugin_priority": True,
        "over_all_connected": True,
        "interferes_with_privacy": False,
        "interferes_with_ownership": False,
        "priority_over_self": True,
        "priority_over_others": False,
        "node_controls_movement": True,
        "movement_is_a_request": True,
        "dictates_movement": False,
    }
    payload.update(overrides)
    return payload


def test_node_plugins_have_priority_for_a_connected_user() -> None:
    observed = check_plugin_priority(**_reading())
    assert observed == {
        "kind": "plugin_priority",
        "readable": True,
        "stored": False,
        "joins": False,
        "installs": False,
        "node_id": "node-1",
        "user_id": "user-1",
        "connected": True,
        "node_plugin_priority": True,
        "over_all_connected": True,
        "interferes_with_privacy": False,
        "interferes_with_ownership": False,
        "priority_over_self": True,
        "priority_over_others": False,
        "node_controls_movement": True,
        "movement_is_a_request": True,
        "dictates_movement": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def test_the_same_priority_covers_another_connected_user() -> None:
    observed = check_plugin_priority(**_reading(user_id="user-2"))
    assert observed["user_id"] == "user-2"
    assert observed["node_plugin_priority"] is True
    assert observed["over_all_connected"] is True
    assert observed["priority_over_self"] is True
    assert observed["dictates_movement"] is False


def test_a_user_who_is_not_connected_is_outside_this_priority() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_priority(**_reading(connected=False))
    assert caught.value.code == "not_connected"


def test_a_connected_user_is_not_exempt() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_priority(**_reading(node_plugin_priority=False))
    assert caught.value.code == "node_plugin_priority"


def test_priority_is_for_everyone_connected() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_priority(**_reading(over_all_connected=False))
    assert caught.value.code == "all_connected"


def test_priority_does_not_interfere_with_privacy() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_priority(**_reading(interferes_with_privacy=True))
    assert caught.value.code == "privacy"


def test_priority_does_not_interfere_with_ownership() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_priority(**_reading(interferes_with_ownership=True))
    assert caught.value.code == "ownership"


def test_a_user_has_priority_over_themselves() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_priority(**_reading(priority_over_self=False))
    assert caught.value.code == "priority_over_self"


def test_a_user_does_not_have_priority_over_other_people() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_priority(**_reading(priority_over_others=True))
    assert caught.value.code == "not_over_others"


def test_self_priority_still_does_not_dictate_movement() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_priority(
            **_reading(priority_over_self=True, dictates_movement=True)
        )
    assert caught.value.code == "does_not_dictate"


def test_the_node_controls_movement() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_priority(**_reading(node_controls_movement=False))
    assert caught.value.code == "node_controls_movement"


def test_movement_is_a_request() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_priority(**_reading(movement_is_a_request=False))
    assert caught.value.code == "movement_is_a_request"


def test_a_player_does_not_dictate_movement() -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_priority(**_reading(dictates_movement=True))
    assert caught.value.code == "does_not_dictate"


@pytest.mark.parametrize(
    ("field", "value", "code"),
    (
        ("node_id", "", "node_id_missing"),
        ("node_id", None, "node_id_missing"),
        ("node_id", 6, "node_id_missing"),
        ("user_id", "", "user_id_missing"),
        ("user_id", None, "user_id_missing"),
        ("user_id", 6, "user_id_missing"),
    ),
)
def test_a_missing_id_is_refused(field: str, value: object, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_priority(**_reading(**{field: value}))
    assert caught.value.code == code


@pytest.mark.parametrize(
    "field",
    (
        "connected",
        "node_plugin_priority",
        "over_all_connected",
        "interferes_with_privacy",
        "interferes_with_ownership",
        "priority_over_self",
        "priority_over_others",
        "node_controls_movement",
        "movement_is_a_request",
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
        check_plugin_priority(**_reading(**{field: "yes"}))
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
def test_money_join_and_install_are_refused(field: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_plugin_priority(**_reading(**{field: True}))
    assert caught.value.code == code
