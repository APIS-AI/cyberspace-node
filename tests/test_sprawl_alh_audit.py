import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_alh_audit import ObservationError, check_alh_audit


def _fields(**overrides):
    fields = {
        'manifest_hash': 'manifest-hash',
        'portable_hash': 'portable-hash',
        'backend_hash': 'backend-hash',
        'creator_key_id': 'creator-key',
        'input_surface': 'input-surface',
        'budget': 'budget',
        'fallback_path': 'fallback-path',
        'decision_state': 'decision-state',
        'executed_at': 'executed-at',
    }
    fields.update(overrides)
    return fields


def test_acceptance_replayed_false():
    result = check_alh_audit(**_fields(), replayed=False)
    assert result == {
        'kind': 'alh_audit',
        'readable': True,
        'stored': False,
        'records_identity': True,
        'global_repro_required': False,
        'manifest_hash': 'manifest-hash',
    }


def test_acceptance_replayed_true():
    result = check_alh_audit(**_fields(), replayed=True)
    assert result == {
        'kind': 'alh_audit',
        'readable': True,
        'stored': False,
        'records_identity': True,
        'global_repro_required': False,
        'manifest_hash': 'manifest-hash',
    }


def test_empty_text_bad_audit():
    with pytest.raises(ObservationError) as caught:
        check_alh_audit(**_fields(manifest_hash=''))
    assert caught.value.code == 'bad_audit'


def test_global_repro():
    with pytest.raises(ObservationError) as caught:
        check_alh_audit(**_fields(), global_repro=True)
    assert caught.value.code == 'global_repro'


def test_backend_mismatch():
    with pytest.raises(ObservationError) as caught:
        check_alh_audit(**_fields(), backend_matches=False)
    assert caught.value.code == 'backend_mismatch'


def test_holds_sol():
    with pytest.raises(ObservationError) as caught:
        check_alh_audit(**_fields(), holds_sol=True)
    assert caught.value.code == 'holds_sol'


def test_writes_balance():
    with pytest.raises(ObservationError) as caught:
        check_alh_audit(**_fields(), writes_balance=True)
    assert caught.value.code == 'writes_balance'


def test_routes_sol():
    with pytest.raises(ObservationError) as caught:
        check_alh_audit(**_fields(), routes_sol=True)
    assert caught.value.code == 'routes_sol'


def test_dishonest_claim():
    with pytest.raises(ObservationError) as caught:
        check_alh_audit(**_fields(), replayed='no')
    assert caught.value.code == 'dishonest_claim'


def test_positional_call_raises_type_error():
    with pytest.raises(TypeError):
        check_alh_audit(
            'manifest-hash',
            'portable-hash',
            'backend-hash',
            'creator-key',
            'input-surface',
            'budget',
            'fallback-path',
            'decision-state',
            'executed-at',
        )
