"""Observe one provenance event. Nothing is stored.

protocol/specs/SPRAWL_LINEAGE_AND_PROVENANCE_SPEC_V1.md sections 4, 5.1, 7, and 12.
Composition lineage and commerce lineage stay separate. A root event is the
earliest known event for an item instance or an attached good.
Lineage does not route SOL and does not compute a split.
"""

from __future__ import annotations


class ProvenanceEventError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_ASSET_CLASSES = frozenset(
    {
        "item_instance",
        "attached_good",
    }
)

_COMPOSITION = frozenset(
    {
        "provenance.item_minted",
        "provenance.item_crafted",
        "provenance.item_destroyed",
        "provenance.attached_good_created",
        "provenance.attachment_created",
        "provenance.attachment_removed",
    }
)

_COMMERCE = frozenset(
    {
        "provenance.ownership_changed",
        "provenance.possession_changed",
        "provenance.control_changed",
        "provenance.custody_changed",
        "provenance.license_granted",
        "provenance.license_revoked",
        "provenance.license_expired",
        "provenance.market_sale_state_changed",
        "provenance.bridge_state_changed",
    }
)

_ROOT = "provenance.root_created"

_LINEAGE = {event: "composition" for event in _COMPOSITION}
_LINEAGE.update({event: "commerce" for event in _COMMERCE})
_LINEAGE[_ROOT] = "root"


def _id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ProvenanceEventError("id_missing")
    return value


def _choice(value: object, allowed: frozenset[str], code: str) -> str:
    if type(value) is not str or value not in allowed:
        raise ProvenanceEventError(code)
    return value


def _refuse_when_set(value: object, code: str) -> None:
    if type(value) is not bool or value:
        raise ProvenanceEventError(code)


def check_provenance_event(
    *,
    provenance_event_id: str,
    asset_class: str,
    asset_id: str,
    event_type: str,
    actor_subject_id: str,
    occurred_at: str,
    related_record_ref: str,
    computes_split: bool = False,
    rewrites_history: bool = False,
    destroyed: bool = False,
    history_kept: bool = True,
) -> dict[str, object]:
    """Accept one provenance event. The record is not stored and holds no balance."""
    event_id = _id(provenance_event_id)
    asset = _id(asset_id)
    actor = _id(actor_subject_id)
    when = _id(occurred_at)
    related = _id(related_record_ref)
    kind_asset = _choice(asset_class, _ASSET_CLASSES, "bad_asset")
    if type(event_type) is not str or event_type not in _LINEAGE:
        raise ProvenanceEventError("bad_event")
    _refuse_when_set(computes_split, "sol_split")
    _refuse_when_set(rewrites_history, "history_rewrite")
    if type(destroyed) is not bool or type(history_kept) is not bool:
        raise ProvenanceEventError("history_erased")
    if destroyed and not history_kept:
        raise ProvenanceEventError("history_erased")
    return {
        "provenance_event_id": event_id,
        "asset_class": kind_asset,
        "asset_id": asset,
        "event_type": event_type,
        "actor_subject_id": actor,
        "occurred_at": when,
        "related_record_ref": related,
        "lineage_kind": _LINEAGE[event_type],
        "computes_split": False,
        "rewrites_history": False,
        "destroyed": destroyed,
        "history_kept": history_kept,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
