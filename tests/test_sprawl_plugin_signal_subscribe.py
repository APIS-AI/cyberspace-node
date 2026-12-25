import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_signal_subscribe import (
    ObservationError,
    check_plugin_signal_subscribe,
)


def _expected(signal):
    fidelity = "latest" if signal == "object.on_position_change" else "recover"
    return {
        "kind": "plugin_signal_subscribe",
        "readable": True,
        "stored": False,
        "delivers": signal,
        "fidelity": fidelity,
        "buffered": True,
        "at_least_once": fidelity == "recover",
        "folded": fidelity == "latest",
        "direct_handle": False,
    }


def _expect(code, **overrides):
    payload = {
        "signal": "room.on_message",
        "scope": {"room_id": "room-1"},
    }
    payload.update(overrides)
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_subscribe(**payload)
    assert caught.value.code == code


def test_room_signal():
    signal = "room.on_join_request"
    result = check_plugin_signal_subscribe(
        signal=signal,
        scope={"room_id": "room-uuid"},
        direct_handle=False,
        raw_stream=False,
        unrestricted=False,
        broad=False,
        unauthorized=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    assert result == _expected(signal)


def test_object_signal():
    signal = "object.on_state_change"
    result = check_plugin_signal_subscribe(
        signal=signal,
        scope={"object_id": "object-1"},
    )
    assert result == _expected(signal)


def test_plugin_signal():
    signal = "plugin.on_disable"
    result = check_plugin_signal_subscribe(
        signal=signal,
        scope={"plugin_id": "plugin-1"},
    )
    assert result == _expected(signal)


def test_permission_signal_node_scope():
    signal = "permission.on_revoked"
    result = check_plugin_signal_subscribe(
        signal=signal,
        scope={"node_id": "node-1"},
    )
    assert result == _expected(signal)


def test_each_catalog_signal():
    names = (
        "room.on_join_request",
        "room.on_message",
        "room.on_policy_change",
        "room.on_join",
        "object.on_state_change",
        "object.on_position_change",
        "permission.on_revoked",
        "plugin.on_disable",
        "plugin.on_permission_revoked",
        "plugin.on_subscription_terminated",
        "plugin.on_sandbox_warning",
    )
    for name in names:
        result = check_plugin_signal_subscribe(
            signal=name,
            scope={"room_id": "room-1"},
        )
        assert result == _expected(name)


def test_empty_scope():
    _expect("bad_scope", scope={})


def test_two_scope_keys():
    _expect(
        "bad_scope",
        scope={"room_id": "room-1", "object_id": "object-1"},
    )


def test_bad_scope_shapes():
    _expect("bad_scope", scope={"room_id": ""})
    _expect("bad_scope", scope={"world": "all"})
    _expect("bad_scope", scope="room-1")
    _expect("bad_scope", scope=None)


def test_bad_signal():
    _expect("bad_signal", signal="room.on_raw_stream")
    _expect("bad_signal", signal="")
    _expect("bad_signal", signal=None)


def test_direct_handle():
    _expect("direct_handle", direct_handle=True)


def test_raw_stream():
    _expect("raw_stream", raw_stream=True)


def test_unrestricted():
    _expect("unrestricted", unrestricted=True)


def test_broad():
    _expect("broad", broad=True)


def test_unauthorized():
    _expect("unauthorized", unauthorized=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", direct_handle="yes")
    _expect("dishonest_claim", raw_stream=1)
    _expect("dishonest_claim", unrestricted=None)
    _expect("dishonest_claim", broad=0)
    _expect("dishonest_claim", unauthorized="no")
    _expect("dishonest_claim", holds_sol=1)
    _expect("dishonest_claim", writes_balance=None)
    _expect("dishonest_claim", routes_sol="no")


def test_refusal_order():
    _expect("bad_signal", signal="nope", scope={}, direct_handle=True)
    _expect("bad_scope", scope={}, direct_handle=True)
    _expect("direct_handle", direct_handle=True, raw_stream=True, holds_sol=True)
    _expect("raw_stream", raw_stream=True, unrestricted=True)
    _expect("unrestricted", unrestricted=True, broad=True)
    _expect("broad", broad=True, unauthorized=True)
    _expect("unauthorized", unauthorized=True, holds_sol=True)
    _expect("holds_sol", holds_sol=True, writes_balance=True)
    _expect("writes_balance", writes_balance=True, routes_sol=True)
    _expect("dishonest_claim", raw_stream="x")


def test_keyword_only():
    with pytest.raises(TypeError):
        check_plugin_signal_subscribe("room.on_message", {"room_id": "room-1"})



def test_subscribe_fidelity_matches_the_stream_maximum():
    from sprawl_stream_fidelity import PLUGIN_SIGNALS, check_stream_fidelity

    names = (
        "room.on_join_request",
        "room.on_message",
        "room.on_policy_change",
        "room.on_join",
        "object.on_state_change",
        "object.on_position_change",
        "permission.on_revoked",
        "plugin.on_disable",
        "plugin.on_permission_revoked",
        "plugin.on_subscription_terminated",
        "plugin.on_sandbox_warning",
    )
    for name in names:
        subscribed = check_plugin_signal_subscribe(
            signal=name,
            scope={"room_id": "room-1"},
        )
        maximum = check_stream_fidelity(family="plugin_signal", name=name)
        assert subscribed["fidelity"] == maximum["fidelity"] == PLUGIN_SIGNALS[name]
        assert subscribed["at_least_once"] is (maximum["fidelity"] == "recover")
        assert subscribed["folded"] is (maximum["fidelity"] == "latest")
