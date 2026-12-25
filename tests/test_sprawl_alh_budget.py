import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_alh_budget import ObservationError, check_alh_budget


def _call(**overrides):
    params = {
        "bundle_id": "bundle-1",
        "backend": "cpu",
        "tick_rate": "1",
        "time_slice": 1,
        "memory_budget": 1,
        "concurrency": 1,
    }
    params.update(overrides)
    return check_alh_budget(**params)


def _code(exc_info):
    return exc_info.value.code


def test_acceptance():
    observed = _call()
    assert observed == {
        "kind": "alh_budget",
        "readable": True,
        "stored": False,
        "governor_grants": True,
        "premium_baseline": False,
        "bundle_id": "bundle-1",
    }


def test_bad_budget_zero_int():
    with pytest.raises(ObservationError) as exc_info:
        _call(time_slice=0)
    assert _code(exc_info) == "bad_budget"


def test_bad_budget_bool_used_as_int():
    with pytest.raises(ObservationError) as exc_info:
        _call(memory_budget=True)
    assert _code(exc_info) == "bad_budget"


def test_not_requested():
    with pytest.raises(ObservationError) as exc_info:
        _call(requested=False)
    assert _code(exc_info) == "not_requested"


def test_bundle_grants():
    with pytest.raises(ObservationError) as exc_info:
        _call(granted_by_governor=False)
    assert _code(exc_info) == "bundle_grants"


def test_claims_hardware():
    with pytest.raises(ObservationError) as exc_info:
        _call(claims_hardware=True)
    assert _code(exc_info) == "claims_hardware"


def test_premium_baseline():
    with pytest.raises(ObservationError) as exc_info:
        _call(premium_required=True)
    assert _code(exc_info) == "premium_baseline"


def test_holds_sol():
    with pytest.raises(ObservationError) as exc_info:
        _call(holds_sol=True)
    assert _code(exc_info) == "holds_sol"


def test_writes_balance():
    with pytest.raises(ObservationError) as exc_info:
        _call(writes_balance=True)
    assert _code(exc_info) == "writes_balance"


def test_routes_sol():
    with pytest.raises(ObservationError) as exc_info:
        _call(routes_sol=True)
    assert _code(exc_info) == "routes_sol"


def test_dishonest_claim_on_flag():
    with pytest.raises(ObservationError) as exc_info:
        _call(claims_hardware=1)
    assert _code(exc_info) == "dishonest_claim"


def test_positional_call_raises_type_error():
    with pytest.raises(TypeError):
        check_alh_budget("bundle-1", "cpu", "1", 1, 1, 1)
