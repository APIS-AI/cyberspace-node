import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_shard_cost_origin import ObservationError, check_shard_cost_origin

SHARD_ID = "shard-1"

ACCEPT = {
    "kind": "shard_cost_origin",
    "readable": True,
    "stored": False,
    "client_measures": True,
    "shard_id": SHARD_ID,
}


def test_accept_exact_dict():
    assert check_shard_cost_origin(shard_id=SHARD_ID) == ACCEPT


def test_refuse_bad_shard():
    with pytest.raises(ObservationError) as caught:
        check_shard_cost_origin(shard_id="")
    assert caught.value.code == "bad_shard"


def test_refuse_measured_by_client():
    with pytest.raises(ObservationError) as caught:
        check_shard_cost_origin(shard_id=SHARD_ID, measured_by_client=False)
    assert caught.value.code == "creator_declared"


def test_refuse_creator_declared():
    with pytest.raises(ObservationError) as caught:
        check_shard_cost_origin(shard_id=SHARD_ID, creator_declared=True)
    assert caught.value.code == "creator_declared"


def test_refuse_network_budget():
    with pytest.raises(ObservationError) as caught:
        check_shard_cost_origin(shard_id=SHARD_ID, network_budget=True)
    assert caught.value.code == "network_budget"


def test_refuse_authoritative_cost():
    with pytest.raises(ObservationError) as caught:
        check_shard_cost_origin(shard_id=SHARD_ID, authoritative_cost=True)
    assert caught.value.code == "authoritative_cost"


def test_refuse_holds_sol():
    with pytest.raises(ObservationError) as caught:
        check_shard_cost_origin(shard_id=SHARD_ID, holds_sol=True)
    assert caught.value.code == "holds_sol"


def test_refuse_writes_balance():
    with pytest.raises(ObservationError) as caught:
        check_shard_cost_origin(shard_id=SHARD_ID, writes_balance=True)
    assert caught.value.code == "writes_balance"


def test_refuse_routes_sol():
    with pytest.raises(ObservationError) as caught:
        check_shard_cost_origin(shard_id=SHARD_ID, routes_sol=True)
    assert caught.value.code == "routes_sol"


def test_dishonest_claim():
    with pytest.raises(ObservationError) as caught:
        check_shard_cost_origin(shard_id=SHARD_ID, network_budget=0)
    assert caught.value.code == "dishonest_claim"


def test_positional_call_type_error():
    with pytest.raises(TypeError):
        check_shard_cost_origin(SHARD_ID)
