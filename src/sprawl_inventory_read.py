"""Observe how an agent reads one inventory folder.

protocol/specs/SPRAWL_INVENTORY_SPEC_V1.md section 5.2.
An agent sees folders until it opens one. Opening a folder returns headers.
The body is a further read. A type list is the plugin id and the label, and
it does not include the template. This check does not carry a body. It writes
nothing, stores nothing, calls no Solana, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_STEPS = ("folders", "headers", "body")


def _present_id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("id_missing")
    return value


def _flag(value: object, code: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(code)
    return value


def _refuse_when_true(value: object, code: str) -> None:
    if type(value) is not bool:
        raise ObservationError(code)
    if value is True:
        raise ObservationError(code)


def check_inventory_read(
    *,
    plugin_id: str,
    label: str,
    folder: str,
    step: str,
    opened: bool,
    includes_template: bool = False,
    includes_body: bool = False,
    carries_bytes: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one step. The closed folder is names only."""
    plugin = _present_id(plugin_id)
    name = _present_id(label)
    named = _present_id(folder)
    if type(step) is not str or step not in _STEPS:
        raise ObservationError("bad_step")
    is_open = _flag(opened, "not_open")
    template = _flag(includes_template, "template_stays_out")
    body = _flag(includes_body, "body_is_a_further_read")
    if named == "object":
        raise ObservationError("skeleton_holds_no_items")
    if template:
        raise ObservationError("template_stays_out")
    if step == "folders":
        if is_open:
            raise ObservationError("still_closed")
        if body:
            raise ObservationError("body_is_a_further_read")
    elif step == "headers":
        if not is_open:
            raise ObservationError("not_open")
        if body:
            raise ObservationError("body_is_a_further_read")
    else:
        if not is_open:
            raise ObservationError("not_open")
        if not body:
            raise ObservationError("further_read")
    _refuse_when_true(carries_bytes, "does_not_carry")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "inventory_read",
        "readable": True,
        "stored": False,
        "joins": False,
        "opened": step != "folders",
        "includes_template": False,
        "includes_body": step == "body",
        "carries_bytes": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "plugin_id": plugin,
        "label": name,
        "folder": named,
        "step": step,
    }
