"""Observe the kernel promotion workflow for one plugin idea.

protocol/specs/SPRAWL_PLUGIN_BOUNDARY_AND_PACKAGING_RULES_V1.md section 5.
When an idea needs new persistence, enforcement, or transport behavior,
the primitive is described and then judged. A generally useful primitive
is a generic engine surface, and plugins may use that surface. One that
is not generally useful is not promoted. A plugin is not a disguise for
hardcoded app logic. This check does not promote the primitive. Naming
it stays in node/sprawl_plugin_decision.py. It writes nothing, stores
nothing, calls no Solana, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_NEEDS = frozenset({"persistence", "enforcement", "transport"})
_SURFACES = frozenset(
    {
        "room",
        "object",
        "channel",
        "position",
        "manifest",
        "permission",
        "client_view",
    }
)
_DISGUISE = frozenset({"plugin", "just_a_plugin", "just a plugin"})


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


def _need(value: object) -> str:
    if type(value) is not str or value not in _NEEDS:
        raise ObservationError("bad_need")
    return value


def _primitive(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("primitive_missing")
    if value in _SURFACES:
        raise ObservationError("existing_surface")
    if value in _DISGUISE:
        raise ObservationError("not_just_a_plugin")
    return value


def _outcome(useful: bool, generic_surface: bool, plugins_may_use: bool) -> tuple[bool, bool]:
    if useful:
        if generic_surface is not True:
            raise ObservationError("not_generic")
        if plugins_may_use is not True:
            raise ObservationError("not_usable")
        return True, True
    if generic_surface:
        raise ObservationError("not_useful")
    if plugins_may_use:
        raise ObservationError("not_useful")
    return False, False


def check_plugin_promotion(
    *,
    plugin_id: str,
    need: str,
    primitive: str,
    described: bool,
    generally_useful: bool,
    generic_surface: bool,
    plugins_may_use: bool,
    disguise: bool = False,
    hardcoded: bool = False,
    promotes: bool = False,
    joins: bool = False,
    installs: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one promotion workflow. Nothing is promoted."""
    plugin = _present_id(plugin_id, "plugin_id_missing")
    named_need = _need(need)
    named = _primitive(primitive)
    useful = _bool(generally_useful, "generally_useful")
    generic = _bool(generic_surface, "generic_surface")
    may_use = _bool(plugins_may_use, "plugins_may_use")
    _require(described, "described", "not_described")
    _refuse(disguise, "disguise", "disguise")
    _refuse(hardcoded, "hardcoded", "hardcoded")
    _refuse(promotes, "promotes", "does_not_promote")
    _refuse(joins, "joins", "does_not_join")
    _refuse(installs, "installs", "does_not_install")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    surface, usable = _outcome(useful, generic, may_use)
    return {
        "kind": "plugin_promotion",
        "readable": True,
        "stored": False,
        "joins": False,
        "installs": False,
        "promotes": False,
        "plugin_id": plugin,
        "need": named_need,
        "primitive": named,
        "described": True,
        "generally_useful": useful,
        "generic_surface": surface,
        "plugins_may_use": usable,
        "disguise": False,
        "hardcoded": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
