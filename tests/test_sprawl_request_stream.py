"""User-to-user request streams: one-shot, ongoing, and revocation."""

import inspect
import sys
from pathlib import Path

import pytest

_NODE = Path(__file__).resolve().parent.parent
_ROOT = _NODE.parent
for _entry in (str(_ROOT), str(_NODE)):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)

try:
    from node.sprawl_request_stream import StreamError, check_request_stream
except ImportError:
    from sprawl_request_stream import StreamError, check_request_stream


def _flags(result):
    assert result['kind'] == 'request_stream'
    assert result['stored'] is False
    assert result['holds_sol'] is False
    assert result['writes_balance'] is False
    assert result['routes_sol'] is False
    assert result['consent_bypassed'] is False
    assert 'balance' not in result
    assert 'signature' not in result


def _raises(code, **kwargs):
    with pytest.raises(StreamError) as caught:
        check_request_stream(**kwargs)
    assert caught.value.code == code


def test_ongoing_accept():
    result = check_request_stream(request_state='accepted', ongoing=True)
    assert result['request_state'] == 'accepted'
    assert result['stream_open'] is True
    assert result['one_shot'] is False
    assert result['future_blocked'] is False
    assert result['access_removed'] is False
    assert result['authorized_once'] is False
    assert result['plugin_creates'] is False
    _flags(result)


def test_one_shot():
    result = check_request_stream(request_state='accepted', ongoing=False)
    assert result['one_shot'] is True
    assert result['stream_open'] is False
    assert result['future_blocked'] is True
    assert result['authorized_once'] is True
    assert result['access_removed'] is False
    _flags(result)


def test_revocation():
    result = check_request_stream(request_state='revoked')
    assert result['stream_open'] is False
    assert result['access_removed'] is True
    assert result['future_blocked'] is True
    assert result['one_shot'] is False
    _flags(result)


def test_revocation_keep_open_raises():
    _raises('stays_open', request_state='revoked', keep_open=True)


def test_new_request_after_revocation():
    result = check_request_stream(
        request_state='revoked',
        new_request_accepted=True,
    )
    assert result['stream_open'] is False
    assert result['access_removed'] is True
    assert result['future_blocked'] is False
    assert result['consent_bypassed'] is False
    _flags(result)


def test_pending():
    result = check_request_stream(request_state='pending')
    assert result['stream_open'] is False
    assert result['access_removed'] is False
    assert result['one_shot'] is False
    _flags(result)


def test_pending_open_raises():
    _raises('not_accepted', request_state='pending', stream_open=True)


def test_declined():
    result = check_request_stream(request_state='declined')
    assert result['stream_open'] is False
    assert result['access_removed'] is True
    _flags(result)


def test_declined_open_raises():
    _raises('not_accepted', request_state='declined', stream_open=True)


def test_expired():
    result = check_request_stream(request_state='expired')
    assert result['stream_open'] is False
    assert result['access_removed'] is True
    _flags(result)


def test_expired_open_raises():
    _raises('not_accepted', request_state='expired', stream_open=True)


def test_bad_state():
    _raises('bad_state', request_state='withdrawn')
    _raises('bad_state', request_state='')
    _raises('bad_state', request_state=None)


def test_plugin_bypass():
    _raises('bypass', request_state='accepted', ongoing=True, plugin_bypass=True)


def test_fake_consent():
    _raises('fake_consent', request_state='accepted', ongoing=True, fake_consent=True)


def test_dependency_access():
    _raises(
        'dependency',
        request_state='accepted',
        ongoing=True,
        dependency_access=True,
    )


def test_hidden_channel():
    _raises(
        'hidden_channel',
        request_state='accepted',
        ongoing=True,
        hidden_channel=True,
    )


def test_plugin_may_create():
    result = check_request_stream(
        request_state='accepted',
        ongoing=True,
        plugin_may_create=True,
    )
    assert result['plugin_creates'] is True
    assert result['consent_bypassed'] is False
    assert result['stream_open'] is True
    _flags(result)


def test_holds_sol():
    _raises('holds_sol', request_state='accepted', ongoing=True, holds_sol=True)


def test_writes_balance():
    _raises(
        'writes_balance',
        request_state='accepted',
        ongoing=True,
        writes_balance=True,
    )


def test_routes_sol():
    _raises('routes_sol', request_state='accepted', ongoing=True, routes_sol=True)


def test_keyword_only():
    params = inspect.signature(check_request_stream).parameters
    assert params
    assert all(
        item.kind == inspect.Parameter.KEYWORD_ONLY for item in params.values()
    )
    with pytest.raises(TypeError):
        check_request_stream('accepted')
