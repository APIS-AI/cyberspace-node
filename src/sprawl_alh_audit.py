class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def check_alh_audit(
    *,
    manifest_hash,
    portable_hash,
    backend_hash,
    creator_key_id,
    input_surface,
    budget,
    fallback_path,
    decision_state,
    executed_at,
    replayed=False,
    global_repro=False,
    backend_matches=True,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    for value in (
        manifest_hash,
        portable_hash,
        backend_hash,
        creator_key_id,
        input_surface,
        budget,
        fallback_path,
        decision_state,
        executed_at,
    ):
        if not isinstance(value, str) or value == '':
            raise ObservationError('bad_audit')
    for value in (
        replayed,
        global_repro,
        backend_matches,
        holds_sol,
        writes_balance,
        routes_sol,
    ):
        if not isinstance(value, bool):
            raise ObservationError('dishonest_claim')
    if global_repro:
        raise ObservationError('global_repro')
    if not backend_matches:
        raise ObservationError('backend_mismatch')
    if holds_sol:
        raise ObservationError('holds_sol')
    if writes_balance:
        raise ObservationError('writes_balance')
    if routes_sol:
        raise ObservationError('routes_sol')
    return {
        'kind': 'alh_audit',
        'readable': True,
        'stored': False,
        'records_identity': True,
        'global_repro_required': False,
        'manifest_hash': manifest_hash,
    }
