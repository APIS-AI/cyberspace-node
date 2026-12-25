"""Observe an item definition. A supply cap is inventory.

protocol/specs/SPRAWL_INVENTORY_SPEC_V1.md sections 4 and 5.
A service_token credit is not a server balance.
This module writes nothing and keeps no balance.
"""

from __future__ import annotations


class ItemDefinitionError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_STATES = frozenset(
    {
        "active",
        "deprecated",
        "suspended",
        "retired",
    }
)


def _text(value: object, code: str) -> str:
    if type(value) is not str or value == "":
        raise ItemDefinitionError(code)
    return value


def _state(value: object) -> str:
    if type(value) is not str or value not in _STATES:
        raise ItemDefinitionError("bad_state")
    return value


def _supply(active_count: object, max_supply: object) -> tuple[int, int | None]:
    if type(active_count) is not int or active_count < 0:
        raise ItemDefinitionError("supply_cap")
    if max_supply is None:
        return active_count, None
    if type(max_supply) is not int or max_supply < 0 or active_count > max_supply:
        raise ItemDefinitionError("supply_cap")
    return active_count, max_supply


def _forge(value: object) -> str | None:
    if value is None:
        return None
    if type(value) is not str or value == "":
        raise ItemDefinitionError("bad_forge")
    return value


def check_definition(
    *,
    definition_id: str,
    name: str,
    definition_type: str,
    creator_ref: str,
    is_fungible: bool,
    definition_state: str,
    active_count: int,
    max_supply: int | None = None,
    forge_ref: str | None = None,
) -> dict[str, object]:
    """Accept one item definition. Existing instances stay where they are."""
    definition = _text(definition_id, "id_missing")
    label = _text(name, "name_missing")
    kind = _text(definition_type, "type_missing")
    creator = _text(creator_ref, "creator_missing")
    if type(is_fungible) is not bool:
        raise ItemDefinitionError("bad_fungible")
    state = _state(definition_state)
    count, cap = _supply(active_count, max_supply)
    forge = _forge(forge_ref)
    observed: dict[str, object] = {
        "event": "item.definition_created",
        "definition_id": definition,
        "name": label,
        "definition_type": kind,
        "creator_ref": creator,
        "is_fungible": is_fungible,
        "definition_state": state,
        "active_count": count,
        "max_supply": cap,
        "forge_ref": forge,
        "may_mint": state == "active",
        "instances_unchanged": True,
        "instances_destroyed": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    if kind == "service_token":
        observed["credit_is_balance"] = False
    return observed


def check_definition_state(
    *,
    definition_id: str,
    from_state: str,
    to_state: str,
) -> dict[str, object]:
    """Accept one definition status change. Existing instances stay."""
    definition = _text(definition_id, "id_missing")
    source = _state(from_state)
    target = _state(to_state)
    if source == target:
        raise ItemDefinitionError("bad_transition")
    return {
        "event": "item.definition_status_changed",
        "definition_id": definition,
        "from_state": source,
        "to_state": target,
        "instances_unchanged": True,
        "instances_destroyed": False,
        "may_mint": target == "active",
        "writes_balance": False,
        "holds_sol": False,
    }
