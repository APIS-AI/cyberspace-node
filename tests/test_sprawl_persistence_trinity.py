import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_persistence_trinity import (
    ObservationError,
    check_persistence_trinity,
)


def _valid(**overrides):
    payload = {
        "subject_id": "asset-1",
        "layer": "registry",
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_persistence_trinity(**_valid(**overrides))
    assert caught.value.code == code


def _accepted(layer, **overrides):
    result = check_persistence_trinity(**_valid(layer=layer, **overrides))
    assert result == {
        "kind": "persistence_trinity",
        "readable": True,
        "stored": False,
        "layer": layer,
        "subject_id": "asset-1",
    }
    assert "balance" not in result
    return result


def test_accept_registry():
    _accepted("registry", canonical_ownership=True)


def test_accept_vault():
    _accepted(
        "vault",
        stores_payload_bytes=True,
        becomes_owner=False,
        canonical_ownership=False,
        hosts_payload=True,
    )


def test_accept_world():
    _accepted("world", canonical_ownership=False, stores_payload_bytes=False)


def test_accept_settlement():
    _accepted(
        "settlement",
        canonical_ownership=True,
        hosts_payload=False,
        holds_sol=False,
        stores_payload_bytes=False,
    )


def test_bad_subject():
    _expect("bad_subject", subject_id="")


def test_bad_layer():
    _expect("bad_layer", layer="chain")


def test_registry_stores_payload_bytes():
    _expect("payload_bytes", layer="registry", stores_payload_bytes=True)


def test_registry_hosts_payload():
    _expect("payload_bytes", layer="registry", hosts_payload=True)


def test_vault_becomes_owner():
    _expect("becomes_owner", layer="vault", becomes_owner=True)


def test_world_canonical():
    _expect("world_canonical", layer="world", canonical_ownership=True)


def test_settlement_hosts_payload():
    _expect("hosts_payload", layer="settlement", hosts_payload=True)


def test_world_stores_payload_bytes():
    _expect("payload_bytes", layer="world", stores_payload_bytes=True)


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
        check_persistence_trinity("asset-1", "registry")
