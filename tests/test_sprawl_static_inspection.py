# Tests for static inspection observation.

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_static_inspection import ObservationError, check_static_inspection


_QUANTIZATIONS = (
    'fp32',
    'fp16',
    'bf16',
    'int8',
    'int4',
    'ternary',
    '1-bit',
    'mixed',
)


def _call(**overrides):
    kwargs = {
        'shard_hash': 'shard-hash-0',
        'parameter_count': 4,
        'file_bytes': 128,
        'quantization': 'fp32',
        'architecture_fingerprint': 'arch-fp-0',
    }
    kwargs.update(overrides)
    return check_static_inspection(**kwargs)


def _expect():
    return {
        'kind': 'static_inspection',
        'readable': True,
        'stored': False,
        'from_weights': True,
        'shard_hash': 'shard-hash-0',
    }


@pytest.mark.parametrize('quantization', _QUANTIZATIONS)
def test_each_quantization(quantization):
    assert _call(quantization=quantization) == _expect()


def test_zero_count():
    assert _call(parameter_count=0) == _expect()
    assert _call(parameter_count=0, file_bytes=0) == _expect()


def test_bool_count():
    with pytest.raises(ObservationError) as raised:
        _call(parameter_count=True)
    assert raised.value.code == 'bad_count'


@pytest.mark.parametrize(
    ('overrides', 'code'),
    (
        ({'shard_hash': ''}, 'bad_hash'),
        ({'shard_hash': None}, 'bad_hash'),
        ({'shard_hash': b'shard'}, 'bad_hash'),
        ({'architecture_fingerprint': ''}, 'bad_fingerprint'),
        ({'architecture_fingerprint': None}, 'bad_fingerprint'),
        ({'architecture_fingerprint': 7}, 'bad_fingerprint'),
        ({'parameter_count': -1}, 'bad_count'),
        ({'parameter_count': 1.2}, 'bad_count'),
        ({'parameter_count': False}, 'bad_count'),
        ({'file_bytes': -1}, 'bad_size'),
        ({'file_bytes': 2.0}, 'bad_size'),
        ({'file_bytes': True}, 'bad_size'),
        ({'quantization': 'fp64'}, 'bad_quantization'),
        ({'quantization': ''}, 'bad_quantization'),
        ({'quantization': None}, 'bad_quantization'),
        ({'from_weights': False}, 'not_from_weights'),
        ({'from_skeleton': True}, 'from_skeleton'),
        ({'holds_sol': True}, 'holds_sol'),
        ({'writes_balance': True}, 'writes_balance'),
        ({'routes_sol': True}, 'routes_sol'),
        ({'from_weights': 1}, 'dishonest_claim'),
        ({'from_skeleton': 'false'}, 'dishonest_claim'),
        ({'holds_sol': None}, 'dishonest_claim'),
        ({'writes_balance': 0}, 'dishonest_claim'),
        ({'routes_sol': 'no'}, 'dishonest_claim'),
    ),
)
def test_each_refusal(overrides, code):
    with pytest.raises(ObservationError) as raised:
        _call(**overrides)
    assert raised.value.code == code


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_static_inspection('shard-hash-0', 4, 128, 'fp32', 'arch-fp-0')
