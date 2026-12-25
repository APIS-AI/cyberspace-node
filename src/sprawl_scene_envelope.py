"""Observe one lightweight scene object envelope.

protocol/specs/SPRAWL_WORLD_SKELETON_SUBSTRATE_SPEC_V1.md section 10.3.
This check writes nothing, stores nothing, and calls no Solana.
It keeps no balance and does not import the node runtime.
An object envelope carries no plugin-specific meaning.
"""

from __future__ import annotations


class ObservationError(Exception):
    """Refusal from check_scene_envelope. code is the refusal id."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("id_missing")
    return value


def _present(value: object) -> None:
    if value is None or (type(value) is str and value == ""):
        raise ObservationError("id_missing")


def _refuse(value: object, code: str) -> None:
    if type(value) is not bool or value:
        raise ObservationError(code)


def check_scene_envelope(
    *,
    object_id: object,
    kind: object,
    owner_ref: object,
    position: object,
    bounds: object,
    interaction_flags: object,
    artifact_pointer: object = None,
    plugin_meaning: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Observe one object envelope. The call stores nothing."""
    identity = _id(object_id)
    object_kind = _id(kind)
    owner = _id(owner_ref)
    _present(position)
    _present(bounds)
    _present(interaction_flags)
    _refuse(plugin_meaning, "plugin_meaning")
    _refuse(holds_sol, "holds_sol")
    _refuse(writes_balance, "writes_balance")
    _refuse(routes_sol, "routes_sol")
    return {
        "kind": "scene_envelope",
        "object_id": identity,
        "object_kind": object_kind,
        "owner_ref": owner,
        "lightweight": True,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "artifact_pointer": artifact_pointer,
    }
