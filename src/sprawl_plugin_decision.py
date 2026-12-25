"""Observe the decision test for one plugin idea.

protocol/specs/SPRAWL_PLUGIN_BOUNDARY_AND_PACKAGING_RULES_V1.md section 14.
Before building a plugin, three answers decide it. It can be expressed with
existing rooms, objects, channels, positions, manifests, permissions, and
client views. Its custom persistence can live in a plugin-owned store. Its
actions can be described through inspectable control surfaces. Yes to all
three is a normal plugin. A no because it needs new kernel persistence or
enforcement is not just a plugin. That reading names the missing primitive.
This check does not build the plugin and does not promote the primitive.
It writes nothing, stores nothing, calls no Solana, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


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


def _refuse(value: object, field: str, code: str) -> None:
    if _bool(value, field) is True:
        raise ObservationError(code)


def _surface(uses_existing: bool, surface: object) -> str | None:
    if uses_existing:
        if type(surface) is not str or surface not in _SURFACES:
            raise ObservationError("bad_surface")
        return surface
    if surface is not None:
        raise ObservationError("not_existing")
    return None


def _primitive(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("primitive_missing")
    if value in _SURFACES:
        raise ObservationError("existing_surface")
    if value in _DISGUISE:
        raise ObservationError("not_just_a_plugin")
    return value


def check_plugin_decision(
    *,
    plugin_id: str,
    uses_existing: bool,
    plugin_owned_store: bool,
    inspectable_actions: bool,
    needs_kernel_persistence: bool,
    needs_kernel_enforcement: bool,
    normal_plugin: bool,
    surface: str | None = None,
    primitive: str | None = None,
    builds: bool = False,
    promotes: bool = False,
    joins: bool = False,
    installs: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one decision. Nothing is built and nothing is promoted."""
    plugin = _present_id(plugin_id, "plugin_id_missing")
    existing = _bool(uses_existing, "uses_existing")
    owned = _bool(plugin_owned_store, "plugin_owned_store")
    inspectable = _bool(inspectable_actions, "inspectable_actions")
    persistence = _bool(needs_kernel_persistence, "needs_kernel_persistence")
    enforcement = _bool(needs_kernel_enforcement, "needs_kernel_enforcement")
    named_normal = _bool(normal_plugin, "normal_plugin")
    _refuse(builds, "builds", "does_not_build")
    _refuse(promotes, "promotes", "does_not_promote")
    _refuse(joins, "joins", "does_not_join")
    _refuse(installs, "installs", "does_not_install")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    yes = existing and owned and inspectable
    kernel = persistence or enforcement
    if yes and kernel:
        raise ObservationError("already_a_plugin")
    if yes:
        if named_normal is not True:
            raise ObservationError("normal_plugin")
        if primitive is not None:
            raise ObservationError("no_primitive")
        chosen = _surface(True, surface)
        missing = None
        proposal = False
    else:
        if kernel is not True:
            raise ObservationError("reason_missing")
        if owned and persistence:
            raise ObservationError("store_already_owned")
        if named_normal is True:
            raise ObservationError("not_just_a_plugin")
        chosen = _surface(existing, surface)
        missing = _primitive(primitive)
        proposal = True
    return {
        "kind": "plugin_decision",
        "readable": True,
        "stored": False,
        "joins": False,
        "installs": False,
        "builds": False,
        "promotes": False,
        "plugin_id": plugin,
        "surface": chosen,
        "uses_existing": existing,
        "plugin_owned_store": owned,
        "inspectable_actions": inspectable,
        "needs_kernel_persistence": persistence,
        "needs_kernel_enforcement": enforcement,
        "normal_plugin": not proposal,
        "kernel_proposal": proposal,
        "primitive": missing,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
