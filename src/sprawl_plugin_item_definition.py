"""Observe a plugin item definition. A class is not an instance.

protocol/specs/SPRAWL_INVENTORY_SPEC_V1.md sections 4 and 5.
A plugin may define a class, or add definition to a class or one item.
An addition does not replace the class and does not destroy instances.
A service_token credit is not a server balance.
This module writes nothing and keeps no balance.
"""

from __future__ import annotations


class PluginItemDefinitionError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_STATES = frozenset({"active", "deprecated", "suspended", "retired"})


def _text(value: object, code: str) -> str:
    if type(value) is not str or value == "":
        raise PluginItemDefinitionError(code)
    return value


def _enabled(value: object) -> None:
    if type(value) is not bool or not value:
        raise PluginItemDefinitionError("plugin_off")


def _words(value: object, code: str) -> list[str]:
    if value is None:
        return []
    if type(value) is not list:
        raise PluginItemDefinitionError(code)
    words: list[str] = []
    seen: set[str] = set()
    for item in value:
        if type(item) is not str or item == "" or item in seen:
            raise PluginItemDefinitionError(code)
        seen.add(item)
        words.append(item)
    return words


def _fresh(words: list[str], existing: object, code: str) -> list[str]:
    if existing is None:
        have: set[str] = set()
    elif type(existing) is not list or any(type(item) is not str for item in existing):
        raise PluginItemDefinitionError(code)
    else:
        have = set(existing)
    if any(word in have for word in words):
        raise PluginItemDefinitionError("addition_present")
    return words


def check_plugin_class(
    *,
    plugin_id: str,
    plugin_enabled: bool,
    definition_id: str,
    name: str,
    definition_type: str,
    is_fungible: bool,
    affordances: list[str] | None = None,
    attachment_slots: list[str] | None = None,
    definition_state: str = "active",
    max_supply: int | None = None,
) -> dict[str, object]:
    """Accept one class from a plugin that is on. No instance is created."""
    plugin = _text(plugin_id, "plugin_missing")
    _enabled(plugin_enabled)
    definition = _text(definition_id, "id_missing")
    label = _text(name, "name_missing")
    kind = _text(definition_type, "type_missing")
    if type(is_fungible) is not bool:
        raise PluginItemDefinitionError("bad_fungible")
    if type(definition_state) is not str or definition_state not in _STATES:
        raise PluginItemDefinitionError("bad_state")
    if max_supply is not None and (type(max_supply) is not int or max_supply < 0):
        raise PluginItemDefinitionError("supply_cap")
    actions = _words(affordances, "bad_affordance")
    slots = _words(attachment_slots, "bad_slot")
    observed: dict[str, object] = {
        "event": "item.definition_created",
        "plugin_id": plugin,
        "creator_ref": plugin,
        "definition_id": definition,
        "name": label,
        "definition_type": kind,
        "is_fungible": is_fungible,
        "definition_state": definition_state,
        "affordances": actions,
        "attachment_slots": slots,
        "max_supply": max_supply,
        "may_mint": definition_state == "active",
        "instances_created": False,
        "instances_destroyed": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    if kind == "service_token":
        observed["credit_is_balance"] = False
    return observed


def check_plugin_definition_add(
    *,
    plugin_id: str,
    plugin_enabled: bool,
    target: str,
    definition_exists: bool,
    item_exists: bool,
    definition_id: str | None = None,
    item_id: str | None = None,
    affordances: list[str] | None = None,
    attachment_slots: list[str] | None = None,
    metadata_keys: list[str] | None = None,
    existing_affordances: list[str] | None = None,
    existing_slots: list[str] | None = None,
    existing_metadata_keys: list[str] | None = None,
) -> dict[str, object]:
    """Add definition to one class or one item. The class fields stay."""
    plugin = _text(plugin_id, "plugin_missing")
    _enabled(plugin_enabled)
    if target not in {"class", "item"}:
        raise PluginItemDefinitionError("bad_target")
    if type(definition_exists) is not bool or type(item_exists) is not bool:
        raise PluginItemDefinitionError("bad_exists")
    named_definition = None
    named_item = None
    if target == "class":
        named_definition = _text(definition_id, "id_missing")
        if not definition_exists:
            raise PluginItemDefinitionError("definition_missing")
        if item_id is not None:
            raise PluginItemDefinitionError("item_not_on_class")
    else:
        named_item = _text(item_id, "item_missing")
        if not item_exists:
            raise PluginItemDefinitionError("item_missing")
        if definition_id is not None:
            named_definition = _text(definition_id, "id_missing")
            if not definition_exists:
                raise PluginItemDefinitionError("definition_missing")
    actions = _fresh(_words(affordances, "bad_affordance"), existing_affordances, "bad_affordance")
    slots = _fresh(_words(attachment_slots, "bad_slot"), existing_slots, "bad_slot")
    keys = _fresh(_words(metadata_keys, "bad_metadata"), existing_metadata_keys, "bad_metadata")
    if not actions and not slots and not keys:
        raise PluginItemDefinitionError("nothing_added")
    return {
        "event": "item.definition_added",
        "plugin_id": plugin,
        "target": target,
        "definition_id": named_definition,
        "item_id": named_item,
        "affordances": actions,
        "attachment_slots": slots,
        "metadata_keys": keys,
        "class_unchanged": True,
        "fungible_unchanged": True,
        "instances_unchanged": target == "class",
        "instances_destroyed": False,
        "item_fields_kept": target == "item",
        "ownership_unchanged": True,
        "quantity_unchanged": True,
        "holds_sol": False,
        "writes_balance": False,
    }
