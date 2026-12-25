from pathlib import Path


def _load():
    path = str(Path(__file__).resolve().parent.parent / 'src' / 'sprawl_algorithm_agility.py')
    namespace = {}
    with open(path, encoding='utf-8') as handle:
        source = handle.read()
    exec(compile(source, path, 'exec'), namespace)
    return namespace


def _params(**overrides):
    params = {
        'key_type': 'ed25519',
        'allowlist': ['ed25519', 'ml_dsa', 'slh_dsa'],
        'assumes_one_forever': False,
        'downgrade': False,
        'pq_only': False,
        'holds_sol': False,
        'writes_balance': False,
        'routes_sol': False,
    }
    params.update(overrides)
    return params


def _refusal(code, **overrides):
    namespace = _load()
    try:
        namespace['check_algorithm_agility'](**_params(**overrides))
    except namespace['ObservationError'] as err:
        assert err.code == code
        assert isinstance(err, Exception)
        return
    raise AssertionError(code)


def _assert_accept(result, key_type, pq_ready):
    assert result == {
        'kind': 'algorithm_agility',
        'readable': True,
        'stored': False,
        'verified': False,
        'key_type': key_type,
        'pq_ready': pq_ready,
        'one_forever': False,
    }


def test_accept_ed25519_on_allowlist_with_ml_dsa_and_slh_dsa():
    result = _load()['check_algorithm_agility'](**_params())
    _assert_accept(result, 'ed25519', False)
    assert 'ml_dsa' in _params()['allowlist']
    assert 'slh_dsa' in _params()['allowlist']


def test_accept_ml_dsa_is_pq_ready():
    result = _load()['check_algorithm_agility'](
        **_params(key_type='ml_dsa')
    )
    _assert_accept(result, 'ml_dsa', True)


def test_accept_slh_dsa_is_pq_ready():
    result = _load()['check_algorithm_agility'](
        **_params(key_type='slh_dsa', allowlist=('slh_dsa', 'ml_dsa'))
    )
    _assert_accept(result, 'slh_dsa', True)


def test_refusal_holds_sol():
    _refusal('holds_sol', holds_sol=True)


def test_refusal_writes_balance():
    _refusal('writes_balance', writes_balance=True)


def test_refusal_routes_sol():
    _refusal('routes_sol', routes_sol=True)


def test_refusal_dishonest_claim_holds_sol():
    _refusal('dishonest_claim', holds_sol=None)


def test_refusal_dishonest_claim_writes_balance():
    _refusal('dishonest_claim', writes_balance=1)


def test_refusal_dishonest_claim_routes_sol():
    _refusal('dishonest_claim', routes_sol='yes')


def test_true_sol_flags_precede_dishonest_claim():
    _refusal('holds_sol', holds_sol=True, writes_balance=1)
    _refusal('writes_balance', writes_balance=True, routes_sol=None)
    _refusal('routes_sol', routes_sol=True, holds_sol=False)


def test_refusal_one_forever():
    _refusal('one_forever', assumes_one_forever=True)


def test_refusal_downgrade():
    _refusal('downgrade', downgrade=True)


def test_refusal_pq_only_deferred():
    _refusal('pq_only_deferred', pq_only=True, key_type='ml_dsa')


def test_refusal_no_allowlist_missing():
    _refusal('no_allowlist', allowlist=None)


def test_refusal_no_allowlist_empty_list():
    _refusal('no_allowlist', allowlist=[])


def test_refusal_no_allowlist_empty_tuple():
    _refusal('no_allowlist', allowlist=())


def test_refusal_no_allowlist_not_sequence():
    _refusal('no_allowlist', allowlist='ed25519')


def test_refusal_no_allowlist_empty_item():
    _refusal('no_allowlist', allowlist=['ed25519', ''])


def test_refusal_no_allowlist_non_str_item():
    _refusal('no_allowlist', allowlist=['ed25519', 1])


def test_refusal_missing_key_type_empty():
    _refusal('missing_key_type', key_type='')


def test_refusal_missing_key_type_non_str():
    _refusal('missing_key_type', key_type=None)


def test_refusal_weak_algorithm():
    _refusal('weak_algorithm', key_type='rsa')


def test_check_order_sol_before_one_forever():
    _refusal('holds_sol', holds_sol=True, assumes_one_forever=True)


def test_check_order_one_forever_before_downgrade():
    _refusal('one_forever', assumes_one_forever=True, downgrade=True)


def test_check_order_downgrade_before_pq_only():
    _refusal('downgrade', downgrade=True, pq_only=True)


def test_check_order_pq_only_before_allowlist():
    _refusal('pq_only_deferred', pq_only=True, allowlist=[])


def test_check_order_allowlist_before_key_type():
    _refusal('no_allowlist', allowlist=[], key_type='')


def test_check_order_key_type_before_weak_algorithm():
    _refusal('missing_key_type', key_type='', allowlist=['ed25519'])


def test_positional_call_raises_type_error():
    namespace = _load()
    try:
        namespace['check_algorithm_agility']('ed25519', ['ed25519', 'ml_dsa', 'slh_dsa'])
    except TypeError:
        return
    raise AssertionError('positional')
