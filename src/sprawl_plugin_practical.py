"""Observe the early V3 preference for one plugin.

protocol/specs/SPRAWL_PLUGIN_BOUNDARY_AND_PACKAGING_RULES_V1.md section 15.
Until the plugin ecosystem matures further, prefer a plugin that is
room-scoped or object-scoped, a plugin-owned SQLite over a core schema
edit, generic inspect and execute over a custom route, and an explicit
manifest over implied behavior. That is the safest path for early V3.
This check does not install, does not edit a schema, and does not freeze
a later rule. It writes nothing, stores nothing, calls no Solana, and
keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_SCOPES = frozenset({"room", "object"})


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


def _scope(value: object) -> str:
    if type(value) is not str or value not in _SCOPES:
        raise ObservationError("bad_scope")
    return value


def _target(scope: str, room_id: object, object_id: object) -> tuple[str | None, str | None]:
    if scope == "room":
        if object_id is not None:
            raise ObservationError("one_scope")
        return _present_id(room_id, "room_id_missing"), None
    if room_id is not None:
        raise ObservationError("one_scope")
    return None, _present_id(object_id, "object_id_missing")


def _store(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("bad_store")
    if value == "core_schema":
        raise ObservationError("core_schema")
    if value != "plugin_sqlite":
        raise ObservationError("bad_store")
    return value


def _path(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("bad_path")
    if value == "custom_route":
        raise ObservationError("custom_route")
    if value != "inspect_execute":
        raise ObservationError("bad_path")
    return value


def _manifest(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("bad_manifest")
    if value == "implied":
        raise ObservationError("implied")
    if value != "explicit":
        raise ObservationError("bad_manifest")
    return value


def check_plugin_practical(
    *,
    plugin_id: str,
    scope: str,
    store: str,
    action_path: str,
    manifest: str,
    early_v3: bool,
    room_id: str | None = None,
    object_id: str | None = None,
    core_schema_edit: bool = False,
    custom_route: bool = False,
    implied_behavior: bool = False,
    freezes_later: bool = False,
    edits: bool = False,
    joins: bool = False,
    installs: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one early preference. Nothing is installed and nothing is edited."""
    plugin = _present_id(plugin_id, "plugin_id_missing")
    chosen = _scope(scope)
    room, obj = _target(chosen, room_id, object_id)
    kept = _store(store)
    path = _path(action_path)
    named = _manifest(manifest)
    _require(early_v3, "early_v3", "still_early")
    _refuse(core_schema_edit, "core_schema_edit", "core_schema")
    _refuse(custom_route, "custom_route", "custom_route")
    _refuse(implied_behavior, "implied_behavior", "implied")
    _refuse(freezes_later, "freezes_later", "does_not_freeze")
    _refuse(edits, "edits", "does_not_edit")
    _refuse(joins, "joins", "does_not_join")
    _refuse(installs, "installs", "does_not_install")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "plugin_practical",
        "readable": True,
        "stored": False,
        "joins": False,
        "installs": False,
        "edits": False,
        "plugin_id": plugin,
        "scope": chosen,
        "room_id": room,
        "object_id": obj,
        "store": kept,
        "action_path": path,
        "manifest": named,
        "early_v3": True,
        "core_schema_edit": False,
        "custom_route": False,
        "implied_behavior": False,
        "freezes_later": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
