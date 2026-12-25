"""Observe a client cache beside one artifact pointer.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md section 4.2.
A shard file may sit in the client cache. The node does not store the weight.
Dropping the file leaves the pointer and presents the scaffold. The cache
holds no balance. This check does not fetch. It writes nothing, stores
nothing, calls no Solana, keeps no balance, and does not import the node
runtime.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_PRESENTED = ("scaffold", "neural")


def _present_id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("id_missing")
    return value


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_scaffold_cache(
    *,
    node_id: str,
    viewer_id: str,
    object_id: str,
    artifact_pointer: str,
    cached: bool,
    dropped: bool,
    presented: str,
    on_node: bool = False,
    fetches: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one cache. The pointer stays when the file is gone."""
    node = _present_id(node_id)
    viewer = _present_id(viewer_id)
    identity = _present_id(object_id)
    pointer = _present_id(artifact_pointer)
    if type(cached) is not bool or type(dropped) is not bool:
        raise ObservationError("bad_cache")
    if dropped and cached:
        raise ObservationError("bad_cache")
    if type(presented) is not str or presented not in _PRESENTED:
        raise ObservationError("bad_cache")
    if (dropped or not cached) and presented != "scaffold":
        raise ObservationError("scaffold_frame")
    if type(on_node) is not bool:
        raise ObservationError("not_on_the_node")
    _refuse_when_true(on_node, "not_on_the_node")
    if type(fetches) is not bool:
        raise ObservationError("does_not_fetch")
    _refuse_when_true(fetches, "does_not_fetch")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "scaffold_cache",
        "readable": True,
        "stored": False,
        "joins": False,
        "on_node": False,
        "fetches": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "viewer_id": viewer,
        "object_id": identity,
        "artifact_pointer": pointer,
        "cached": cached,
        "dropped": dropped,
        "presented": presented,
    }
