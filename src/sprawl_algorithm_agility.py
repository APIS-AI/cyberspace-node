class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def check_algorithm_agility(
    *,
    key_type,
    allowlist,
    assumes_one_forever=False,
    downgrade=False,
    pq_only=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if holds_sol is True:
        raise ObservationError('holds_sol')
    if writes_balance is True:
        raise ObservationError('writes_balance')
    if routes_sol is True:
        raise ObservationError('routes_sol')
    if holds_sol is not False or writes_balance is not False or routes_sol is not False:
        raise ObservationError('dishonest_claim')
    if assumes_one_forever is True:
        raise ObservationError('one_forever')
    if downgrade is True:
        raise ObservationError('downgrade')
    if pq_only is True:
        raise ObservationError('pq_only_deferred')
    if (
        not isinstance(allowlist, (list, tuple))
        or len(allowlist) == 0
        or any(not isinstance(item, str) or item == '' for item in allowlist)
    ):
        raise ObservationError('no_allowlist')
    if not isinstance(key_type, str) or key_type == '':
        raise ObservationError('missing_key_type')
    if key_type not in allowlist:
        raise ObservationError('weak_algorithm')
    return {
        'kind': 'algorithm_agility',
        'readable': True,
        'stored': False,
        'verified': False,
        'key_type': key_type,
        'pq_ready': key_type in ('ml_dsa', 'slh_dsa'),
        'one_forever': False,
    }
