# ALH portability observation. Keyword check only. Does not select a backend.


class ObservationError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


_BACKENDS = ('cuda', 'cpu', 'metal', 'webgpu', 'other')


def check_alh_portability(
    *,
    bundle_id,
    backend,
    many_backends=True,
    host_chooses=True,
    reject_backend_keep_fallback=True,
    cuda_is_protocol=False,
    premium_required=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if not isinstance(bundle_id, str) or bundle_id == '':
        raise ObservationError('bad_bundle')
    if backend not in _BACKENDS:
        raise ObservationError('bad_backend')
    for flag in (
        many_backends,
        host_chooses,
        reject_backend_keep_fallback,
        cuda_is_protocol,
        premium_required,
        holds_sol,
        writes_balance,
        routes_sol,
    ):
        if not isinstance(flag, bool):
            raise ObservationError('dishonest_claim')
    if not many_backends:
        raise ObservationError('one_backend')
    if not host_chooses:
        raise ObservationError('bundle_chooses')
    if not reject_backend_keep_fallback:
        raise ObservationError('drops_fallback')
    if cuda_is_protocol:
        raise ObservationError('cuda_native')
    if premium_required:
        raise ObservationError('premium_baseline')
    if holds_sol:
        raise ObservationError('holds_sol')
    if writes_balance:
        raise ObservationError('writes_balance')
    if routes_sol:
        raise ObservationError('routes_sol')
    return {
        'kind': 'alh_portability',
        'readable': True,
        'stored': False,
        'backend_neutral': True,
        'premium_baseline': False,
        'backend': backend,
        'bundle_id': bundle_id,
    }
