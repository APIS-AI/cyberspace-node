from __future__ import annotations

import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_trade_listing as listing


SELLER = "seller-1"
OTHER = "seller-2"
IDENTITY = "2" * 32
WALLET = "3" * 32
PRICE = 1001


def _open(**overrides: object) -> dict[str, object]:
    payload = {
        "listing_id": "list-1",
        "seller_subject_id": SELLER,
        "asset_refs": ["chair"],
        "payment": "none",
        "status": "listing_open",
        "created_at": 1_000,
        "expires_at": 2_000,
    }
    payload.update(overrides)
    return listing.check_listing_open(**payload)


def _sol(**overrides: object) -> dict[str, object]:
    payload = {
        "payment": "sol",
        "listed_price": PRICE,
        "listing_wallet": WALLET,
        "identity_wallet": IDENTITY,
    }
    payload.update(overrides)
    return _open(**payload)


def _cancel(**overrides: object) -> dict[str, object]:
    payload = {
        "listing_id": "list-1",
        "seller_subject_id": SELLER,
        "from_status": "listing_open",
        "owner_subject_id": SELLER,
    }
    payload.update(overrides)
    return listing.check_listing_cancel(**payload)


def _refuses(code: str, **overrides: object) -> None:
    try:
        _open(**overrides)
    except listing.TradeListingError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_an_unpriced_listing_opens_and_names_no_wallet() -> None:
    opened = _open()
    assert opened == {
        "kind": "listing_open",
        "listing_id": "list-1",
        "seller_subject_id": SELLER,
        "owner_subject_id": SELLER,
        "asset_refs": ("chair",),
        "payment": "none",
        "listed_price": None,
        "listing_wallet": None,
        "status": "listing_open",
        "created_at": 1_000,
        "expires_at": 2_000,
        "event": "market.listing_created",
        "holds_sol": False,
        "holds_price": False,
        "writes_balance": False,
    }
    assert opened["listing_wallet"] is None
    assert opened["listed_price"] is None


def test_a_sol_listing_records_the_price_and_the_listing_wallet() -> None:
    opened = _sol(asset_refs=["chair", "lamp"])
    assert opened["kind"] == "listing_open"
    assert opened["payment"] == "sol"
    assert opened["listed_price"] == PRICE
    assert opened["listing_wallet"] == WALLET
    assert opened["asset_refs"] == ("chair", "lamp")
    assert opened["owner_subject_id"] == SELLER
    assert opened["event"] == "market.listing_created"
    assert opened["holds_sol"] is False
    assert opened["writes_balance"] is False
    assert "signature" not in opened
    _refuses("price_not_positive", payment="sol", listing_wallet=WALLET)
    _refuses("price_not_positive", payment="sol", listed_price=0, listing_wallet=WALLET)
    _refuses("invalid_wallet", payment="sol", listed_price=PRICE, listing_wallet=None)
    _refuses("invalid_wallet", payment="sol", listed_price=PRICE, listing_wallet="0" * 32)
    _refuses("price_on_unpriced_listing", listed_price=PRICE)
    _refuses("price_on_unpriced_listing", listing_wallet=WALLET)
    _refuses("invalid_payment", payment="gift")
    _refuses("signature_not_on_listing", stores_signature=True)
    _refuses("server_balance", writes_balance=True)
    _refuses("status_not_open", status="listing_cancelled")
    _refuses("asset_missing", asset_refs="chair")
    _refuses("asset_missing", asset_refs=[])
    _refuses("listing_missing", listing_id="")
    _refuses("seller_missing", seller_subject_id="")


def test_the_identity_wallet_cannot_be_the_listing_wallet() -> None:
    _refuses(
        "identity_wallet",
        payment="sol",
        listed_price=PRICE,
        listing_wallet=IDENTITY,
        identity_wallet=IDENTITY,
    )
    opened = _sol()
    assert opened["listing_wallet"] == WALLET
    assert opened["listing_wallet"] != IDENTITY


def test_a_repeated_asset_a_bad_time_and_a_held_price_are_refused() -> None:
    _refuses("repeated_asset", asset_refs=["chair", "chair"])
    _refuses("bad_time", expires_at=1_000)
    _refuses("bad_time", created_at=2_000, expires_at=1_000)
    _refuses("bad_time", created_at=True, expires_at=2_000)
    _refuses("price_held", holds_price=True)


def test_cancel_from_open_keeps_the_seller_and_does_not_hand_the_item_over() -> None:
    cancelled = _cancel()
    assert cancelled == {
        "kind": "listing_cancelled",
        "listing_id": "list-1",
        "seller_subject_id": SELLER,
        "owner_subject_id": SELLER,
        "status": "listing_cancelled",
        "event": "market.listing_cancelled",
        "deleted": False,
        "hands_item_over": False,
        "holds_sol": False,
        "holds_price": False,
        "writes_balance": False,
    }
    try:
        _cancel(hands_item_over=True)
    except listing.TradeListingError as exc:
        assert exc.code == "item_stays"
    else:
        raise AssertionError("item_stays")
    try:
        _cancel(owner_subject_id=OTHER)
    except listing.TradeListingError as exc:
        assert exc.code == "owner_changed"
    else:
        raise AssertionError("owner_changed")
    try:
        _cancel(writes_balance=True)
    except listing.TradeListingError as exc:
        assert exc.code == "server_balance"
    else:
        raise AssertionError("server_balance")
    try:
        _cancel(holds_price=True)
    except listing.TradeListingError as exc:
        assert exc.code == "price_held"
    else:
        raise AssertionError("price_held")


def test_cancel_from_any_other_status_is_refused() -> None:
    for status in ("listing_cancelled", "sold", "", None):
        try:
            _cancel(from_status=status)
        except listing.TradeListingError as exc:
            assert exc.code == "not_open"
        else:
            raise AssertionError(status)


def test_the_module_source_contains_no_sqlite_and_no_solana_import() -> None:
    source = (NODE / "src" / "sprawl_trade_listing.py").read_text(encoding="utf-8").lower()
    assert "sqlite" not in source
    assert "import solana" not in source
    assert "from solana" not in source
