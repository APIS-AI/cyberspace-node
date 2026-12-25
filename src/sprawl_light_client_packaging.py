"""Observe the light client's current plugin packaging.

protocol/specs/SPRAWL_PLUGIN_BOUNDARY_AND_PACKAGING_RULES_V1.md section 17.
execution.runtime is python or executable. An executable is one ELF. A
script, a link, a setuid file, or a second hard link is refused, and the
plugin does not name an interpreter. A process is subprocess_json_pipe
inside bubblewrap, with network_access none. manifest_only, host_python,
and debug start no process. A missing bwrap or a namespace failure does
not fall back to an unsandboxed process. A socket is not the network.
A dependency names another plugin for presence and order. An object
control-surface schema is not an action.execute action. Publishing
action_schemas does not grant the action. This check does not start a
process and does not freeze the wider rules. It writes nothing, stores
nothing, calls no Solana, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_SURFACES = frozenset(
    {"runtime", "process", "reach", "dependency", "catalog", "schema"}
)
_RUNTIMES = frozenset({"python", "executable"})
_QUIET = frozenset({"manifest_only", "host_python", "debug"})
_BAD_ARTIFACTS = frozenset({"script", "link", "setuid", "second_hard_link"})
_HOST_ACTIONS = frozenset(
    {"network.fetch", "files.read", "files.write", "files.list"}
)
_PIPE = "subprocess_json_pipe"


def _present_id(value: object, code: str) -> str:
    if type(value) is not str or value == "":
        raise ObservationError(code)
    return value


def _bool(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(field)
    return value


def _refuse(value: bool, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def _network(value: object) -> str:
    if type(value) is not str:
        raise ObservationError("network_access")
    if value != "none":
        raise ObservationError("network_none")
    return "none"


def _runtime(runtime: object, artifact: object) -> tuple[str, str | None]:
    if type(runtime) is not str or runtime not in _RUNTIMES:
        raise ObservationError("bad_runtime")
    if runtime == "python":
        if artifact is not None:
            raise ObservationError("python_names_no_elf")
        return runtime, None
    if artifact == "elf":
        return runtime, "elf"
    if type(artifact) is str and artifact in _BAD_ARTIFACTS:
        raise ObservationError("not_one_elf")
    raise ObservationError("bad_artifact")


def _process(
    runtime: object,
    pipe: object,
    inside: bool,
    bwrap_missing: bool,
    namespace_failed: bool,
    network_access: object,
) -> dict[str, object]:
    if type(runtime) is not str or runtime == "":
        raise ObservationError("bad_runtime")
    network = _network(network_access)
    if runtime in _QUIET:
        if pipe is not None or inside is True:
            raise ObservationError("starts_no_process")
        return {
            "runtime": runtime,
            "pipe": None,
            "inside_bubblewrap": False,
            "bwrap_missing": bwrap_missing,
            "namespace_failed": namespace_failed,
            "network_access": network,
        }
    if runtime not in _RUNTIMES:
        raise ObservationError("bad_runtime")
    if pipe is not None and (type(pipe) is not str or pipe != _PIPE):
        raise ObservationError("only_the_pipe")
    blocked = bwrap_missing is True or namespace_failed is True
    if blocked:
        if inside is True:
            raise ObservationError("unavailable")
        return {
            "runtime": runtime,
            "pipe": None,
            "inside_bubblewrap": False,
            "bwrap_missing": bwrap_missing,
            "namespace_failed": namespace_failed,
            "network_access": network,
        }
    if pipe != _PIPE:
        raise ObservationError("only_the_pipe")
    if inside is not True:
        raise ObservationError("bubblewrap")
    return {
        "runtime": runtime,
        "pipe": _PIPE,
        "inside_bubblewrap": True,
        "bwrap_missing": False,
        "namespace_failed": False,
        "network_access": network,
    }


def check_light_client_packaging(
    *,
    plugin_id: str,
    surface: str,
    runtime: str | None = None,
    artifact: str | None = None,
    pipe: str | None = None,
    network_access: str | None = None,
    host_action: str | None = None,
    dependency_id: str | None = None,
    catalog: str | None = None,
    names_interpreter: bool = False,
    inside_bubblewrap: bool = False,
    bwrap_missing: bool = False,
    namespace_failed: bool = False,
    falls_back_unsandboxed: bool = False,
    reaches_by_socket: bool = False,
    mounts_only_data_dir: bool = False,
    for_presence_and_order: bool = False,
    copies_grants: bool = False,
    copies_files: bool = False,
    copies_credentials: bool = False,
    accepted_as_execute: bool = False,
    publishes_schema: bool = False,
    grants_action: bool = False,
    freezes_wider_rules: bool = False,
    starts_process: bool = False,
    joins: bool = False,
    installs: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one packaging rule. Nothing is started and nothing is granted."""
    plugin = _present_id(plugin_id, "plugin_id_missing")
    if type(surface) is not str or surface not in _SURFACES:
        raise ObservationError("bad_surface")
    names = _bool(names_interpreter, "names_interpreter")
    inside = _bool(inside_bubblewrap, "inside_bubblewrap")
    missing = _bool(bwrap_missing, "bwrap_missing")
    failed = _bool(namespace_failed, "namespace_failed")
    fallback = _bool(falls_back_unsandboxed, "falls_back_unsandboxed")
    socket = _bool(reaches_by_socket, "reaches_by_socket")
    mounts = _bool(mounts_only_data_dir, "mounts_only_data_dir")
    presence = _bool(for_presence_and_order, "for_presence_and_order")
    grants_copy = _bool(copies_grants, "copies_grants")
    files_copy = _bool(copies_files, "copies_files")
    credentials_copy = _bool(copies_credentials, "copies_credentials")
    execute = _bool(accepted_as_execute, "accepted_as_execute")
    published = _bool(publishes_schema, "publishes_schema")
    granted = _bool(grants_action, "grants_action")
    freezes = _bool(freezes_wider_rules, "freezes_wider_rules")
    started = _bool(starts_process, "starts_process")
    _refuse(names, "names_interpreter")
    _refuse(fallback, "unsandboxed")
    _refuse(socket, "not_a_socket")
    _refuse(grants_copy, "copies_grants")
    _refuse(files_copy, "copies_files")
    _refuse(credentials_copy, "copies_credentials")
    _refuse(execute, "not_execute")
    _refuse(granted, "does_not_grant")
    _refuse(freezes, "does_not_freeze")
    _refuse(started, "does_not_start")
    _refuse(_bool(joins, "joins"), "does_not_join")
    _refuse(_bool(installs, "installs"), "does_not_install")
    _refuse(_bool(holds_sol, "holds_sol"), "holds_sol")
    _refuse(_bool(writes_balance, "writes_balance"), "writes_balance")
    _refuse(_bool(routes_sol, "routes_sol"), "routes_sol")
    record: dict[str, object] = {
        "kind": "light_client_packaging",
        "readable": True,
        "stored": False,
        "joins": False,
        "installs": False,
        "starts_process": False,
        "freezes_wider_rules": False,
        "plugin_id": plugin,
        "surface": surface,
        "runtime": None,
        "artifact": None,
        "names_interpreter": False,
        "pipe": None,
        "inside_bubblewrap": False,
        "bwrap_missing": False,
        "namespace_failed": False,
        "falls_back_unsandboxed": False,
        "network_access": None,
        "reaches_by_socket": False,
        "host_action": None,
        "mounts_only_data_dir": False,
        "dependency_id": None,
        "for_presence_and_order": False,
        "copies_grants": False,
        "copies_files": False,
        "copies_credentials": False,
        "catalog": None,
        "is_host_catalog": False,
        "accepted_as_execute": False,
        "publishes_schema": False,
        "grants_action": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    if surface == "runtime":
        chosen, elf = _runtime(runtime, artifact)
        record["runtime"] = chosen
        record["artifact"] = elf
    elif surface == "process":
        record.update(
            _process(runtime, pipe, inside, missing, failed, network_access)
        )
    elif surface == "reach":
        if type(host_action) is not str or host_action not in _HOST_ACTIONS:
            raise ObservationError("bad_action")
        if mounts is not True:
            raise ObservationError("data_dir")
        record["host_action"] = host_action
        record["mounts_only_data_dir"] = True
    elif surface == "dependency":
        other = _present_id(dependency_id, "dependency_missing")
        if other == plugin:
            raise ObservationError("not_itself")
        if presence is not True:
            raise ObservationError("presence_and_order")
        record["dependency_id"] = other
        record["for_presence_and_order"] = True
    elif surface == "catalog":
        if catalog != "object_control_surface":
            raise ObservationError("bad_catalog")
        record["catalog"] = "object_control_surface"
        record["is_host_catalog"] = False
    else:
        if published is not True:
            raise ObservationError("not_the_schema")
        record["publishes_schema"] = True
    return record
