import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_vault_failure import (
    ObservationError,
    check_vault_failure,
)


def _valid(**overrides):
    payload = {
        "home_id": "home-1",
        "failure": "world",
        "recovery": "export",
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_vault_failure(**_valid(**overrides))
    assert caught.value.code == code


def _accepted(**overrides):
    payload = _valid(**overrides)
    result = check_vault_failure(**payload)
    assert result == {
        "kind": "vault_failure",
        "readable": True,
        "stored": False,
        "ownership_intact": True,
        "failure": payload["failure"],
        "recovery": payload["recovery"],
        "home_id": payload["home_id"],
    }


def test_accept_world_export():
    _accepted(failure="world", recovery="export")


def test_accept_vault_replication():
    _accepted(failure="vault", recovery="replication")


def test_accept_abuse_partner():
    _accepted(failure="abuse", recovery="partner")


def test_bad_home():
    _expect("bad_home", home_id="")


def test_bad_failure():
    _expect("bad_failure", failure="local")


def test_bad_recovery():
    _expect("bad_recovery", failure="world", recovery="local")


def test_destroys_inventory():
    _expect("destroys_inventory", destroys_canonical=True)


def test_steals_ownership():
    _expect("steals_ownership", steals_ownership=True)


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
        check_vault_failure("home-1", "world")
