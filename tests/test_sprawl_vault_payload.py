import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_vault_payload import (
    ObservationError,
    check_vault_payload,
)


_RECORDS = (
    "ownership_claim",
    "inventory_record",
    "payload_reference",
    "payload_bytes",
)


def _valid(**overrides):
    payload = {
        "record": "ownership_claim",
        "durable": True,
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_vault_payload(**_valid(**overrides))
    assert caught.value.code == code


def test_accepted_records():
    for record in _RECORDS:
        result = check_vault_payload(record=record, durable=True)
        assert result == {
            "kind": "vault_payload",
            "readable": True,
            "stored": False,
            "drm": False,
            "record": record,
            "durable": True,
        }


def test_payload_bytes_not_required_durable():
    result = check_vault_payload(record="payload_bytes", durable=False)
    assert result == {
        "kind": "vault_payload",
        "readable": True,
        "stored": False,
        "drm": False,
        "record": "payload_bytes",
        "durable": False,
    }


def test_bad_record():
    _expect("bad_record", record="chain_proof")


def test_not_durable():
    _expect("not_durable", record="ownership_claim", durable=False)


def test_hot_forever():
    _expect("hot_forever", hot_forever=True)


def test_perfect_drm():
    _expect("perfect_drm", perfect_drm=True)


def test_lineage_routes_sol():
    _expect("routes_sol", lineage_routes_sol=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", hot_forever=1)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_vault_payload("ownership_claim")
