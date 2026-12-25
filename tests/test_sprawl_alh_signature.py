import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_alh_signature import ObservationError, check_alh_signature


def test_acceptance():
    observed = check_alh_signature(bundle_id="bundle-1")
    assert observed == {
        "kind": "alh_signature",
        "readable": True,
        "stored": False,
        "signed": True,
        "universal_trust": False,
        "bundle_id": "bundle-1",
    }


def test_unsigned():
    with pytest.raises(ObservationError) as caught:
        check_alh_signature(bundle_id="bundle-1", signed=False)
    assert caught.value.code == "unsigned"


def test_bad_signature():
    with pytest.raises(ObservationError) as caught:
        check_alh_signature(bundle_id="bundle-1", manifest_signature=False)
    assert caught.value.code == "bad_signature"


def test_hash_mismatch():
    with pytest.raises(ObservationError) as caught:
        check_alh_signature(bundle_id="bundle-1", hashes_match=False)
    assert caught.value.code == "hash_mismatch"


def test_creator_inactive():
    with pytest.raises(ObservationError) as caught:
        check_alh_signature(bundle_id="bundle-1", creator_key_active=False)
    assert caught.value.code == "creator_inactive"


def test_universal_trust():
    with pytest.raises(ObservationError) as caught:
        check_alh_signature(bundle_id="bundle-1", universally_trusted=True)
    assert caught.value.code == "universal_trust"


def test_holds_sol():
    with pytest.raises(ObservationError) as caught:
        check_alh_signature(bundle_id="bundle-1", holds_sol=True)
    assert caught.value.code == "holds_sol"


def test_writes_balance():
    with pytest.raises(ObservationError) as caught:
        check_alh_signature(bundle_id="bundle-1", writes_balance=True)
    assert caught.value.code == "writes_balance"


def test_routes_sol():
    with pytest.raises(ObservationError) as caught:
        check_alh_signature(bundle_id="bundle-1", routes_sol=True)
    assert caught.value.code == "routes_sol"


def test_dishonest_claim():
    with pytest.raises(ObservationError) as caught:
        check_alh_signature(bundle_id="bundle-1", signed=1)
    assert caught.value.code == "dishonest_claim"


def test_positional_call_raises_type_error():
    with pytest.raises(TypeError):
        check_alh_signature("bundle-1")
