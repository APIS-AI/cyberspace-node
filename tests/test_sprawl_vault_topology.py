import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_vault_topology import (
    ObservationError,
    check_vault_topology,
)


def _valid(**overrides):
    payload = {
        "deployment_id": "deploy-1",
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_vault_topology(**_valid(**overrides))
    assert caught.value.code == code


def test_accepted_separate_processes():
    result = check_vault_topology(**_valid())
    assert result == {
        "kind": "vault_topology",
        "readable": True,
        "stored": False,
        "distinct": True,
        "same_process": False,
        "deployment_id": "deploy-1",
    }


def test_accepted_same_process_roles_distinct():
    result = check_vault_topology(**_valid(same_process=True, roles_distinct=True))
    assert result == {
        "kind": "vault_topology",
        "readable": True,
        "stored": False,
        "distinct": True,
        "same_process": True,
        "deployment_id": "deploy-1",
    }


def test_bad_deployment():
    _expect("bad_deployment", deployment_id="")


def test_collapsed_roles():
    _expect("collapsed_roles", roles_distinct=False)


def test_redefines_authority():
    _expect("redefines_authority", world_redefines_authority=True)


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
        check_vault_topology("deploy-1")
