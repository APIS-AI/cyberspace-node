import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_vault_role import (
    ObservationError,
    check_vault_role,
)


def _valid(**overrides):
    payload = {
        "vault_id": "vault-1",
        "role": "vault",
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_vault_role(**_valid(**overrides))
    assert caught.value.code == code


def test_accept_vault_canonical_home():
    result = check_vault_role(**_valid(canonical_home=True))
    assert result == {
        "kind": "vault_role",
        "readable": True,
        "stored": False,
        "owner": False,
        "role": "vault",
        "vault_id": "vault-1",
    }


def test_accept_world():
    result = check_vault_role(
        **_valid(vault_id="world-1", role="world", canonical_home=False)
    )
    assert result == {
        "kind": "vault_role",
        "readable": True,
        "stored": False,
        "owner": False,
        "role": "world",
        "vault_id": "world-1",
    }


def test_bad_vault():
    _expect("bad_vault", vault_id="")
    _expect("bad_vault", vault_id=None)
    _expect("bad_vault", vault_id=1)


def test_bad_role():
    for role in ("", None, "client", "node", "Vault", "WORLD"):
        _expect("bad_role", role=role)


def test_becomes_owner():
    _expect("becomes_owner", becomes_owner=True)


def test_world_home():
    _expect("world_home", role="world", canonical_home=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    flags = (
        "becomes_owner",
        "canonical_home",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    )
    for flag in flags:
        _expect("dishonest_claim", **{flag: 1})


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_vault_role("vault-1", "vault")
