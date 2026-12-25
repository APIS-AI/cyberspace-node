import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_alh_manifest import ObservationError, check_alh_manifest


def _fields(**overrides):
    values = {
        'bundle_id': 'bundle-1',
        'bundle_version': '1',
        'creator_key_id': 'creator-1',
        'artifact_class': 'logic',
        'affordance_class': 'observe',
        'input_subscription': 'none',
        'budget_request': '0',
        'fallback_mode': 'refuse',
        'portable_logic_hash': 'hash-logic',
        'backend_artifact_hash': 'hash-backend',
        'created_at': '2026-10-07T00:00:00Z',
    }
    values.update(overrides)
    return values


def test_acceptance_full_dict():
    result = check_alh_manifest(**_fields())
    assert result == {
        'kind': 'alh_manifest',
        'readable': True,
        'stored': False,
        'first_object': True,
        'anonymous': False,
        'bundle_id': 'bundle-1',
    }


def test_empty_text_bad_manifest():
    with pytest.raises(ObservationError) as caught:
        check_alh_manifest(**_fields(bundle_id=''))
    assert caught.value.code == 'bad_manifest'


def test_unsigned():
    with pytest.raises(ObservationError) as caught:
        check_alh_manifest(**_fields(), signature_present=False)
    assert caught.value.code == 'unsigned'


def test_anonymous_blob():
    with pytest.raises(ObservationError) as caught:
        check_alh_manifest(**_fields(), anonymous_blob=True)
    assert caught.value.code == 'anonymous_blob'


def test_holds_sol():
    with pytest.raises(ObservationError) as caught:
        check_alh_manifest(**_fields(), holds_sol=True)
    assert caught.value.code == 'holds_sol'


def test_writes_balance():
    with pytest.raises(ObservationError) as caught:
        check_alh_manifest(**_fields(), writes_balance=True)
    assert caught.value.code == 'writes_balance'


def test_routes_sol():
    with pytest.raises(ObservationError) as caught:
        check_alh_manifest(**_fields(), routes_sol=True)
    assert caught.value.code == 'routes_sol'


def test_dishonest_claim():
    with pytest.raises(ObservationError) as caught:
        check_alh_manifest(**_fields(), holds_sol='no')
    assert caught.value.code == 'dishonest_claim'


def test_positional_call_raises_type_error():
    with pytest.raises(TypeError):
        check_alh_manifest('bundle-1')
