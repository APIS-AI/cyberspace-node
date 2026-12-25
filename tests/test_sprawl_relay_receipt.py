"""Observation checks for a relay receipt. Stores nothing."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_relay_receipt import ObservationError, check_relay_receipt


def _receipt(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "receipt_id": "rcpt-1",
        "receipt_nonce": "nonce-1",
        "relay_id": "relay-1",
        "relay_session_id": "sess-1",
        "destination_node_id": "node-1",
        "receipt_kind": "forwarded",
        "packet_count": 2,
        "byte_count": 128,
        "issued_at": "2026-10-07T00:00:00Z",
        "expires_at": "2026-10-08T00:00:00Z",
        "signature": "sig-1",
        "destination_accepted": True,
    }
    fields.update(overrides)
    return fields


def _expected(kind: str) -> dict[str, object]:
    return {
        "kind": "relay_receipt",
        "readable": True,
        "stored": False,
        "eligible_to_store": True,
        "receipt_kind": kind,
        "settles_token": False,
    }


def test_each_kind() -> None:
    for kind in ("forwarded", "accepted", "delivered", "session_closed"):
        result = check_relay_receipt(**_receipt(receipt_kind=kind))
        assert result == _expected(kind)
        assert "signature" not in result


def test_session_closed_without_acceptance() -> None:
    fields = _receipt(receipt_kind="session_closed")
    del fields["destination_accepted"]
    result = check_relay_receipt(**fields)
    assert result == _expected("session_closed")


def test_not_accepted() -> None:
    for kind in ("forwarded", "accepted", "delivered"):
        with pytest.raises(ObservationError) as caught:
            check_relay_receipt(**_receipt(receipt_kind=kind, destination_accepted=False))
        assert caught.value.code == "not_accepted"


def test_economics_flags() -> None:
    flags = (
        "token_mint",
        "staking",
        "slashing",
        "treasury_settlement",
        "reward",
        "on_chain_reputation",
    )
    for flag in flags:
        with pytest.raises(ObservationError) as caught:
            check_relay_receipt(**_receipt(**{flag: True}))
        assert caught.value.code == "deferred_economics"


def test_sol_flags() -> None:
    for flag in ("holds_sol", "writes_balance", "routes_sol"):
        with pytest.raises(ObservationError) as caught:
            check_relay_receipt(**_receipt(**{flag: True}))
        assert caught.value.code == flag


def test_bad_counts() -> None:
    samples = (
        ("packet_count", -1),
        ("byte_count", -5),
        ("packet_count", 1.0),
        ("byte_count", "8"),
        ("packet_count", True),
        ("byte_count", False),
        ("packet_count", None),
    )
    for field, value in samples:
        with pytest.raises(ObservationError) as caught:
            check_relay_receipt(**_receipt(**{field: value}))
        assert caught.value.code == "bad_count"


def test_zero_counts() -> None:
    result = check_relay_receipt(**_receipt(packet_count=0, byte_count=0))
    assert result == _expected("forwarded")


def test_positional_call_is_type_error() -> None:
    with pytest.raises(TypeError):
        check_relay_receipt("rcpt-1")  # type: ignore[misc]


def test_field_missing() -> None:
    with pytest.raises(ObservationError) as caught:
        check_relay_receipt(**_receipt(signature=""))
    assert caught.value.code == "field_missing"
    with pytest.raises(ObservationError) as caught:
        check_relay_receipt(**_receipt(relay_id=None))
    assert caught.value.code == "field_missing"


def test_bad_kind() -> None:
    with pytest.raises(ObservationError) as caught:
        check_relay_receipt(**_receipt(receipt_kind="settled"))
    assert caught.value.code == "bad_kind"


def test_store_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        check_relay_receipt(**_receipt(store=True))
    assert caught.value.code == "stores_receipt"
