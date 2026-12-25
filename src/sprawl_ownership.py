"""Observe an ownership transfer.

protocol/specs/SPRAWL_OWNERSHIP_AND_CUSTODY_SPEC_V1.md sections 5.1, 7.1,
10.1, and 11.
A pending_transfer is not a SOL hold and not the buyer's
ownership. The item stays with the seller until the node has seen the
signature for the listed SOL price. There is no internal economy. Ownership
does not expire by timer. Revocation is not an ordinary transfer. This module
writes nothing, stores no signature, and keeps no balance.
"""

from __future__ import annotations


class OwnershipTransferError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_SUBJECT_TYPES = frozenset(
    {
        "canonical_identity",
        "local_actor",
        "service_principal",
    }
)

_STATES = frozenset({"active", "pending_transfer", "suspended"})


def _id(value: object, *, empty_ok: bool = False) -> str:
    if type(value) is not str or (value == "" and not empty_ok):
        raise OwnershipTransferError("id_missing")
    return value


def _flag(value: object, code: str) -> None:
    if type(value) is not bool or value:
        raise OwnershipTransferError(code)


def _mark(value: object) -> bool:
    if type(value) is not bool:
        raise OwnershipTransferError("bad_state")
    return value


def _view(
    *,
    event: str,
    ownership_id: str,
    asset_ref: str,
    owner_subject_id: str,
    owner_subject_type: str,
    prior_owner_subject_id: str,
    buyer_subject_id: str,
    acquired_via_event_id: str,
    acquired_at: int,
    record_state: str,
    prior_visible: bool,
    signature_seen: bool,
    direct_gift: bool,
) -> dict[str, object]:
    return {
        "kind": "ownership_transfer",
        "event": event,
        "ownership_id": ownership_id,
        "asset_ref": asset_ref,
        "owner_subject_id": owner_subject_id,
        "owner_subject_type": owner_subject_type,
        "prior_owner_subject_id": prior_owner_subject_id,
        "buyer_subject_id": buyer_subject_id,
        "acquired_via_event_id": acquired_via_event_id,
        "acquired_at": acquired_at,
        "record_state": record_state,
        "prior_visible": prior_visible,
        "signature_seen": signature_seen,
        "direct_gift": direct_gift,
        "holds_sol": False,
        "writes_balance": False,
    }


def check_ownership_transfer(
    *,
    ownership_id: str,
    asset_ref: str,
    owner_subject_id: str,
    owner_subject_type: str,
    prior_owner_subject_id: str,
    buyer_subject_id: str,
    acquired_via_event_id: str,
    acquired_at: int,
    record_state: str,
    prior_visible: bool,
    signature_seen: bool,
    direct_gift: bool,
    two_active: bool,
    holds_sol: bool,
    writes_balance: bool,
    timer_expired: bool,
) -> dict[str, object]:
    """Accept one ownership observation. The record keeps no balance."""
    _flag(timer_expired, "ownership_does_not_expire")
    _flag(holds_sol, "holds_sol")
    _flag(writes_balance, "server_balance")
    _flag(two_active, "two_active_owners")
    if type(record_state) is not str:
        raise OwnershipTransferError("bad_state")
    if record_state == "revoked":
        raise OwnershipTransferError("revocation_not_transfer")
    if record_state not in _STATES:
        raise OwnershipTransferError("bad_state")
    if type(owner_subject_type) is not str or owner_subject_type not in _SUBJECT_TYPES:
        raise OwnershipTransferError("bad_subject_type")
    ownership = _id(ownership_id)
    asset = _id(asset_ref)
    owner = _id(owner_subject_id)
    event_id = _id(acquired_via_event_id)
    prior = _id(prior_owner_subject_id, empty_ok=True)
    buyer = _id(buyer_subject_id, empty_ok=True)
    if type(acquired_at) is not int:
        raise OwnershipTransferError("bad_time")
    seen = _mark(signature_seen)
    gift = _mark(direct_gift)
    visible = _mark(prior_visible)
    if record_state == "pending_transfer":
        return _pending(
            ownership_id=ownership,
            asset_ref=asset,
            owner_subject_id=owner,
            owner_subject_type=owner_subject_type,
            prior_owner_subject_id=prior,
            buyer_subject_id=buyer,
            acquired_via_event_id=event_id,
            acquired_at=acquired_at,
            prior_visible=visible,
            signature_seen=seen,
            direct_gift=gift,
        )
    if record_state == "suspended":
        return _suspended(
            ownership_id=ownership,
            asset_ref=asset,
            owner_subject_id=owner,
            owner_subject_type=owner_subject_type,
            prior_owner_subject_id=prior,
            buyer_subject_id=buyer,
            acquired_via_event_id=event_id,
            acquired_at=acquired_at,
            prior_visible=visible,
            signature_seen=seen,
            direct_gift=gift,
        )
    return _active(
        ownership_id=ownership,
        asset_ref=asset,
        owner_subject_id=owner,
        owner_subject_type=owner_subject_type,
        prior_owner_subject_id=prior,
        buyer_subject_id=buyer,
        acquired_via_event_id=event_id,
        acquired_at=acquired_at,
        prior_visible=visible,
        signature_seen=seen,
        direct_gift=gift,
    )


