"""Observe one plugin manifest.

protocol/specs/SPRAWL_PLUGIN_BOUNDARY_AND_PACKAGING_RULES_V1.md section 10.
A manifest is enough to discover and inspect the plugin. The minimum
fields are present. A dependency is declared, and the host resolves
presence and order. It is not privileged access and it does not read
another plugin's private files. An optional dependency is not required
presence. Object actions declare their schema. Publishing that schema
does not grant the action. This check does not install, does not resolve,
and does not grant. It writes nothing, stores nothing, calls no Solana,
and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_KINDS = frozenset({"none", "required", "optional"})
_SURFACES = frozenset({"objects", "channels", "messages", "manifests", "controls"})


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


def _kind(value: object) -> str:
    if type(value) is not str or value not in _KINDS:
        raise ObservationError("bad_dependency")
    return value


def _dependency(
    kind: str,
    plugin: str,
    dependency_id: object,
    surface: object,
    declared: bool,
    host_resolves: bool,
    presence: bool,
    ordering: bool,
    same_pipes: bool,
) -> tuple[str | None, str | None, bool, bool, bool, bool]:
    if kind == "none":
        if dependency_id is not None or surface is not None:
            raise ObservationError("no_dependency")
        if declared or host_resolves or presence or ordering or same_pipes:
            raise ObservationError("no_dependency")
        return None, None, False, False, False, False
    peer = _present_id(dependency_id, "dependency_id_missing")
    if peer == plugin:
        raise ObservationError("depends_on_self")
    if type(surface) is not str or surface not in _SURFACES:
        raise ObservationError("bad_surface")
    if declared is not True:
        raise ObservationError("not_declared")
    if host_resolves is not True:
        raise ObservationError("host_resolves")
    if ordering is not True:
        raise ObservationError("ordering")
    if same_pipes is not True:
        raise ObservationError("same_pipes")
    if kind == "required" and presence is not True:
        raise ObservationError("presence")
    if kind == "optional" and presence is not False:
        raise ObservationError("optional_presence")
    return peer, surface, True, presence, True, True


def _actions(
    exposes: bool,
    control_schema: bool,
    action_ids: bool,
    parameter_schema: bool,
    availability_defaults: bool,
    ui_hints: bool,
) -> tuple[bool, bool, bool, bool, bool]:
    if exposes:
        if control_schema is not True:
            raise ObservationError("control_schema")
        if action_ids is not True:
            raise ObservationError("action_ids")
        if parameter_schema is not True:
            raise ObservationError("parameter_schema")
        if availability_defaults is not True:
            raise ObservationError("availability")
        return True, True, True, True, ui_hints
    if control_schema or action_ids or parameter_schema or availability_defaults or ui_hints:
        raise ObservationError("no_actions")
    return False, False, False, False, False


def check_plugin_manifest(
    *,
    plugin_id: str,
    plugin_type: str,
    display_name: str,
    creator_display_name: str,
    version: str,
    required: bool,
    permissions_declared: bool,
    features_declared: bool,
    metadata_declared: bool,
    dependency_kind: str = "none",
    dependency_id: str | None = None,
    surface: str | None = None,
    dependency_declared: bool = False,
    host_resolves: bool = False,
    presence: bool = False,
    ordering: bool = False,
    privileged: bool = False,
    reads_private: bool = False,
    imports_private: bool = False,
    side_channel: bool = False,
    trust_exemption: bool = False,
    same_pipes: bool = False,
    exposes_actions: bool = False,
    control_schema: bool = False,
    action_ids: bool = False,
    parameter_schema: bool = False,
    availability_defaults: bool = False,
    ui_hints: bool = False,
    resolves: bool = False,
    grants: bool = False,
    joins: bool = False,
    installs: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one manifest. Nothing is installed and nothing is granted."""
    plugin = _present_id(plugin_id, "plugin_id_missing")
    kind_name = _kind(dependency_kind)
    typed = _present_id(plugin_type, "plugin_type_missing")
    display = _present_id(display_name, "display_name_missing")
    creator = _present_id(creator_display_name, "creator_display_name_missing")
    ver = _present_id(version, "version_missing")
    is_required = _bool(required, "required")
    _require(permissions_declared, "permissions_declared", "permissions_missing")
    _require(features_declared, "features_declared", "features_missing")
    _require(metadata_declared, "metadata_declared", "metadata_missing")
    declared = _bool(dependency_declared, "dependency_declared")
    host = _bool(host_resolves, "host_resolves")
    present = _bool(presence, "presence")
    ordered = _bool(ordering, "ordering")
    pipes = _bool(same_pipes, "same_pipes")
    exposes = _bool(exposes_actions, "exposes_actions")
    schema = _bool(control_schema, "control_schema")
    actions = _bool(action_ids, "action_ids")
    params = _bool(parameter_schema, "parameter_schema")
    defaults = _bool(availability_defaults, "availability_defaults")
    hints = _bool(ui_hints, "ui_hints")
    _refuse(privileged, "privileged", "privileged")
    _refuse(reads_private, "reads_private", "private_files")
    _refuse(imports_private, "imports_private", "private_import")
    _refuse(side_channel, "side_channel", "side_channel")
    _refuse(trust_exemption, "trust_exemption", "trust_exemption")
    _refuse(resolves, "resolves", "does_not_resolve")
    _refuse(grants, "grants", "does_not_grant")
    _refuse(joins, "joins", "does_not_join")
    _refuse(installs, "installs", "does_not_install")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    peer, named_surface, host_flag, presence_flag, order_flag, pipes_flag = _dependency(
        kind_name,
        plugin,
        dependency_id,
        surface,
        declared,
        host,
        present,
        ordered,
        pipes,
    )
    schema_flag, action_flag, param_flag, default_flag, hint_flag = _actions(
        exposes, schema, actions, params, defaults, hints
    )
    return {
        "kind": "plugin_manifest",
        "readable": True,
        "stored": False,
        "joins": False,
        "installs": False,
        "resolves": False,
        "grants": False,
        "plugin_id": plugin,
        "plugin_type": typed,
        "display_name": display,
        "creator_display_name": creator,
        "version": ver,
        "required": is_required,
        "permissions_declared": True,
        "features_declared": True,
        "metadata_declared": True,
        "dependency_kind": kind_name,
        "dependency_id": peer,
        "surface": named_surface,
        "dependency_declared": declared if kind_name != "none" else False,
        "host_resolves": host_flag,
        "presence": presence_flag,
        "ordering": order_flag,
        "same_pipes": pipes_flag,
        "privileged": False,
        "reads_private": False,
        "imports_private": False,
        "side_channel": False,
        "trust_exemption": False,
        "exposes_actions": schema_flag,
        "control_schema": schema_flag,
        "action_ids": action_flag,
        "parameter_schema": param_flag,
        "availability_defaults": default_flag,
        "ui_hints": hint_flag,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
