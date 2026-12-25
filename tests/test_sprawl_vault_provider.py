import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_vault_provider import (
    ObservationError,
    check_vault_provider,
)


def _valid(**overrides):
    payload = {
        "provider_id": "provider-1",
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_vault_provider(**_valid(**overrides))
    assert caught.value.code == code


def test_accept_hosting_without_custody():
    result = check_vault_provider(**_valid(hosts_payload=True, explicit_custody=False))
    assert result == {
        "kind": "vault_provider",
        "readable": True,
        "stored": False,
        "owner": False,
        "provider_id": "provider-1",
        "explicit_custody": False,
    }


def test_accept_explicit_custody():
    result = check_vault_provider(**_valid(explicit_custody=True))
    assert result == {
        "kind": "vault_provider",
        "readable": True,
        "stored": False,
        "owner": False,
        "provider_id": "provider-1",
        "explicit_custody": True,
    }


def test_accept_records_without_hosted_bytes():
    result = check_vault_provider(**_valid(hosts_payload=False))
    assert result == {
        "kind": "vault_provider",
        "readable": True,
        "stored": False,
        "owner": False,
        "provider_id": "provider-1",
        "explicit_custody": False,
    }


def test_bad_provider():
    _expect("bad_provider", provider_id="")


def test_becomes_owner():
    _expect("becomes_owner", becomes_owner=True)


def test_unauthorized_transfer():
    _expect("unauthorized_transfer", transfers_without_authority=True)


def test_silent_erase():
    _expect("silent_erase", erases_history=True)


def test_remint():
    _expect("remint", remints=True)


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
        check_vault_provider("provider-1", True)
