import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_alh_decision import ObservationError, check_alh_decision

STATES = (
    "accepted_native",
    "accepted_translated",
    "accepted_portable_fallback",
    "accepted_declared_fallback",
    "rejected_revoked",
    "rejected_untrusted",
    "rejected_input_scope",
    "rejected_budget",
    "rejected_backend_invalid",
    "rejected_policy",
)


@pytest.mark.parametrize("state", STATES)
def test_accepts_listed_state(state):
    result = check_alh_decision(bundle_id="bundle-1", state=state)
    assert result == {
        "kind": "alh_decision",
        "readable": True,
        "stored": False,
        "state": state,
        "bundle_id": "bundle-1",
    }


def test_bad_state():
    with pytest.raises(ObservationError) as exc:
        check_alh_decision(bundle_id="bundle-1", state="not_a_state")
    assert exc.value.code == "bad_state"


def test_hidden_decision():
    with pytest.raises(ObservationError) as exc:
        check_alh_decision(
            bundle_id="bundle-1",
            state="accepted_native",
            observable=False,
        )
    assert exc.value.code == "hidden_decision"


def test_holds_sol():
    with pytest.raises(ObservationError) as exc:
        check_alh_decision(
            bundle_id="bundle-1",
            state="accepted_native",
            holds_sol=True,
        )
    assert exc.value.code == "holds_sol"


def test_writes_balance():
    with pytest.raises(ObservationError) as exc:
        check_alh_decision(
            bundle_id="bundle-1",
            state="accepted_native",
            writes_balance=True,
        )
    assert exc.value.code == "writes_balance"


def test_routes_sol():
    with pytest.raises(ObservationError) as exc:
        check_alh_decision(
            bundle_id="bundle-1",
            state="accepted_native",
            routes_sol=True,
        )
    assert exc.value.code == "routes_sol"


def test_dishonest_claim():
    with pytest.raises(ObservationError) as exc:
        check_alh_decision(
            bundle_id="bundle-1",
            state="accepted_native",
            holds_sol=1,
        )
    assert exc.value.code == "dishonest_claim"


def test_positional_call_raises_type_error():
    with pytest.raises(TypeError):
        check_alh_decision("bundle-1", "accepted_native")
