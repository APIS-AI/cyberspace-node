import importlib.util
from pathlib import Path

import pytest

_PATH = Path(__file__).resolve().parents[1] / 'src' / 'sprawl_presence_consensus.py'
_spec = importlib.util.spec_from_file_location('sprawl_presence_consensus', _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)

check_presence_consensus = _mod.check_presence_consensus
ObservationError = _mod.ObservationError


def _call(**overrides):
    kwargs = {
        'node_id': 'node-1',
        'presence_nonce': 4,
        'participant_ids': ['alpha', 'beta'],
        'compared_nonce': 4,
    }
    kwargs.update(overrides)
    return check_presence_consensus(**kwargs)


def test_matching_nonce():
    result = _call()
    assert result == {
        'kind': 'presence_consensus',
        'readable': True,
        'stored': False,
        'room_placement': False,
        'node_id': 'node-1',
        'presence_nonce': 4,
        'count': 2,
    }
    assert 'alpha' not in result.values()
    assert 'beta' not in result.values()
    assert 'balance' not in result


def test_empty_presence_set():
    result = _call(participant_ids=[], room_ids=[])
    assert result['count'] == 0
    assert result['stored'] is False
    assert result['room_placement'] is False
    assert result['kind'] == 'presence_consensus'


def test_grace_mismatch():
    result = _call(mismatch=True, grace=True)
    assert result['readable'] is True
    assert result['presence_nonce'] == 4
    assert result['count'] == 2
    assert result['stored'] is False
    quiet = _call(mismatch=False, grace=True)
    assert quiet['readable'] is True
    assert quiet['count'] == 2


def _code(**overrides):
    with pytest.raises(ObservationError) as caught:
        _call(**overrides)
    return caught.value.code


def test_refuse_bad_node():
    assert _code(node_id='') == 'bad_node'
    assert _code(node_id=None) == 'bad_node'


def test_refuse_bad_nonce():
    assert _code(presence_nonce=-1, compared_nonce=-1) == 'bad_nonce'
    assert _code(presence_nonce=True, compared_nonce=1) == 'bad_nonce'
    assert _code(presence_nonce=False, compared_nonce=0) == 'bad_nonce'
    assert _code(presence_nonce=1.0) == 'bad_nonce'


def test_refuse_bad_participants():
    assert _code(participant_ids=('alpha',)) == 'bad_participants'
    assert _code(participant_ids=['alpha', '']) == 'bad_participants'
    assert _code(participant_ids=['alpha', 2]) == 'bad_participants'
    assert _code(participant_ids=['alpha', 'alpha']) == 'bad_participants'


def test_refuse_room_in_hash():
    assert _code(room_ids=['room-a']) == 'room_in_hash'


def test_refuse_mismatched_nonce():
    assert _code(compared_nonce=5) == 'mismatched_nonce'


def test_refuse_persistent_mismatch():
    assert _code(mismatch=True, grace=False) == 'persistent_mismatch'
    assert _code(mismatch=True) == 'persistent_mismatch'


def test_refuse_holds_sol():
    assert _code(holds_sol=True) == 'holds_sol'


def test_refuse_writes_balance():
    assert _code(writes_balance=True) == 'writes_balance'


def test_refuse_routes_sol():
    assert _code(routes_sol=True) == 'routes_sol'


def test_non_bool_dishonest_claim():
    assert _code(holds_sol=1) == 'dishonest_claim'
    assert _code(writes_balance='yes') == 'dishonest_claim'
    assert _code(routes_sol=None) == 'dishonest_claim'
    assert _code(mismatch=1) == 'dishonest_claim'
    assert _code(grace=0) == 'dishonest_claim'


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_presence_consensus('node-1', 4, ['alpha'], 4)
