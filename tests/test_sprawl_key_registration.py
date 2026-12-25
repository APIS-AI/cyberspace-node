from pathlib import Path


def _load():
    path = str(Path(__file__).resolve().parent.parent / 'src' / 'sprawl_key_registration.py')
    namespace = {}
    with open(path, encoding='utf-8') as handle:
        source = handle.read()
    exec(compile(source, path, 'exec'), namespace)
    return namespace


def _params(**overrides):
    params = {
        'generated_locally': True,
        'private_kept_locally': True,
        'public_key': 'pk-local',
        'key_type': 'ed25519',
        'identity_request': 'register-identity',
    }
    params.update(overrides)
    return params


def _refusal(code, **overrides):
    namespace = _load()
    try:
        namespace['check_key_registration'](**_params(**overrides))
    except namespace['ObservationError'] as err:
        assert err.code == code
        assert isinstance(err, Exception)
        return
    raise AssertionError(code)


def test_accept_returns_observation_fields():
    result = _load()['check_key_registration'](**_params())
    assert result['kind'] == 'key_registration'
    assert result['readable'] is True
    assert result['stored'] is False
    assert result['registered'] is False
    assert result['private_kept'] is True
    assert set(result) == {
        'kind',
        'readable',
        'stored',
        'registered',
        'private_kept',
    }


def test_holds_sol():
    _refusal('holds_sol', holds_sol=True)


def test_writes_balance():
    _refusal('writes_balance', writes_balance=True)


def test_routes_sol():
    _refusal('routes_sol', routes_sol=True)


def test_dishonest_claim():
    _refusal('dishonest_claim', holds_sol=None)
    _refusal('dishonest_claim', writes_balance=0)
    _refusal('dishonest_claim', routes_sol='no')


def test_not_local():
    _refusal('not_local', generated_locally=False)
    _refusal('not_local', generated_locally=None)


def test_private_submitted():
    _refusal('private_submitted', private_kept_locally=False)
    _refusal('private_submitted', private_kept_locally=None)


def test_registry_private():
    _refusal('registry_private', registry_stores_private=True)


def test_missing_public():
    _refusal('missing_public', public_key='')
    _refusal('missing_public', public_key=None)


def test_missing_key_type():
    _refusal('missing_key_type', key_type='')
    _refusal('missing_key_type', key_type=None)


def test_missing_request():
    _refusal('missing_request', identity_request='')
    _refusal('missing_request', identity_request=None)


def test_check_order():
    _refusal(
        'holds_sol',
        holds_sol=True,
        writes_balance=True,
        routes_sol=True,
        generated_locally=False,
        private_kept_locally=False,
        registry_stores_private=True,
        public_key='',
        key_type='',
        identity_request='',
    )
    _refusal(
        'writes_balance',
        writes_balance=True,
        routes_sol=True,
        generated_locally=False,
        public_key='',
    )
    _refusal('routes_sol', routes_sol=True, generated_locally=False, public_key='')
    _refusal('dishonest_claim', holds_sol=None, generated_locally=False, public_key='')
    _refusal(
        'not_local',
        generated_locally=False,
        private_kept_locally=False,
        registry_stores_private=True,
        public_key='',
    )
    _refusal(
        'private_submitted',
        private_kept_locally=False,
        registry_stores_private=True,
        public_key='',
    )
    _refusal('registry_private', registry_stores_private=True, public_key='', key_type='')
    _refusal('missing_public', public_key='', key_type='', identity_request='')
    _refusal('missing_key_type', key_type='', identity_request='')


def test_positional_call_raises_type_error():
    check = _load()['check_key_registration']
    try:
        check(True, True, 'pk-local', 'ed25519', 'register-identity')
    except TypeError:
        return
    raise AssertionError('positional')
