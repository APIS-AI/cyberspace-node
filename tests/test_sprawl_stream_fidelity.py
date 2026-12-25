import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_stream_fidelity import (
    FEATURE_CHANNELS,
    PLUGIN_SIGNALS,
    ObservationError,
    check_stream_fidelity,
    published_fidelity,
    published_user_fidelity,
)


def _expect(code, **overrides):
    payload = {"family": "plugin_signal", "name": "room.on_message"}
    payload.update(overrides)
    with pytest.raises(ObservationError) as caught:
        check_stream_fidelity(**payload)
    assert caught.value.code == code


def test_each_plugin_signal_keeps_its_maximum():
    for name, fidelity in PLUGIN_SIGNALS.items():
        result = check_stream_fidelity(family="plugin_signal", name=name)
        assert result["fidelity"] == fidelity
        assert result["stored"] is False
        assert result["predicted"] is False
        assert result["folded"] is (fidelity == "latest")


def test_position_is_latest_and_keeps_the_derivative():
    result = check_stream_fidelity(
        family="plugin_signal",
        name="object.on_position_change",
    )
    assert result["fidelity"] == "latest"
    assert result["derivative"] is True
    assert result["predicted"] is False


def test_a_join_record_stays_recover():
    result = check_stream_fidelity(family="plugin_signal", name="room.on_join")
    assert result["fidelity"] == "recover"
    assert result["folded"] is False


def test_a_wake_is_the_current_card():
    result = check_stream_fidelity(family="plugin_signal", name="resident.wake")
    assert result["fidelity"] == "latest"
    assert result["derivative"] is False


def test_each_core_channel():
    for name, fidelity in FEATURE_CHANNELS.items():
        assert published_fidelity(name) == fidelity
        result = check_stream_fidelity(family="feature_channel", name=name)
        assert result["fidelity"] == fidelity
        assert result["holds_sol"] is False


def test_messages_consent_and_voice_cannot_be_lowered():
    _expect("fidelity_refused", requested="latest")
    _expect(
        "fidelity_refused",
        family="feature_channel",
        name="requests",
        requested="latest",
    )
    _expect(
        "fidelity_refused",
        family="user_datastream",
        name="voice",
        requested="latest",
    )
    _expect(
        "fidelity_mismatch",
        family="feature_channel",
        name="room_messages",
        fidelity="latest",
    )


def test_a_latest_stream_does_not_grow_a_log():
    _expect(
        "fidelity_refused",
        family="plugin_signal",
        name="object.on_position_change",
        requested="recover",
    )
    _expect(
        "fidelity_mismatch",
        family="user_datastream",
        name="movement",
        fidelity="recover",
    )
    assert published_user_fidelity("position") == "latest"


def test_an_unnamed_user_stream_stays_recover():
    result = check_stream_fidelity(family="user_datastream", name="custom.bytes")
    assert result["fidelity"] == "recover"
    assert published_user_fidelity("global.messaging") == "recover"
    _expect(
        "fidelity_refused",
        family="user_datastream",
        name="custom.bytes",
        fidelity="latest",
    )


def test_a_plugin_channel_declares_its_own_maximum():
    assert published_fidelity("plugin:voice/audio") == "recover"
    assert published_fidelity("plugin:motion", "latest") == "latest"
    result = check_stream_fidelity(
        family="feature_channel",
        name="plugin:motion",
        fidelity="latest",
        requested="latest",
    )
    assert result["fidelity"] == "latest"
    _expect(
        "bad_fidelity",
        family="feature_channel",
        name="plugin:motion",
        fidelity="ghost",
    )


def test_ghost_and_prediction_are_not_fidelity():
    _expect("ghost_not_fidelity", ghost=True)
    _expect(
        "prediction_not_delivered",
        family="feature_channel",
        name="positions",
        predicted=True,
    )


def test_the_wake_interval_is_not_a_field():
    _expect("wake_interval_not_a_field", wake_interval=0)
    _expect("wake_interval_not_a_field", wake_interval="1d")


def test_a_one_shot_is_not_a_stream():
    _expect("not_a_stream", family="read", name="participant")
    _expect("not_a_stream", family="act", name="say")
    _expect("not_a_stream", family="login", name="login")


def test_commerce_is_not_a_balance():
    result = check_stream_fidelity(family="feature_channel", name="commerce")
    assert result["fidelity"] == "recover"
    assert result["writes_balance"] is False
    _expect("holds_sol", family="feature_channel", name="commerce", holds_sol=True)
    _expect("writes_balance", writes_balance=True)
    _expect("routes_sol", routes_sol=True)


def test_bad_stream_and_dishonest_claim():
    _expect("bad_stream", name="room.on_raw_stream")
    _expect("bad_stream", name="")
    _expect("bad_stream", family="feature_channel", name="")
    _expect("bad_stream", family="user_datastream", name="")
    _expect("bad_family", family="socket", name="room.on_message")
    _expect("dishonest_claim", ghost="yes")
    _expect("dishonest_claim", predicted=1)
    _expect("dishonest_claim", holds_sol=None)
