"""Observe one object on the scene card.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md sections 3.2 and 8.6.
The card carries the object id, its own kind label, the owner, and a position.
An artifact pointer may name a public shard. A render primitive, a rotation,
a mesh, and a texture are not on the card. This check does not rasterize. It
writes nothing, stores nothing, calls no Solana, keeps no balance, and does
not import the node runtime.
"""

from __future__ import annotations

import math


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _present_id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("id_missing")
    return value


def _pointer(value: object) -> str | None:
    if value is None:
        return None
    if type(value) is str and value != "":
        return value
    raise ObservationError("id_missing")


def _measure(value: object) -> int | float:
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ObservationError("bad_position")
    return value


def _absent(value: object) -> None:
    if value is not None:
        raise ObservationError("not_on_the_card")


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_scaffold_object(
    *,
    node_id: str,
    object_id: str,
    kind: str,
    owner_id: str,
    x: int | float,
    y: int | float,
    z: int | float,
    artifact_pointer: str | None = None,
    primitive: str | None = None,
    rotation: int | float | None = None,
    mesh: bool = False,
    texture: bool = False,
    rasterizes: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one object. The proxy primitive stays off the card."""
    node = _present_id(node_id)
    identity = _present_id(object_id)
    label = _present_id(kind)
    owner = _present_id(owner_id)
    px = _measure(x)
    py = _measure(y)
    pz = _measure(z)
    pointer = _pointer(artifact_pointer)
    _absent(primitive)
    _absent(rotation)
    if type(mesh) is not bool:
        raise ObservationError("not_on_the_card")
    _refuse_when_true(mesh, "not_on_the_card")
    if type(texture) is not bool:
        raise ObservationError("not_on_the_card")
    _refuse_when_true(texture, "not_on_the_card")
    if type(rasterizes) is not bool:
        raise ObservationError("does_not_rasterize")
    _refuse_when_true(rasterizes, "does_not_rasterize")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "scaffold_object",
        "readable": True,
        "stored": False,
        "joins": False,
        "rasterizes": False,
        "mesh": False,
        "texture": False,
        "fetches": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "object_id": identity,
        "object_kind": label,
        "owner_id": owner,
        "x": px,
        "y": py,
        "z": pz,
        "artifact_pointer": pointer,
    }
