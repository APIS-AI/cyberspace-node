"""Observe user-to-user request streams.

Acceptance authorizes one shot or an ongoing stream grant. Decline, expiry,
and revocation remove access. Revocation blocks later events until a new
request is accepted. This check writes nothing, keeps no balance, and stores
no signature.
"""


_STATES = ('pending', 'accepted', 'declined', 'expired', 'revoked')
_CLOSED = ('pending', 'declined', 'expired')


class StreamError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _refuse_plugins(*, plugin_bypass, fake_consent, dependency_access, hidden_channel):
    if plugin_bypass:
        raise StreamError('bypass')
    if fake_consent:
        raise StreamError('fake_consent')
    if dependency_access:
        raise StreamError('dependency')
    if hidden_channel:
        raise StreamError('hidden_channel')


def _refuse_sol(*, holds_sol, writes_balance, routes_sol):
    if holds_sol:
        raise StreamError('holds_sol')
    if writes_balance:
        raise StreamError('writes_balance')
    if routes_sol:
        raise StreamError('routes_sol')


def _result(*, plugin_creates):
    return {
        'kind': 'request_stream',
        'stored': False,
        'holds_sol': False,
        'writes_balance': False,
        'routes_sol': False,
        'consent_bypassed': False,
        'plugin_creates': bool(plugin_creates),
        'stream_open': False,
        'access_removed': False,
        'one_shot': False,
        'future_blocked': False,
        'authorized_once': False,
    }


def check_request_stream(
    *,
    request_state,
    ongoing=False,
    stream_open=False,
    keep_open=False,
    new_request_accepted=False,
    plugin_bypass=False,
    fake_consent=False,
    dependency_access=False,
    hidden_channel=False,
    plugin_may_create=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    """Return how a request state governs a user-to-user stream.

    Keyword-only. Writes nothing.
    """
    _refuse_plugins(
        plugin_bypass=plugin_bypass,
        fake_consent=fake_consent,
        dependency_access=dependency_access,
        hidden_channel=hidden_channel,
    )
    _refuse_sol(
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if request_state not in _STATES:
        raise StreamError('bad_state')
    if request_state in _CLOSED and stream_open:
        raise StreamError('not_accepted')
    if request_state == 'revoked' and keep_open:
        raise StreamError('stays_open')

    result = _result(plugin_creates=plugin_may_create)
    result['request_state'] = request_state

    if request_state == 'pending':
        return result

    if request_state in ('declined', 'expired'):
        result['access_removed'] = True
        return result

    if request_state == 'accepted':
        if ongoing:
            result['stream_open'] = True
            result['one_shot'] = False
            result['future_blocked'] = False
        else:
            result['one_shot'] = True
            result['stream_open'] = False
            result['future_blocked'] = True
            result['authorized_once'] = True
        return result

    result['stream_open'] = False
    result['access_removed'] = True
    result['future_blocked'] = not bool(new_request_accepted)
    return result
