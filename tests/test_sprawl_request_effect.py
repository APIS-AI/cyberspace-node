import importlib.util
from pathlib import Path

import pytest

_MODULE_PATH = Path(__file__).resolve().parents[1] / 'src' / 'sprawl_request_effect.py'
_SPEC = importlib.util.spec_from_file_location('sprawl_request_effect', _MODULE_PATH)
_MODULE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MODULE)

check_request_effect = _MODULE.check_request_effect
RequestEffectError = _MODULE.RequestEffectError


def _call(**overrides):
    kwargs = {
        'request_kind': 'group.membership',
        'request_state': 'pending',
        'membership_state': 'invited',
        'effect': 'membership',
    }
    kwargs.update(overrides)
    return check_request_effect(**kwargs)


def _refuse(code, **overrides):
    with pytest.raises(RequestEffectError) as caught:
        _call(**overrides)
    assert caught.value.code == code
    assert str(caught.value) == code


def test_accept_group_membership():
    result = _call(
        request_state='accepted',
        membership_state='active',
        effect='membership',
    )
    assert result == {
        'kind': 'request_effect',
        'stored': False,
        'holds_sol': False,
        'writes_balance': False,
        'routes_sol': False,
        'role_assigned': False,
        'pending_grant': False,
        'active': True,
        'durable': True,
        'membership_state_after': 'active',
        'whitelist_removed': False,
        'pending_whitelist_after': False,
        'ongoing': False,
    }


def test_accept_while_membership_stays_invited():
    result = _call(request_state='accepted', membership_state='invited')
    assert result['pending_grant'] is False
    assert result['active'] is True
    assert result['durable'] is True
    assert result['membership_state_after'] == 'active'
    assert result['role_assigned'] is False
    assert result['stored'] is False
    assert result['holds_sol'] is False
    assert result['writes_balance'] is False
    assert result['routes_sol'] is False


def test_pending_invited_grant():
    result = _call()
    assert result['pending_grant'] is True
    assert result['active'] is False
    assert result['durable'] is False
    assert result['membership_state_after'] == 'invited'
    assert result['whitelist_removed'] is False
    assert result['ongoing'] is False
    assert result['kind'] == 'request_effect'
    assert result['stored'] is False


def test_decline_removes_grant():
    result = _call(request_state='declined')
    assert result['pending_grant'] is False
    assert result['active'] is False
    assert result['whitelist_removed'] is True
    assert result['membership_state_after'] == 'removed'
    assert result['durable'] is False
    assert result['ongoing'] is False


def test_expiry_removes_grant():
    result = _call(request_state='expired')
    assert result['pending_grant'] is False
    assert result['active'] is False
    assert result['whitelist_removed'] is True
    assert result['membership_state_after'] == 'removed'
    assert result['durable'] is False


def test_revocation_removes_grant():
    result = _call(request_state='revoked', effect='stream')
    assert result['pending_grant'] is False
    assert result['active'] is False
    assert result['whitelist_removed'] is True
    assert result['membership_state_after'] == 'removed'
    assert result['ongoing'] is False
    assert result['role_assigned'] is False


def test_pending_whitelist_on_non_accepted():
    for request_state in ('pending', 'declined', 'expired', 'revoked'):
        result = _call(request_state=request_state, pending_whitelist=True)
        assert result['pending_whitelist_after'] is True
        assert result['durable'] is False


def test_pending_whitelist_on_accepted():
    result = _call(
        request_state='accepted',
        membership_state='invited',
        pending_whitelist=True,
    )
    assert result['pending_whitelist_after'] is False
    assert result['durable'] is True
    assert result['active'] is True
    assert result['membership_state_after'] == 'active'


def test_assign_role_refused_before_active():
    for request_state in ('pending', 'declined', 'expired', 'revoked'):
        _refuse(
            'needs_active_member',
            request_state=request_state,
            assign_role=True,
        )
    _refuse(
        'needs_active_member',
        request_state='pending',
        membership_state='suspended',
        assign_role=True,
    )
    _refuse(
        'needs_active_member',
        request_state='pending',
        membership_state='active',
        assign_role=True,
    )


def test_assign_role_on_accepted_does_not_assign():
    result = _call(
        request_state='accepted',
        membership_state='active',
        assign_role=True,
    )
    assert result['role_assigned'] is False
    assert result['active'] is True
    assert result['membership_state_after'] == 'active'
    assert 'signature' not in result
    assert 'balance' not in result


def test_kind_unsupported():
    _refuse('kind_unsupported', request_kind='friend.request')
    _refuse('kind_unsupported', request_kind='stream.open')
    _refuse('kind_unsupported', request_kind='')


def test_bad_state():
    _refuse('bad_state', request_state='open')
    _refuse('bad_state', request_state='cancelled')
    _refuse('bad_state', request_state='')


def test_bad_membership():
    _refuse('bad_membership', membership_state='banned')
    _refuse('bad_membership', membership_state='')


def test_bad_effect():
    _refuse('bad_effect', effect='teleport')
    _refuse('bad_effect', effect='')


def test_still_invited():
    _refuse(
        'still_invited',
        request_state='accepted',
        membership_state='invited',
        leave_invited=True,
    )


def test_pending_not_durable():
    for request_state in ('pending', 'declined', 'expired', 'revoked'):
        _refuse(
            'pending_not_durable',
            request_state=request_state,
            durable_from_pending=True,
        )


def test_holds_sol():
    _refuse(
        'holds_sol',
        request_state='accepted',
        membership_state='active',
        holds_sol=True,
    )


def test_writes_balance():
    _refuse(
        'writes_balance',
        request_state='accepted',
        membership_state='active',
        writes_balance=True,
    )


def test_routes_sol():
    _refuse(
        'routes_sol',
        request_state='accepted',
        membership_state='active',
        routes_sol=True,
    )


def test_ongoing_stream_social_link_and_timed_access():
    for effect_name in ('stream', 'social_link', 'timed_access'):
        result = _call(
            request_state='accepted',
            membership_state='invited',
            effect=effect_name,
        )
        assert result['ongoing'] is True
        assert result['active'] is True
        assert result['durable'] is True
        assert result['role_assigned'] is False
        assert result['holds_sol'] is False
        assert result['writes_balance'] is False
        assert result['routes_sol'] is False
        assert result['stored'] is False
        assert result['kind'] == 'request_effect'


def test_one_shot_on_accepted_is_not_ongoing():
    result = _call(
        request_state='accepted',
        membership_state='active',
        effect='one_shot',
    )
    assert result['ongoing'] is False
    assert result['active'] is True


def test_keyword_only():
    with pytest.raises(TypeError):
        check_request_effect('group.membership', 'accepted', 'invited', 'membership')


def test_durable_from_pending_on_accepted():
    result = _call(
        request_state='accepted',
        membership_state='invited',
        durable_from_pending=True,
    )
    assert result['durable'] is True
    assert result['active'] is True
    assert result['pending_grant'] is False


def test_suspended_membership_is_valid():
    result = _call(request_state='pending', membership_state='suspended')
    assert result['pending_grant'] is False
    assert result['active'] is False
    assert result['durable'] is False
    assert result['membership_state_after'] == 'suspended'
