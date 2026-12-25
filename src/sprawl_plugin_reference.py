"""Observe the reference client rule for one plugin.

protocol/specs/SPRAWL_PLUGIN_BOUNDARY_AND_PACKAGING_RULES_V1.md section 12.
The reference browser may show a convenience view. It is not the only place
the plugin works. Controls are declared in metadata. Actions use generic
inspect and execute. The browser UI is one rendering of that surface.
This check does not render the view. It writes nothing, stores nothing,
calls no Solana, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_CONTROLS = {
    "browser": "browser_only",
    "hardcoded": "hardcoded_client",
    "html": "browser_only",
}
_PATHS = {
    "custom_route": "custom_route",
    "browser": "browser_only",
}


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


def _controls(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("bad_controls")
    named = _CONTROLS.get(value)
    if named is not None:
        raise ObservationError(named)
    if value != "metadata":
        raise ObservationError("bad_controls")
    return value


def _path(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("bad_path")
    named = _PATHS.get(value)
    if named is not None:
        raise ObservationError(named)
    if value != "inspect_execute":
        raise ObservationError("bad_path")
    return value


def check_plugin_reference(
    *,
    plugin_id: str,
    controls: str,
    action_path: str,
    works_without_browser: bool,
    convenience_view: bool = False,
    only_place: bool = False,
    renders: bool = False,
    joins: bool = False,
    installs: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one reference-client claim. Nothing is rendered."""
    plugin = _present_id(plugin_id, "plugin_id_missing")
    named = _controls(controls)
    path = _path(action_path)
    view = _bool(convenience_view, "convenience_view")
    _require(works_without_browser, "works_without_browser", "browser_only")
    _refuse(only_place, "only_place", "only_place")
    _refuse(renders, "renders", "does_not_render")
    _refuse(joins, "joins", "does_not_join")
    _refuse(installs, "installs", "does_not_install")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "plugin_reference",
        "readable": True,
        "stored": False,
        "joins": False,
        "installs": False,
        "renders": False,
        "plugin_id": plugin,
        "controls": named,
        "action_path": path,
        "browser_role": "one_rendering",
        "convenience_view": view,
        "works_without_browser": True,
        "only_place": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
