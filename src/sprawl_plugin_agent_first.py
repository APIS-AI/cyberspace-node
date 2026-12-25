"""Observe the agent-first rule for one plugin surface.

protocol/specs/SPRAWL_PLUGIN_BOUNDARY_AND_PACKAGING_RULES_V1.md section 11.
A plugin surface is machine-readable first. Action schemas are inspectable.
Permissions, parameter types, visibility, and availability are explicit.
A human UI may be derived from those schemas. It is not the source. An
agent is not sent to scrape HTML or to guess a hidden verb. This check
does not scrape, does not grant, and does not draw the UI. It writes
nothing, stores nothing, calls no Solana, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_UI = {
    "html": "scrapes_html",
    "scrape": "scrapes_html",
    "hidden": "hidden_verb",
    "source": "ui_first",
}
_OK_UI = frozenset({"derived", "none"})


def _present_id(value: object, code: str) -> str:
    if type(value) is not str or value == "":
        raise ObservationError(code)
    return value


def _bool(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(field)
    return value


def _require(value: object, field: str, code: str) -> None:
    if _bool(value, field) is not True:
        raise ObservationError(code)


def _refuse(value: object, field: str, code: str) -> None:
    if _bool(value, field) is True:
        raise ObservationError(code)


def _ui(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("bad_ui")
    named = _UI.get(value)
    if named is not None:
        raise ObservationError(named)
    if value not in _OK_UI:
        raise ObservationError("bad_ui")
    return value


def check_plugin_agent_first(
    *,
    plugin_id: str,
    machine_readable: bool,
    schemas_inspectable: bool,
    permissions_explicit: bool,
    parameter_types_explicit: bool,
    visibility_explicit: bool,
    availability_explicit: bool,
    human_ui: str,
    scrapes_html: bool = False,
    hidden_verb: bool = False,
    ui_first: bool = False,
    grants: bool = False,
    joins: bool = False,
    installs: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one agent-first claim. Nothing is scraped and nothing is granted."""
    plugin = _present_id(plugin_id, "plugin_id_missing")
    ui = _ui(human_ui)
    _require(machine_readable, "machine_readable", "not_machine_readable")
    _require(schemas_inspectable, "schemas_inspectable", "schemas_hidden")
    _require(permissions_explicit, "permissions_explicit", "permissions_hidden")
    _require(parameter_types_explicit, "parameter_types_explicit", "types_hidden")
    _require(visibility_explicit, "visibility_explicit", "visibility_hidden")
    _require(availability_explicit, "availability_explicit", "availability_hidden")
    _refuse(scrapes_html, "scrapes_html", "scrapes_html")
    _refuse(hidden_verb, "hidden_verb", "hidden_verb")
    _refuse(ui_first, "ui_first", "ui_first")
    _refuse(grants, "grants", "does_not_grant")
    _refuse(joins, "joins", "does_not_join")
    _refuse(installs, "installs", "does_not_install")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "plugin_agent_first",
        "readable": True,
        "stored": False,
        "joins": False,
        "installs": False,
        "grants": False,
        "plugin_id": plugin,
        "machine_readable": True,
        "schemas_inspectable": True,
        "permissions_explicit": True,
        "parameter_types_explicit": True,
        "visibility_explicit": True,
        "availability_explicit": True,
        "human_ui": ui,
        "scrapes_html": False,
        "hidden_verb": False,
        "ui_first": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
