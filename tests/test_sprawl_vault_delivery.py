import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_vault_delivery import (
    ObservationError,
    check_vault_delivery,
)


def _delivered(**overrides):
    payload = {
        "item_id": "item-1",
        "mode": "payload_delivered",
        "buyer_vault": True,
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_vault_delivery(**_delivered(**overrides))
    assert caught.value.code == code


def test_accept_delivered_buyer_vault():
    result = check_vault_delivery(**_delivered(bytes_migrate=True))
    assert result == {
        "kind": "vault_delivery",
        "readable": True,
        "stored": False,
        "settles_sol": False,
        "mode": "payload_delivered",
        "item_id": "item-1",
    }


def test_accept_delivered_temporary_custody():
    result = check_vault_delivery(
        **_delivered(buyer_vault=False, temporary_custody=True, bytes_migrate=False)
    )
    assert result == {
        "kind": "vault_delivery",
        "readable": True,
        "stored": False,
        "settles_sol": False,
        "mode": "payload_delivered",
        "item_id": "item-1",
    }


def test_accept_streamed_entitlement():
    result = check_vault_delivery(
        item_id="item-1",
        mode="payload_streamed",
        entitlement=True,
        bytes_migrate=False,
    )
    assert result == {
        "kind": "vault_delivery",
        "readable": True,
        "stored": False,
        "settles_sol": False,
        "mode": "payload_streamed",
        "item_id": "item-1",
    }


def test_bad_item():
    _expect("bad_item", item_id="")


def test_bad_mode():
    _expect("bad_mode", mode="handoff")


def test_merchant_forever():
    _expect("merchant_forever", merchant_forever=True)


def test_settles_sol():
    _expect("settles_sol", settles_sol=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_no_destination():
    _expect("no_destination", buyer_vault=False)


def test_no_entitlement():
    _expect("no_entitlement", mode="payload_streamed")


def test_streamed_bytes():
    _expect(
        "streamed_bytes",
        mode="payload_streamed",
        entitlement=True,
        bytes_migrate=True,
    )


def test_dishonest_claim():
    _expect("dishonest_claim", holds_sol=1)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_vault_delivery("item-1", "payload_delivered")
