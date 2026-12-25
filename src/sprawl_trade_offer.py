"""Observed offer that proposes a trade.

protocol/specs/SPRAWL_TRADE_AND_MARKET_SPEC_V1.md sections 4.2, 7.2, 11, and 12.
An offer proposes a transfer or trade under specific terms. Two parties may
exchange assets, payment, or both, and later accept. Accepting it does not
move SOL and does not change the owner. There is no internal balance. A
listed SOL price is terms, not a hold. Rejected and expired offers stay
visible. Expiry emits market.offer_expired so the record is visible. Section
11 does not name that event. This module writes nothing.
"""

from __future__ import annotations


class TradeOfferError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _text(value: object) -> str:
    if not isinstance(value, str) or value == "":
        raise TradeOfferError("id_missing")
    return value


def _assets(refs: object) -> list[str]:
    if not isinstance(refs, list):
        raise TradeOfferError("asset_missing")
    seen: set[str] = set()
    named: list[str] = []
    for item in refs:
        if not isinstance(item, str) or item == "":
            raise TradeOfferError("asset_missing")
        if item in seen:
            raise TradeOfferError("repeated_asset")
        seen.add(item)
        named.append(item)
    return named


def _refuse_balance(*, holds_sol: bool, writes_balance: bool) -> None:
    if holds_sol:
        raise TradeOfferError("holds_sol")
    if writes_balance:
        raise TradeOfferError("server_balance")


def _payment(payment: object, listed_price: object) -> int | None:
    if payment == "none":
        if listed_price is not None:
            raise TradeOfferError("price_on_unpriced_offer")
        return None
    if payment != "sol":
        raise TradeOfferError("invalid_payment")
    if type(listed_price) is not int or listed_price < 1:
        raise TradeOfferError("price_missing")
    return listed_price


def _window(created_at: object, expires_at: object) -> None:
    if (
        type(created_at) is not int
        or type(expires_at) is not int
        or expires_at <= created_at
    ):
        raise TradeOfferError("bad_time")


def _still_open(status: object, code: str) -> None:
    if status != "offer_open":
        raise TradeOfferError(code)


def _owner(owner_subject_id: str, offeror_subject_id: str) -> None:
    if owner_subject_id != offeror_subject_id:
        raise TradeOfferError("owner_changed")


def check_offer_open(
    *,
    offer_id: str,
    offeror_subject_id: str,
    counterparty_subject_id: str,
    offered_asset_refs: list[str],
    requested_asset_refs: list[str],
    payment: str,
    listed_price: int | None = None,
    status: str,
    created_at: int,
    expires_at: int,
    holds_sol: bool = False,
    writes_balance: bool = False,
) -> dict[str, object]:
    """Record an open offer. The price is terms. The owner stays the offeror."""
    _refuse_balance(holds_sol=holds_sol, writes_balance=writes_balance)
    offer = _text(offer_id)
    offeror = _text(offeror_subject_id)
    counterparty = _text(counterparty_subject_id)
    if offeror == counterparty:
        raise TradeOfferError("same_party")
    offered = _assets(offered_asset_refs)
    requested = _assets(requested_asset_refs)
    if len(offered) == 0 and len(requested) == 0:
        raise TradeOfferError("empty_offer")
    price = _payment(payment, listed_price)
    _window(created_at, expires_at)
    _still_open(status, "status_not_open")
    return {
        "kind": "offer_open",
        "offer_id": offer,
        "offeror_subject_id": offeror,
        "counterparty_subject_id": counterparty,
        "owner_subject_id": offeror,
        "offered_asset_refs": tuple(offered),
        "requested_asset_refs": tuple(requested),
        "payment": payment,
        "requested_payment_terms": payment,
        "listed_price": price,
        "status": "offer_open",
        "created_at": created_at,
        "expires_at": expires_at,
        "event": "market.offer_created",
        "holds_sol": False,
        "writes_balance": False,
        "moves_sol": False,
    }


def check_offer_accept(
    *,
    offer_id: str,
    from_status: str,
    owner_subject_id: str,
    offeror_subject_id: str,
    accepted_at: int,
    expires_at: int,
    moves_sol: bool = False,
    writes_balance: bool = False,
) -> dict[str, object]:
    """Accept an open offer. SOL does not move and the owner does not change."""
    if moves_sol:
        raise TradeOfferError("sol_not_moved")
    if writes_balance:
        raise TradeOfferError("server_balance")
    offer = _text(offer_id)
    owner = _text(owner_subject_id)
    offeror = _text(offeror_subject_id)
    _still_open(from_status, "not_open")
    if (
        type(accepted_at) is not int
        or type(expires_at) is not int
        or accepted_at >= expires_at
    ):
        raise TradeOfferError("expired")
    _owner(owner, offeror)
    return {
        "kind": "offer_accepted",
        "offer_id": offer,
        "offeror_subject_id": offeror,
        "owner_subject_id": offeror,
        "status": "offer_accepted",
        "accepted_at": accepted_at,
        "expires_at": expires_at,
        "event": "market.offer_accepted",
        "moves_sol": False,
        "holds_sol": False,
        "writes_balance": False,
        "deleted": False,
    }


def check_offer_reject(
    *,
    offer_id: str,
    from_status: str,
    owner_subject_id: str,
    offeror_subject_id: str,
    writes_balance: bool = False,
) -> dict[str, object]:
    """Reject an open offer. The record stays visible and the owner stays."""
    if writes_balance:
        raise TradeOfferError("server_balance")
    offer = _text(offer_id)
    owner = _text(owner_subject_id)
    offeror = _text(offeror_subject_id)
    _still_open(from_status, "not_open")
    _owner(owner, offeror)
    return {
        "kind": "offer_rejected",
        "offer_id": offer,
        "offeror_subject_id": offeror,
        "owner_subject_id": offeror,
        "status": "offer_rejected",
        "event": "market.offer_rejected",
        "deleted": False,
        "moves_sol": False,
        "holds_sol": False,
        "writes_balance": False,
    }


def check_offer_expire(
    *,
    offer_id: str,
    from_status: str,
    owner_subject_id: str,
    offeror_subject_id: str,
    now: int,
    expires_at: int,
) -> dict[str, object]:
    """Expire an open offer once now has reached expires_at. The record stays."""
    offer = _text(offer_id)
    owner = _text(owner_subject_id)
    offeror = _text(offeror_subject_id)
    _still_open(from_status, "not_open")
    _owner(owner, offeror)
    if type(now) is not int or type(expires_at) is not int or now < expires_at:
        raise TradeOfferError("not_expired")
    return {
        "kind": "offer_expired",
        "offer_id": offer,
        "offeror_subject_id": offeror,
        "owner_subject_id": offeror,
        "status": "offer_expired",
        "now": now,
        "expires_at": expires_at,
        "event": "market.offer_expired",
        "deleted": False,
        "moves_sol": False,
        "holds_sol": False,
        "writes_balance": False,
    }
