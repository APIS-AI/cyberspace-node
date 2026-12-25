"""Observe one shard pointer bound to one object.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md sections 4.2 and 8.6.
The pointer names that object and no other. An emote slot does not share it.
A checkpoint per scene is refused. The node does not load the backbone. A
byte size and a swap time are not a contract. This check does not fetch and
it does not stall the tick. It writes nothing, stores nothing, calls no
Solana, keeps no balance, and does not import the node runtime.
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


def check_scaffold_bind(
    *,
    node_id: str,
    object_id: str,
    other_object_id: str,
    artifact_pointer: str,
    bound_object_id: str,
    bleeds: bool = False,
    emote_kv: bool = False,
    checkpoint: str | None = None,
    loads_on_node: bool = False,
    size: int | float | None = None,
    swap_ms: int | float | None = None,
    fetches: bool = False,
    stalls: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one binding. The pointer stays on its object."""
    node = _present_id(node_id)
    identity = _present_id(object_id)
    other = _present_id(other_object_id)
    pointer = _present_id(artifact_pointer)
    bound = _present_id(bound_object_id)
    if other == identity:
        raise ObservationError("same_object")
    if bound != identity:
        raise ObservationError("other_object")
    if type(bleeds) is not bool:
        raise ObservationError("no_bleed")
    _refuse_when_true(bleeds, "no_bleed")
    if type(emote_kv) is not bool:
        raise ObservationError("no_emote_kv")
    _refuse_when_true(emote_kv, "no_emote_kv")
    if checkpoint is not None:
        raise ObservationError("one_backbone")
    if type(loads_on_node) is not bool:
        raise ObservationError("not_on_the_node")
    _refuse_when_true(loads_on_node, "not_on_the_node")
    if size is not None or swap_ms is not None:
        raise ObservationError("unmeasured")
    if type(fetches) is not bool:
        raise ObservationError("does_not_fetch")
    _refuse_when_true(fetches, "does_not_fetch")
    if type(stalls) is not bool:
        raise ObservationError("does_not_stall")
    _refuse_when_true(stalls, "does_not_stall")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "scaffold_bind",
        "readable": True,
        "stored": False,
        "joins": False,
        "bleeds": False,
        "emote_kv": False,
        "loads_on_node": False,
        "fetches": False,
        "stalls": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "object_id": identity,
        "other_object_id": other,
        "bound_object_id": bound,
        "artifact_pointer": pointer,
    }
