'''Keyword-only ALH manifest observation. Does not sign or store a key.'''


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def check_alh_manifest(
    *,
    bundle_id,
    bundle_version,
    creator_key_id,
    artifact_class,
    affordance_class,
    input_subscription,
    budget_request,
    fallback_mode,
    portable_logic_hash,
    backend_artifact_hash,
    created_at,
    signature_present=True,
    anonymous_blob=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    for value in (
        bundle_id,
        bundle_version,
        creator_key_id,
        artifact_class,
        affordance_class,
        input_subscription,
        budget_request,
        fallback_mode,
        portable_logic_hash,
        backend_artifact_hash,
        created_at,
    ):
        if not isinstance(value, str) or len(value) == 0:
            raise ObservationError('bad_manifest')
    for value in (
        signature_present,
        anonymous_blob,
        holds_sol,
        writes_balance,
        routes_sol,
    ):
        if not isinstance(value, bool):
            raise ObservationError('dishonest_claim')
    if signature_present is False:
        raise ObservationError('unsigned')
    if anonymous_blob is True:
        raise ObservationError('anonymous_blob')
    if holds_sol is True:
        raise ObservationError('holds_sol')
    if writes_balance is True:
        raise ObservationError('writes_balance')
    if routes_sol is True:
        raise ObservationError('routes_sol')
    return {
        'kind': 'alh_manifest',
        'readable': True,
        'stored': False,
        'first_object': True,
        'anonymous': False,
        'bundle_id': bundle_id,
    }