def _pending(
    *,
    ownership_id: str,
    asset_ref: str,
    owner_subject_id: str,
    owner_subject_type: str,
    prior_owner_subject_id: str,
    buyer_subject_id: str,
    acquired_via_event_id: str,
    acquired_at: int,
    prior_visible: bool,
    signature_seen: bool,
    direct_gift: bool,
) -> dict[str, object]:
    """Pending keeps the seller. The buyer is not the owner. This is not a credit."""
    if buyer_subject_id == "":
        raise OwnershipTransferError("id_missing")
    if owner_subject_id == buyer_subject_id:
        raise OwnershipTransferError("pending_is_buyer")
    if prior_owner_subject_id != "" and owner_subject_id != prior_owner_subject_id:
        raise OwnershipTransferError("pending_moved_owner")
    if signature_seen:
        raise OwnershipTransferError("pending_signature")
    if direct_gift:
        raise OwnershipTransferError("bad_state")
    return _view(
        event="ownership_pending",
        ownership_id=ownership_id,
        asset_ref=asset_ref,
        owner_subject_id=owner_subject_id,
        owner_subject_type=owner_subject_type,
        prior_owner_subject_id=prior_owner_subject_id,
        buyer_subject_id=buyer_subject_id,
        acquired_via_event_id=acquired_via_event_id,
        acquired_at=acquired_at,
        record_state="pending_transfer",
        prior_visible=prior_visible,
        signature_seen=False,
        direct_gift=False,
    )


def _suspended(
    *,
    ownership_id: str,
    asset_ref: str,
    owner_subject_id: str,
    owner_subject_type: str,
    prior_owner_subject_id: str,
    buyer_subject_id: str,
    acquired_via_event_id: str,
    acquired_at: int,
    prior_visible: bool,
    signature_seen: bool,
    direct_gift: bool,
) -> dict[str, object]:
    if buyer_subject_id != "":
        raise OwnershipTransferError("suspended_has_buyer")
    if prior_owner_subject_id == "" or owner_subject_id != prior_owner_subject_id:
        raise OwnershipTransferError("suspended_moved_owner")
    if signature_seen or direct_gift:
        raise OwnershipTransferError("bad_state")
    return _view(
        event="ownership_suspended",
        ownership_id=ownership_id,
        asset_ref=asset_ref,
        owner_subject_id=owner_subject_id,
        owner_subject_type=owner_subject_type,
        prior_owner_subject_id=prior_owner_subject_id,
        buyer_subject_id="",
        acquired_via_event_id=acquired_via_event_id,
        acquired_at=acquired_at,
        record_state="suspended",
        prior_visible=prior_visible,
        signature_seen=False,
        direct_gift=False,
    )


def _active(
    *,
    ownership_id: str,
    asset_ref: str,
    owner_subject_id: str,
    owner_subject_type: str,
    prior_owner_subject_id: str,
    buyer_subject_id: str,
    acquired_via_event_id: str,
    acquired_at: int,
    prior_visible: bool,
    signature_seen: bool,
    direct_gift: bool,
) -> dict[str, object]:
    if prior_owner_subject_id == "" and buyer_subject_id == "":
        if signature_seen or direct_gift or prior_visible:
            raise OwnershipTransferError("bad_state")
        return _view(
            event="ownership_opened",
            ownership_id=ownership_id,
            asset_ref=asset_ref,
            owner_subject_id=owner_subject_id,
            owner_subject_type=owner_subject_type,
            prior_owner_subject_id="",
            buyer_subject_id="",
            acquired_via_event_id=acquired_via_event_id,
            acquired_at=acquired_at,
            record_state="active",
            prior_visible=False,
            signature_seen=False,
            direct_gift=False,
        )
    if prior_owner_subject_id == "" or buyer_subject_id == "":
        raise OwnershipTransferError("id_missing")
    if not prior_visible:
        raise OwnershipTransferError("history_hidden")
    if direct_gift and signature_seen:
        raise OwnershipTransferError("gift_has_signature")
    if direct_gift:
        if owner_subject_id != buyer_subject_id:
            raise OwnershipTransferError("owner_not_buyer")
        return _view(
            event="ownership_transferred",
            ownership_id=ownership_id,
            asset_ref=asset_ref,
            owner_subject_id=owner_subject_id,
            owner_subject_type=owner_subject_type,
            prior_owner_subject_id=prior_owner_subject_id,
            buyer_subject_id=buyer_subject_id,
            acquired_via_event_id=acquired_via_event_id,
            acquired_at=acquired_at,
            record_state="active",
            prior_visible=True,
            signature_seen=False,
            direct_gift=True,
        )
    if not signature_seen:
        raise OwnershipTransferError("signature_absent")
    if owner_subject_id != buyer_subject_id:
        raise OwnershipTransferError("owner_not_buyer")
    return _view(
        event="ownership_transferred",
        ownership_id=ownership_id,
        asset_ref=asset_ref,
        owner_subject_id=owner_subject_id,
        owner_subject_type=owner_subject_type,
        prior_owner_subject_id=prior_owner_subject_id,
        buyer_subject_id=buyer_subject_id,
        acquired_via_event_id=acquired_via_event_id,
        acquired_at=acquired_at,
        record_state="active",
        prior_visible=True,
        signature_seen=True,
        direct_gift=False,
    )
