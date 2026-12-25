"""Observe shard provenance as the pointer the object already carries.

protocol/specs/SPRAWL_SCAFFOLD_AND_NEURAL_VIEWPORT_PLUGIN_SPEC_V0.md sections 7, 8.5, and 8.6.
The pointer is the provenance. A mint, a wrap, and a bridge credit stay in
their own specs. This check does not fetch the shard and does not complete a
wrap. It writes nothing, stores nothing, calls no Solana, keeps no balance,
and does not import the node runtime.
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


def _pointer(value: object) -> str | None:
    if value is None:
        return None
    if type(value) is str and value != "":
        return value
    raise ObservationError("id_missing")


def _refuse_flag(value: object, code: str) -> None:
    if type(value) is not bool or value is True:
        raise ObservationError(code)


def check_scaffold_provenance(
    *,
    node_id: str,
    object_id: str,
    artifact_pointer: str | None = None,
    names_mint: bool = False,
    opens_wrap: bool = False,
    bridge_credit: bool = False,
    fetches: bool = False,
    completes_wrap: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one pointer. The mint, the wrap, and the bridge stay elsewhere."""
    node = _present_id(node_id)
    obj = _present_id(object_id)
    pointer = _pointer(artifact_pointer)
    _refuse_flag(names_mint, "own_spec")
    _refuse_flag(opens_wrap, "own_spec")
    _refuse_flag(bridge_credit, "own_spec")
    _refuse_flag(fetches, "does_not_fetch")
    _refuse_flag(completes_wrap, "does_not_wrap")
    _refuse_flag(joins, "does_not_join")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "scaffold_provenance",
        "readable": True,
        "stored": False,
        "joins": False,
        "names_mint": False,
        "opens_wrap": False,
        "bridge_credit": False,
        "fetches": False,
        "completes_wrap": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": node,
        "object_id": obj,
        "artifact_pointer": pointer,
    }
