"""Observe a listing record.

protocol/specs/SPRAWL_TRADE_AND_MARKET_SPEC_V1.md sections 4.1, 11, 12, and 15.
A listing names assets, a seller, a payment, and a window. Opening it emits
market.listing_created. Cancelling it emits market.listing_cancelled and the
record stays visible. The owner stays the seller. This module does not hand
an item over, store a signature, hold a price, or keep a balance. Section 15
says the sale record stores the signature. The fee program is a different
module.
"""

from __future__ import annotations

import re


_ADDRESS = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")


class TradeListingError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _name(value: object, code: str) -> str:
    if not isinstance(value, str) or value == "":
        raise TradeListingError(code)
    return value


def _assets(asset_refs: object) -> tuple[str, ...]:
    if type(asset_refs) is not list or len(asset_refs) == 0:
        raise TradeListingError("asset_missing")
    seen: set[str] = set()
    cleaned: list[str] = []
    for item in asset_refs:
        if not isinstance(item, str) or item == "":
            raise TradeListingError("asset_missing")
        if item in seen:
            raise TradeListingError("repeated_asset")
        seen.add(item)
        cleaned.append(item)
    return tuple(cleaned)


def _times(*, created_at: object, expires_at: object) -> tuple[int, int]:
    if (
        type(created_at) is not int
        or type(expires_at) is not int
        or expires_at <= created_at
    ):
        raise TradeListingError("bad_time")
    return created_at, expires_at


def _payment(
    *,
    payment: object,
    listed_price: object,
    listing_wallet: object,
    identity_wallet: object,
) -> tuple[str, int | None, str | None]:
    if payment == "none":
        if listed_price is not None or listing_wallet is not None:
            raise TradeListingError("price_on_unpriced_listing")
        return "none", None, None
    if payment != "sol":
        raise TradeListingError("invalid_payment")
    if type(listed_price) is not int or listed_price < 1:
        raise TradeListingError("price_not_positive")
    if not isinstance(listing_wallet, str) or _ADDRESS.fullmatch(listing_wallet) is None:
        raise TradeListingError("invalid_wallet")
    if identity_wallet is not None and listing_wallet == identity_wallet:
        raise TradeListingError("identity_wallet")
    return "sol", listed_price, listing_wallet


def _refuse_open(
    *,
    holds_price: bool,
    writes_balance: bool,
    stores_signature: bool,
) -> None:
    if holds_price:
        raise TradeListingError("price_held")
    if writes_balance:
        raise TradeListingError("server_balance")
    if stores_signature:
        raise TradeListingError("signature_not_on_listing")


def check_listing_open(
    *,
    listing_id: str,
    seller_subject_id: str,
    asset_refs: list[str],
    payment: str,
    listed_price: int | None = None,
    listing_wallet: str | None = None,
    identity_wallet: str | None = None,
    status: str,
    created_at: int,
    expires_at: int,
    holds_price: bool = False,
    writes_balance: bool = False,
    stores_signature: bool = False,
) -> dict[str, object]:
    """Accept one open listing. The price is a number on the record, not a hold."""
    _refuse_open(
        holds_price=holds_price,
        writes_balance=writes_balance,
        stores_signature=stores_signature,
    )
    listing = _name(listing_id, "listing_missing")
    seller = _name(seller_subject_id, "seller_missing")
    assets = _assets(asset_refs)
    if status != "listing_open":
        raise TradeListingError("status_not_open")
    opened_at, closes_at = _times(created_at=created_at, expires_at=expires_at)
    kind, price, wallet = _payment(
        payment=payment,
        listed_price=listed_price,
        listing_wallet=listing_wallet,
        identity_wallet=identity_wallet,
    )
    return {
        "kind": "listing_open",
        "listing_id": listing,
        "seller_subject_id": seller,
        "owner_subject_id": seller,
        "asset_refs": assets,
        "payment": kind,
        "listed_price": price,
        "listing_wallet": wallet,
        "status": "listing_open",
        "created_at": opened_at,
        "expires_at": closes_at,
        "event": "market.listing_created",
        "holds_sol": False,
        "holds_price": False,
        "writes_balance": False,
    }


def check_listing_cancel(
    *,
    listing_id: str,
    seller_subject_id: str,
    from_status: str,
    owner_subject_id: str,
    hands_item_over: bool = False,
    writes_balance: bool = False,
    holds_price: bool = False,
) -> dict[str, object]:
    """Cancel stays on the record. The item stays with the seller."""
    if hands_item_over:
        raise TradeListingError("item_stays")
    if writes_balance:
        raise TradeListingError("server_balance")
    if holds_price:
        raise TradeListingError("price_held")
    listing = _name(listing_id, "listing_missing")
    seller = _name(seller_subject_id, "seller_missing")
    if from_status != "listing_open":
        raise TradeListingError("not_open")
    if owner_subject_id != seller:
        raise TradeListingError("owner_changed")
    return {
        "kind": "listing_cancelled",
        "listing_id": listing,
        "seller_subject_id": seller,
        "owner_subject_id": seller,
        "status": "listing_cancelled",
        "event": "market.listing_cancelled",
        "deleted": False,
        "hands_item_over": False,
        "holds_sol": False,
        "holds_price": False,
        "writes_balance": False,
    }
