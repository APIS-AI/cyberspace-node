"""Observe one owner recall.

protocol/specs/SPRAWL_OWNERSHIP_AND_CUSTODY_SPEC_V1.md section 12.1.

Recall returns possession to an owner-side location and does not change
ownership. Recall is blocked only by an explicit active constraint, and a
block must name the record. This module writes nothing. It does not settle
a hold and it does not move SOL.
"""

from __future__ import annotations


class OwnerRecallError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_BLOCKERS = frozenset({"custody", "escrow", "lease", "wrap", "quarantine"})


def _id(value: object) -> str:
    if type(value) is not str or value == "":
        raise OwnerRecallError("id_missing")
    return value


def _refuse(value: object, code: str) -> None:
    if type(value) is not bool or value:
        raise OwnerRecallError(code)


def check_owner_recall(
    *,
    asset_ref: str,
    owner_subject_id: str,
    possessor_subject_id: str,
    owner_location_ref: str,
    blocker_kind: str,
    blocker_id: str,
    block_ends_at: object,
    owner_changed: bool,
    item_deleted: bool,
    holds_sol: bool,
    writes_balance: bool,
) -> dict[str, object]:
    """Return possession to the owner unless a named constraint blocks it."""
    _refuse(holds_sol, "holds_sol")
    _refuse(writes_balance, "server_balance")
    _refuse(item_deleted, "item_deleted")
    _refuse(owner_changed, "owner_unchanged")
    _id(asset_ref)
    owner = _id(owner_subject_id)
    location = _id(owner_location_ref)
    if type(possessor_subject_id) is not str:
        raise OwnerRecallError("id_missing")
    if type(blocker_kind) is not str:
        raise OwnerRecallError("bad_blocker")
    if blocker_kind == "":
        return {
            "kind": "owner_recall",
            "owner_subject_id": owner,
            "possessor_subject_id": owner,
            "location_ref": location,
            "recall_blocked": False,
            "blocker_kind": "",
            "blocker_id": "",
            "block_ends_at": None,
            "event": "owner_recall",
            "holds_sol": False,
            "writes_balance": False,
            "item_deleted": False,
        }
    if blocker_kind not in _BLOCKERS:
        raise OwnerRecallError("bad_blocker")
    if type(blocker_id) is not str or blocker_id == "":
        raise OwnerRecallError("blocker_unnamed")
    return {
        "kind": "owner_recall",
        "owner_subject_id": owner,
        "possessor_subject_id": possessor_subject_id,
        "location_ref": "",
        "recall_blocked": True,
        "blocker_kind": blocker_kind,
        "blocker_id": blocker_id,
        "block_ends_at": block_ends_at,
        "event": "",
        "holds_sol": False,
        "writes_balance": False,
        "item_deleted": False,
    }
