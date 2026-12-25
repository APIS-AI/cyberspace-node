class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def check_key_registration(
    *,
    generated_locally,
    private_kept_locally,
    public_key,
    key_type,
    identity_request,
    registry_stores_private=False,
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
    if generated_locally is not True:
        raise ObservationError('not_local')
    if private_kept_locally is not True:
        raise ObservationError('private_submitted')
    if registry_stores_private is True:
        raise ObservationError('registry_private')
    if not isinstance(public_key, str) or public_key == '':
        raise ObservationError('missing_public')
    if not isinstance(key_type, str) or key_type == '':
        raise ObservationError('missing_key_type')
    if not isinstance(identity_request, str) or identity_request == '':
        raise ObservationError('missing_request')
    return {
        'kind': 'key_registration',
        'readable': True,
        'stored': False,
        'registered': False,
        'private_kept': True,
    }
