import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_vault_class import (
    ObservationError,
    check_vault_class,
)


def _valid(**overrides):
    payload = {
        "vault_id": "vault-1",
        "vault_class": "private",
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_vault_class(**_valid(**overrides))
    assert caught.value.code == code


def _accepted(vault_class):
    result = check_vault_class(**_valid(vault_class=vault_class))
    assert result == {
        "kind": "vault_class",
        "readable": True,
        "stored": False,
        "owner": False,
        "vault_class": vault_class,
        "vault_id": "vault-1",
    }


def test_accept_private():
    _accepted("private")


def test_accept_merchant():
    _accepted("merchant")


def test_accept_public_commercial():
    _accepted("public_commercial")


def test_accept_partner():
    _accepted("partner")


def test_bad_vault():
    _expect("bad_vault", vault_id="")


def test_bad_class():
    _expect("bad_class", vault_class="custodial")


def test_merchant_forever():
    _expect("merchant_forever", forever_after_sale=True)


def test_becomes_owner():
    _expect("becomes_owner", becomes_owner=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", holds_sol=1)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_vault_class("vault-1", "private")
