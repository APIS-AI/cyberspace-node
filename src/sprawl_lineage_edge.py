"""Observe a lineage edge. The edge does not compute a SOL split.

protocol/specs/SPRAWL_LINEAGE_AND_PROVENANCE_SPEC_V1.md sections 5.2, 6, 10, and 12.
Composition edges and commerce edges stay visible, including when closed.
This module keeps no balance, stores no signature, and routes no SOL.
"""

from __future__ import annotations


class LineageEdgeError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_COMPOSITION = frozenset(
    {
        "minted_from_definition",
        "crafted_from",
        "consumed_into",
        "attached_to",
        "detached_from",
        "split_from",
        "merged_into",
    }
)

_COMMERCE = frozenset(
    {
        "licensed_to",
        "transferred_from",
        "possessed_after",
        "custodied_by",
        "wrapped_to_chain",
        "unwrapped_from_chain",
    }
)

_EDGE_TYPES = _COMPOSITION | _COMMERCE

_STATES = frozenset({"active", "closed"})


def _id(value: object) -> str:
    if type(value) is not str or value == "":
        raise LineageEdgeError("id_missing")
    return value


def _choice(value: object, allowed: frozenset[str], code: str) -> str:
    if type(value) is not str or value not in allowed:
        raise LineageEdgeError(code)
    return value


def _flag(value: object, code: str) -> None:
    if type(value) is not bool or value:
        raise LineageEdgeError(code)


def check_lineage_edge(
    *,
    lineage_edge_id: str,
    child_asset_id: str,
    parent_asset_id: str,
    edge_type: str,
    created_by_event_id: str,
    edge_state: str,
    parent_exists: bool,
    computes_split: bool = False,
    rewrites_history: bool = False,
) -> dict[str, object]:
    """Accept one lineage edge. Closed edges stay visible. Nothing is stored."""
    edge_id = _id(lineage_edge_id)
    child = _id(child_asset_id)
    parent = _id(parent_asset_id)
    event_id = _id(created_by_event_id)
    if child == parent:
        raise LineageEdgeError("self_edge")
    if parent_exists is not True:
        raise LineageEdgeError("parent_missing")
    kind_name = _choice(edge_type, _EDGE_TYPES, "bad_edge")
    state = _choice(edge_state, _STATES, "bad_state")
    _flag(computes_split, "sol_split")
    _flag(rewrites_history, "history_rewrite")
    edge_kind = "composition" if kind_name in _COMPOSITION else "commerce"
    return {
        "kind": "lineage_edge",
        "lineage_edge_id": edge_id,
        "child_asset_id": child,
        "parent_asset_id": parent,
        "edge_type": kind_name,
        "created_by_event_id": event_id,
        "edge_state": state,
        "edge_kind": edge_kind,
        "visible": True,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "computes_split": False,
        "rewrites_history": False,
    }
