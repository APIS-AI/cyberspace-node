"""Observe one provenance root. Nothing is written.

protocol/specs/SPRAWL_LINEAGE_AND_PROVENANCE_SPEC_V1.md sections 5.3, 8, 10.1, 10.2, and 12.
One asset has one root. A destroyed asset stays queryable.
Lineage does not route SOL.
"""

from __future__ import annotations


class ProvenanceRootError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_ASSET_CLASSES = frozenset({"item_instance", "attached_good"})

_ROOT_TYPES = frozenset(
    {
        "minted",
        "crafted",
        "imported",
        "bridge_unwrapped",
        "attached_good_issued",
    }
)


def _id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ProvenanceRootError("id_missing")
    return value


def _choice(value: object, allowed: frozenset[str], code: str) -> str:
    if type(value) is not str or value not in allowed:
        raise ProvenanceRootError(code)
    return value


def check_provenance_root(
    *,
    asset_class: str,
    asset_id: str,
    root_event_id: str,
    root_type: str,
    existing_root: bool,
    destroyed: bool = False,
    root_kept: bool = True,
    computes_split: bool = False,
) -> dict[str, object]:
    """Accept one provenance root. The call stores nothing and routes no SOL."""
    kind = _choice(asset_class, _ASSET_CLASSES, "bad_asset")
    asset = _id(asset_id)
    event_id = _id(root_event_id)
    root = _choice(root_type, _ROOT_TYPES, "bad_root")
    if type(existing_root) is not bool or existing_root:
        raise ProvenanceRootError("second_root")
    if type(destroyed) is not bool or type(root_kept) is not bool:
        raise ProvenanceRootError("root_erased")
    if destroyed and not root_kept:
        raise ProvenanceRootError("root_erased")
    if type(computes_split) is not bool or computes_split:
        raise ProvenanceRootError("sol_split")
    return {
        "kind": "provenance_root",
        "event": "provenance.root_created",
        "asset_class": kind,
        "asset_id": asset,
        "root_event_id": event_id,
        "root_type": root,
        "one_root": True,
        "readable": True,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
