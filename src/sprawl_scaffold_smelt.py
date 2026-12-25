"""Observe that smelting is a client plugin.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md sections 6 and 8.11.
Smelting stays a plugin. It is not a stage of the node, the
scaffold, or the neural viewport. It stays unbuilt. The node does not write a
weight. A smelt does not replace the pointer the object already carries. The
identity server, the registry, and KLAW do not sit on the path. This check
does not smelt. It writes nothing, stores nothing, calls no Solana, keeps no
balance, and does not import the node runtime.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _present_id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("id_missing")
    return value


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_scaffold_smelt(
    *,
    node_id: str,
    plugin_id: str,
    object_id: str,
    artifact_pointer: str,
    on_client: bool,
    plugin: bool,
    writes_weight: bool = False,
    replaces_pointer: bool = False,
    required: bool = False,
    built: bool = False,
    core: bool = False,
    stage: str | None = None,
    on_path: str = "none",
    smelts: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one smelt plugin. It is not a pipeline stage."""
    node = _present_id(node_id)
    plugin_name = _present_id(plugin_id)
    identity = _present_id(object_id)
    pointer = _present_id(artifact_pointer)
    if on_client is not True:
        raise ObservationError("on_the_client")
    if type(plugin) is not bool:
        raise ObservationError("is_a_plugin")
    _refuse_when_true(plugin is False, "is_a_plugin")
    if type(writes_weight) is not bool:
        raise ObservationError("does_not_write")
    _refuse_when_true(writes_weight, "does_not_write")
    if type(replaces_pointer) is not bool:
        raise ObservationError("pointer_stays")
    _refuse_when_true(replaces_pointer, "pointer_stays")
    if type(required) is not bool:
        raise ObservationError("not_required")
    _refuse_when_true(required, "not_required")
    if type(built) is not bool:
        raise ObservationError("unbuilt")
    _refuse_when_true(built, "unbuilt")
    if type(core) is not bool:
        raise ObservationError("not_core")
    _refuse_when_true(core, "not_core")
    if stage is not None:
        raise ObservationError("not_a_stage")
    if on_path != "none":
        raise ObservationError("not_on_the_path")
    if type(smelts) is not bool:
        raise ObservationError("does_not_smelt")
    _refuse_when_true(smelts, "does_not_smelt")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "scaffold_smelt",
        "readable": True,
        "stored": False,
        "joins": False,
        "plugin": True,
        "on_client": True,
        "required": False,
        "built": False,
        "core": False,
        "on_path": "none",
        "writes_weight": False,
        "replaces_pointer": False,
        "smelts": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "plugin_id": plugin_name,
        "object_id": identity,
        "artifact_pointer": pointer,
    }
