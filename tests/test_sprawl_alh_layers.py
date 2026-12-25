import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_alh_layers import ObservationError, check_alh_layers


def test_reject_one_backend_keeps_family():
    result = check_alh_layers(bundle_id="bundle-1", reject_one_backend=True)
    assert result["family_kept"] is True
    assert result == {
        "kind": "alh_layers",
        "readable": True,
        "stored": False,
        "layers": 3,
        "family_kept": True,
        "bundle_id": "bundle-1",
    }


def test_missing_layer_manifest():
    with pytest.raises(ObservationError) as caught:
        check_alh_layers(bundle_id="bundle-1", has_manifest=False)
    assert caught.value.code == "missing_layer"


def test_missing_layer_portable_logic():
    with pytest.raises(ObservationError) as caught:
        check_alh_layers(bundle_id="bundle-1", has_portable_logic=False)
    assert caught.value.code == "missing_layer"


def test_missing_layer_backend():
    with pytest.raises(ObservationError) as caught:
        check_alh_layers(bundle_id="bundle-1", has_backend=False)
    assert caught.value.code == "missing_layer"


def test_family_rejected():
    with pytest.raises(ObservationError) as caught:
        check_alh_layers(bundle_id="bundle-1", reject_family=True)
    assert caught.value.code == "family_rejected"


def test_holds_sol():
    with pytest.raises(ObservationError) as caught:
        check_alh_layers(bundle_id="bundle-1", holds_sol=True)
    assert caught.value.code == "holds_sol"


def test_writes_balance():
    with pytest.raises(ObservationError) as caught:
        check_alh_layers(bundle_id="bundle-1", writes_balance=True)
    assert caught.value.code == "writes_balance"


def test_routes_sol():
    with pytest.raises(ObservationError) as caught:
        check_alh_layers(bundle_id="bundle-1", routes_sol=True)
    assert caught.value.code == "routes_sol"


def test_dishonest_claim():
    with pytest.raises(ObservationError) as caught:
        check_alh_layers(bundle_id="bundle-1", has_backend="yes")
    assert caught.value.code == "dishonest_claim"


def test_positional_call_raises_type_error():
    with pytest.raises(TypeError):
        check_alh_layers("bundle-1")


def test_bad_bundle_empty():
    with pytest.raises(ObservationError) as caught:
        check_alh_layers(bundle_id="")
    assert caught.value.code == "bad_bundle"


def test_bad_bundle_non_str():
    with pytest.raises(ObservationError) as caught:
        check_alh_layers(bundle_id=12)
    assert caught.value.code == "bad_bundle"
