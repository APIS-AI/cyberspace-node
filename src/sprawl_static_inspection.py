# Static inspection observation.
# SPRAWL_SHARD_COST_POLICY_V0 section 5.1.
# Computed from the weights, not from skeleton.json.
# Does not open a weights file, store a count, call Solana, or return a balance.


class ObservationError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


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


def _nonempty_str(value, code):
    if not isinstance(value, str) or value == '':
        raise ObservationError(code)


def _nonneg_int(value, code):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ObservationError(code)


def _flag(value):
    if not isinstance(value, bool):
        raise ObservationError('dishonest_claim')


def check_static_inspection(
    *,
    shard_hash,
    parameter_count,
    file_bytes,
    quantization,
    architecture_fingerprint,
    from_weights=True,
    from_skeleton=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _nonempty_str(shard_hash, 'bad_hash')
    _nonempty_str(architecture_fingerprint, 'bad_fingerprint')
    _nonneg_int(parameter_count, 'bad_count')
    _nonneg_int(file_bytes, 'bad_size')
    if quantization not in _QUANTIZATIONS:
        raise ObservationError('bad_quantization')
    _flag(from_weights)
    _flag(from_skeleton)
    _flag(holds_sol)
    _flag(writes_balance)
    _flag(routes_sol)
    if from_weights is not True:
        raise ObservationError('not_from_weights')
    if from_skeleton:
        raise ObservationError('from_skeleton')
    if holds_sol:
        raise ObservationError('holds_sol')
    if writes_balance:
        raise ObservationError('writes_balance')
    if routes_sol:
        raise ObservationError('routes_sol')
    return {
        'kind': 'static_inspection',
        'readable': True,
        'stored': False,
        'from_weights': True,
        'shard_hash': shard_hash,
    }
