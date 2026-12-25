from __future__ import annotations

import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_item_definition as item_definition


def _definition(**overrides: object) -> dict[str, object]:
    payload = {
        "definition_id": "def-1",
        "name": "Iron ore",
        "definition_type": "material",
        "creator_ref": "creator-1",
        "is_fungible": True,
        "definition_state": "active",
        "active_count": 2,
        "max_supply": 10,
        "forge_ref": "forge-1",
    }
    payload.update(overrides)
    return item_definition.check_definition(**payload)


def _refuses(code: str, **overrides: object) -> None:
    try:
        _definition(**overrides)
    except item_definition.ItemDefinitionError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_active_definition_is_accepted() -> None:
    accepted = _definition()
    assert accepted == {
        "event": "item.definition_created",
        "definition_id": "def-1",
        "name": "Iron ore",
        "definition_type": "material",
        "creator_ref": "creator-1",
        "is_fungible": True,
        "definition_state": "active",
        "active_count": 2,
        "max_supply": 10,
        "forge_ref": "forge-1",
        "may_mint": True,
        "instances_unchanged": True,
        "instances_destroyed": False,
        "holds_sol": False,
        "writes_balance": False,
    }


def test_uncapped_supply_accepts_the_count_passed_in() -> None:
    accepted = _definition(max_supply=None, forge_ref=None, active_count=0, is_fungible=False)
    assert accepted["max_supply"] is None
    assert accepted["forge_ref"] is None
    assert accepted["is_fungible"] is False
    assert accepted["may_mint"] is True
    assert accepted["active_count"] == 0
    assert accepted["holds_sol"] is False
    assert accepted["writes_balance"] is False
    assert accepted["instances_unchanged"] is True
    assert accepted["instances_destroyed"] is False


def test_known_types_and_an_unknown_type_are_accepted() -> None:
    for kind in (
        "material",
        "container",
        "consumable",
        "document",
        "attachment_only",
        "service_token",
        "relic",
    ):
        accepted = _definition(definition_type=kind)
        assert accepted["definition_type"] == kind
        assert accepted["holds_sol"] is False
        assert accepted["writes_balance"] is False
        assert accepted["event"] == "item.definition_created"


def test_service_token_credit_is_not_a_balance() -> None:
    token = _definition(definition_type="service_token")
    assert token["credit_is_balance"] is False
    assert token["holds_sol"] is False
    assert token["writes_balance"] is False
    plain = _definition(definition_type="material")
    assert "credit_is_balance" not in plain


def test_inactive_states_do_not_mint_or_destroy() -> None:
    for state in ("deprecated", "suspended", "retired"):
        accepted = _definition(definition_state=state)
        assert accepted["may_mint"] is False
        assert accepted["instances_unchanged"] is True
        assert accepted["instances_destroyed"] is False
        assert accepted["definition_state"] == state


def test_supply_at_the_cap_is_inventory() -> None:
    accepted = _definition(active_count=4, max_supply=4)
    assert accepted["active_count"] == 4
    assert accepted["max_supply"] == 4
    assert accepted["may_mint"] is True
    assert accepted["writes_balance"] is False
    zero = _definition(active_count=0, max_supply=0)
    assert zero["active_count"] == 0
    assert zero["max_supply"] == 0


def test_refuses_empty_identity_fields() -> None:
    _refuses("id_missing", definition_id="")
    _refuses("name_missing", name="")
    _refuses("type_missing", definition_type="")
    _refuses("creator_missing", creator_ref="")
    _refuses("id_missing", definition_id=None)
    _refuses("name_missing", name=None)
    _refuses("type_missing", definition_type=None)
    _refuses("creator_missing", creator_ref=None)


def test_refuses_bad_fungible() -> None:
    _refuses("bad_fungible", is_fungible=1)
    _refuses("bad_fungible", is_fungible="true")
    _refuses("bad_fungible", is_fungible=None)


def test_refuses_bad_state() -> None:
    _refuses("bad_state", definition_state="draft")
    _refuses("bad_state", definition_state="")
    _refuses("bad_state", definition_state=None)


def test_refuses_supply_cap() -> None:
    _refuses("supply_cap", max_supply=-1)
    _refuses("supply_cap", active_count=-1)
    _refuses("supply_cap", active_count=5, max_supply=4)
    _refuses("supply_cap", active_count="2")
    _refuses("supply_cap", max_supply=4.0)
    _refuses("supply_cap", max_supply=True)
    _refuses("supply_cap", active_count=True)
    _refuses("supply_cap", active_count=-1, max_supply=None)


def test_refuses_bad_forge() -> None:
    _refuses("bad_forge", forge_ref="")
    _refuses("bad_forge", forge_ref=1)


def _status(**overrides: object) -> dict[str, object]:
    payload = {
        "definition_id": "def-1",
        "from_state": "active",
        "to_state": "deprecated",
    }
    payload.update(overrides)
    return item_definition.check_definition_state(**payload)


def _refuses_status(code: str, **overrides: object) -> None:
    try:
        _status(**overrides)
    except item_definition.ItemDefinitionError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_status_change_leaves_instances() -> None:
    changed = _status()
    assert changed == {
        "event": "item.definition_status_changed",
        "definition_id": "def-1",
        "from_state": "active",
        "to_state": "deprecated",
        "instances_unchanged": True,
        "instances_destroyed": False,
        "may_mint": False,
        "writes_balance": False,
        "holds_sol": False,
    }


def test_return_to_active_may_mint() -> None:
    changed = _status(from_state="suspended", to_state="active")
    assert changed["may_mint"] is True
    assert changed["instances_unchanged"] is True
    assert changed["instances_destroyed"] is False
    assert changed["writes_balance"] is False
    assert changed["holds_sol"] is False
    assert changed["event"] == "item.definition_status_changed"


def test_refuses_status_words_and_same_state() -> None:
    _refuses_status("bad_state", from_state="gone", to_state="active")
    _refuses_status("bad_state", from_state="active", to_state="gone")
    _refuses_status("bad_state", from_state="", to_state="")
    _refuses_status("bad_transition", from_state="retired", to_state="retired")
    _refuses_status("bad_transition", from_state="active", to_state="active")
    _refuses_status("id_missing", definition_id="")
    _refuses_status("id_missing", definition_id=None)
