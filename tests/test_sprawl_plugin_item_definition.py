from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import sprawl_plugin_item_definition as plugin_items


def _class(**overrides: object) -> dict[str, object]:
    payload = {
        "plugin_id": "signal_lamp",
        "plugin_enabled": True,
        "definition_id": "signal_lamp",
        "name": "Signal lamp",
        "definition_type": "material",
        "is_fungible": False,
        "affordances": ["display"],
        "attachment_slots": ["hand"],
        "definition_state": "active",
        "max_supply": None,
    }
    payload.update(overrides)
    return plugin_items.check_plugin_class(**payload)


def _refuses_class(code: str, **overrides: object) -> None:
    try:
        _class(**overrides)
    except plugin_items.PluginItemDefinitionError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_a_plugin_defines_a_class_and_creates_no_instance() -> None:
    accepted = _class()
    assert accepted["event"] == "item.definition_created"
    assert accepted["creator_ref"] == "signal_lamp"
    assert accepted["definition_id"] == "signal_lamp"
    assert accepted["definition_type"] == "material"
    assert accepted["is_fungible"] is False
    assert accepted["may_mint"] is True
    assert accepted["instances_created"] is False
    assert accepted["instances_destroyed"] is False
    assert accepted["holds_sol"] is False
    assert accepted["writes_balance"] is False
    assert accepted["affordances"] == ["display"]
    assert accepted["attachment_slots"] == ["hand"]


def test_unknown_type_and_service_token_are_accepted() -> None:
    relic = _class(definition_type="relic")
    assert relic["definition_type"] == "relic"
    assert "credit_is_balance" not in relic
    token = _class(definition_type="service_token", is_fungible=True)
    assert token["credit_is_balance"] is False
    assert token["holds_sol"] is False
    assert token["writes_balance"] is False
    assert token["instances_created"] is False


def test_inactive_class_does_not_mint_or_destroy() -> None:
    for state in ("deprecated", "suspended", "retired"):
        accepted = _class(definition_state=state)
        assert accepted["may_mint"] is False
        assert accepted["instances_created"] is False
        assert accepted["instances_destroyed"] is False


def test_class_refuses_an_off_plugin_and_bad_fields() -> None:
    _refuses_class("plugin_off", plugin_enabled=False)
    _refuses_class("plugin_missing", plugin_id="")
    _refuses_class("id_missing", definition_id="")
    _refuses_class("name_missing", name="")
    _refuses_class("type_missing", definition_type="")
    _refuses_class("bad_fungible", is_fungible="no")
    _refuses_class("bad_state", definition_state="draft")
    _refuses_class("supply_cap", max_supply=-1)
    _refuses_class("bad_affordance", affordances=["display", "display"])
    _refuses_class("bad_slot", attachment_slots=[""])
    _refuses_class("bad_affordance", affordances="display")


def _add(**overrides: object) -> dict[str, object]:
    payload = {
        "plugin_id": "lamp_shade",
        "plugin_enabled": True,
        "target": "class",
        "definition_id": "signal_lamp",
        "item_id": None,
        "definition_exists": True,
        "item_exists": False,
        "affordances": ["equip"],
        "attachment_slots": ["shade"],
        "metadata_keys": ["glow"],
        "existing_affordances": ["display"],
        "existing_slots": ["hand"],
        "existing_metadata_keys": ["channel"],
    }
    payload.update(overrides)
    return plugin_items.check_plugin_definition_add(**payload)


def _refuses_add(code: str, **overrides: object) -> None:
    try:
        _add(**overrides)
    except plugin_items.PluginItemDefinitionError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_a_class_add_leaves_instances_and_the_class_identity() -> None:
    accepted = _add()
    assert accepted == {
        "event": "item.definition_added",
        "plugin_id": "lamp_shade",
        "target": "class",
        "definition_id": "signal_lamp",
        "item_id": None,
        "affordances": ["equip"],
        "attachment_slots": ["shade"],
        "metadata_keys": ["glow"],
        "class_unchanged": True,
        "fungible_unchanged": True,
        "instances_unchanged": True,
        "instances_destroyed": False,
        "item_fields_kept": False,
        "ownership_unchanged": True,
        "quantity_unchanged": True,
        "holds_sol": False,
        "writes_balance": False,
    }


def test_an_item_add_keeps_the_class_and_that_item() -> None:
    accepted = _add(
        target="item",
        item_id="item-1",
        item_exists=True,
        definition_exists=True,
        affordances=["execute"],
        attachment_slots=[],
        metadata_keys=[],
    )
    assert accepted["target"] == "item"
    assert accepted["item_id"] == "item-1"
    assert accepted["definition_id"] == "signal_lamp"
    assert accepted["class_unchanged"] is True
    assert accepted["fungible_unchanged"] is True
    assert accepted["item_fields_kept"] is True
    assert accepted["instances_unchanged"] is False
    assert accepted["instances_destroyed"] is False
    assert accepted["ownership_unchanged"] is True
    assert accepted["quantity_unchanged"] is True
    assert accepted["holds_sol"] is False
    assert accepted["writes_balance"] is False


def test_an_item_add_may_name_no_class() -> None:
    accepted = _add(
        target="item",
        definition_id=None,
        item_id="item-2",
        item_exists=True,
        definition_exists=False,
        affordances=[],
        attachment_slots=[],
        metadata_keys=["mark"],
    )
    assert accepted["definition_id"] is None
    assert accepted["item_id"] == "item-2"
    assert accepted["class_unchanged"] is True
    assert accepted["metadata_keys"] == ["mark"]


def test_add_refuses_a_repeat_an_off_plugin_and_a_missing_target() -> None:
    _refuses_add("plugin_off", plugin_enabled=False)
    _refuses_add("bad_target", target="both")
    _refuses_add("definition_missing", definition_exists=False)
    _refuses_add("item_not_on_class", item_id="item-1")
    _refuses_add("addition_present", affordances=["display"])
    _refuses_add("nothing_added", affordances=[], attachment_slots=[], metadata_keys=[])
    _refuses_add("item_missing", target="item", item_id="", item_exists=True)
    _refuses_add("item_missing", target="item", item_id="item-1", item_exists=False)
    _refuses_add(
        "definition_missing",
        target="item",
        item_id="item-1",
        item_exists=True,
        definition_exists=False,
    )
    _refuses_add("bad_metadata", metadata_keys=["glow", "glow"])
