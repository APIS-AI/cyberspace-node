from __future__ import annotations

import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_trade_offer as offer


def _open(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "offer_id": "offer-1",
        "offeror_subject_id": "alice",
        "counterparty_subject_id": "bob",
        "offered_asset_refs": ["sword"],
        "requested_asset_refs": ["shield"],
        "payment": "none",
        "status": "offer_open",
        "created_at": 10,
        "expires_at": 20,
    }
    payload.update(overrides)
    return offer.check_offer_open(**payload)


def _refuses(code: str, **overrides: object) -> None:
    try:
        _open(**overrides)
    except offer.TradeOfferError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _accept(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "offer_id": "offer-1",
        "from_status": "offer_open",
        "owner_subject_id": "alice",
        "offeror_subject_id": "alice",
        "accepted_at": 15,
        "expires_at": 20,
    }
    payload.update(overrides)
    return offer.check_offer_accept(**payload)


def test_open_with_assets_only() -> None:
    seen = _open(requested_asset_refs=[])
    assert seen["kind"] == "offer_open"
    assert seen["status"] == "offer_open"
    assert seen["event"] == "market.offer_created"
    assert seen["owner_subject_id"] == "alice"
    assert seen["offeror_subject_id"] == "alice"
    assert seen["payment"] == "none"
    assert seen["listed_price"] is None
    assert seen["holds_sol"] is False
    assert seen["writes_balance"] is False
    assert seen["moves_sol"] is False
    assert seen["offered_asset_refs"] == ("sword",)
    assert seen["requested_asset_refs"] == ()
    asked = _open(offered_asset_refs=[], requested_asset_refs=["shield"])
    assert asked["requested_asset_refs"] == ("shield",)
    assert asked["holds_sol"] is False


def test_open_with_a_sol_price_that_is_not_a_balance() -> None:
    seen = _open(payment="sol", listed_price=5)
    assert seen["kind"] == "offer_open"
    assert seen["payment"] == "sol"
    assert seen["listed_price"] == 5
    assert seen["holds_sol"] is False
    assert seen["writes_balance"] is False
    assert seen["moves_sol"] is False
    assert seen["owner_subject_id"] == "alice"
    assert seen["event"] == "market.offer_created"


def test_same_party_refused() -> None:
    _refuses("same_party", counterparty_subject_id="alice")


def test_accept_does_not_move_sol_or_the_owner() -> None:
    seen = _accept()
    assert seen["kind"] == "offer_accepted"
    assert seen["status"] == "offer_accepted"
    assert seen["event"] == "market.offer_accepted"
    assert seen["owner_subject_id"] == "alice"
    assert seen["offeror_subject_id"] == "alice"
    assert seen["moves_sol"] is False
    assert seen["holds_sol"] is False
    assert seen["writes_balance"] is False
    try:
        _accept(moves_sol=True)
    except offer.TradeOfferError as exc:
        assert exc.code == "sol_not_moved"
    else:
        raise AssertionError("sol_not_moved")
    try:
        _accept(writes_balance=True)
    except offer.TradeOfferError as exc:
        assert exc.code == "server_balance"
    else:
        raise AssertionError("server_balance")
    try:
        _accept(owner_subject_id="bob")
    except offer.TradeOfferError as exc:
        assert exc.code == "owner_changed"
    else:
        raise AssertionError("owner_changed")


def test_accept_at_expiry_refused() -> None:
    try:
        _accept(accepted_at=20)
    except offer.TradeOfferError as exc:
        assert exc.code == "expired"
    else:
        raise AssertionError("expired")


def test_reject_stays_visible() -> None:
    seen = offer.check_offer_reject(
        offer_id="offer-1",
        from_status="offer_open",
        owner_subject_id="alice",
        offeror_subject_id="alice",
    )
    assert seen["status"] == "offer_rejected"
    assert seen["event"] == "market.offer_rejected"
    assert seen["deleted"] is False
    assert seen["owner_subject_id"] == "alice"
    assert seen["holds_sol"] is False
    assert seen["writes_balance"] is False


def test_expire_before_the_time_is_refused() -> None:
    try:
        offer.check_offer_expire(
            offer_id="offer-1",
            from_status="offer_open",
            owner_subject_id="alice",
            offeror_subject_id="alice",
            now=19,
            expires_at=20,
        )
    except offer.TradeOfferError as exc:
        assert exc.code == "not_expired"
    else:
        raise AssertionError("not_expired")
    seen = offer.check_offer_expire(
        offer_id="offer-1",
        from_status="offer_open",
        owner_subject_id="alice",
        offeror_subject_id="alice",
        now=20,
        expires_at=20,
    )
    assert seen["status"] == "offer_expired"
    assert seen["event"] == "market.offer_expired"
    assert seen["deleted"] is False
    assert seen["owner_subject_id"] == "alice"


def test_source_has_no_sqlite() -> None:
    source = (NODE / "src" / "sprawl_trade_offer.py").read_text()
    assert "sqlite" not in source
