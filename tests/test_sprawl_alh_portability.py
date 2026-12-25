import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_alh_portability import ObservationError, check_alh_portability


def _expect(code, **kwargs):
    with pytest.raises(ObservationError) as exc:
        check_alh_portability(**kwargs)
    assert exc.value.code == code


@pytest.mark.parametrize('backend', ['cuda', 'cpu', 'metal', 'webgpu', 'other'])
def test_acceptance_for_backend(backend):
    result = check_alh_portability(
        bundle_id='bundle-1',
        backend=backend,
        cuda_is_protocol=False,
    )
    assert result == {
        'kind': 'alh_portability',
        'readable': True,
        'stored': False,
        'backend_neutral': True,
        'premium_baseline': False,
        'backend': backend,
        'bundle_id': 'bundle-1',
    }


def test_bad_bundle_empty():
    _expect('bad_bundle', bundle_id='', backend='cpu')


def test_bad_bundle_non_str():
    _expect('bad_bundle', bundle_id=None, backend='cpu')


def test_bad_backend():
    _expect('bad_backend', bundle_id='bundle-1', backend='tpu')


def test_one_backend():
    _expect('one_backend', bundle_id='bundle-1', backend='cpu', many_backends=False)


def test_bundle_chooses():
    _expect('bundle_chooses', bundle_id='bundle-1', backend='cpu', host_chooses=False)


def test_drops_fallback():
    _expect(
        'drops_fallback',
        bundle_id='bundle-1',
        backend='cpu',
        reject_backend_keep_fallback=False,
    )


def test_cuda_native():
    _expect(
        'cuda_native',
        bundle_id='bundle-1',
        backend='cuda',
        cuda_is_protocol=True,
    )


def test_premium_baseline():
    _expect(
        'premium_baseline',
        bundle_id='bundle-1',
        backend='cpu',
        premium_required=True,
    )


def test_holds_sol():
    _expect('holds_sol', bundle_id='bundle-1', backend='cpu', holds_sol=True)


def test_writes_balance():
    _expect('writes_balance', bundle_id='bundle-1', backend='cpu', writes_balance=True)


def test_routes_sol():
    _expect('routes_sol', bundle_id='bundle-1', backend='cpu', routes_sol=True)


def test_dishonest_claim():
    _expect('dishonest_claim', bundle_id='bundle-1', backend='cpu', many_backends=1)


def test_positional_call_raises_type_error():
    with pytest.raises(TypeError):
        check_alh_portability('bundle-1', 'cpu')
