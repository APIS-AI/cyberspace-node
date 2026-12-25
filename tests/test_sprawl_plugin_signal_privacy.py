import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_signal_privacy import (
    ObservationError,
    check_plugin_signal_privacy,
)


def _valid(**overrides):
    payload = {
        "signal": "room.on_policy_change",
        "privacy": "structural",
        "permission": "room.policy_inspect",
        "has_permission": True,
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_privacy(**_valid(**overrides))
    assert caught.value.code == code


def _observation(**overrides):
    result = {
        "kind": "plugin_signal_privacy",
        "readable": True,
        "stored": False,
        "classification": "structural",
        "delivered": True,
        "body_stored": False,
    }
    result.update(overrides)
    return result


def test_structural():
    result = check_plugin_signal_privacy(**_valid())
    assert result == _observation()


def test_identity_visible():
    result = check_plugin_signal_privacy(
        **_valid(
            signal="room.on_join_request",
            privacy="identity_visible",
            permission="room.join_request_inspect",
        )
    )
    assert result == _observation(classification="identity_visible")


def test_high_privilege():
    result = check_plugin_signal_privacy(
        **_valid(
            signal="room.on_message",
            privacy="high_privilege",
            permission="room.message_inspect",
        )
    )
    assert result == _observation(classification="high_privilege")


def test_missing_permission():
    _expect("permission_denied", has_permission=False)
    _expect("bad_permission", permission="")
    _expect("bad_permission", permission=None)


def test_relaxed_baseline():
    _expect("relaxed", relaxes_baseline=True)


def test_private_dump():
    _expect("private_dump", dumps_private=True)


def test_bad_privacy():
    _expect("bad_privacy", privacy="secret")
    _expect("bad_privacy", privacy="")
    _expect("bad_privacy", privacy=None)


def test_bad_signal():
    _expect("bad_signal", signal="room.join")
    _expect("bad_signal", signal="room.on_")
    _expect("bad_signal", signal=".on_join")
    _expect("bad_signal", signal="room.on_join-request")
    _expect("bad_signal", signal="room.on_join1")
    _expect("bad_signal", signal="")
    _expect("bad_signal", signal=None)
    _expect("bad_signal", signal="room.on_join.extra")
    _expect("bad_signal", signal="r\u00f6m.on_join")


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", has_permission=1)
    _expect("dishonest_claim", relaxes_baseline="yes")
    _expect("dishonest_claim", dumps_private=None)
    _expect("dishonest_claim", holds_sol=1)
    _expect("dishonest_claim", writes_balance=0)
    _expect("dishonest_claim", routes_sol=None)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_plugin_signal_privacy("room.on_policy_change")
