"""A sound ask is a claim. This check does not publish it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_sound_publish import ObservationError, check_plugin_sound_publish


@pytest.mark.parametrize("source", ("voice", "stream", "user_sound", "plugin"))
@pytest.mark.parametrize("mode", ("whisper", "say", "shout"))
def test_each_source_and_mode(source, mode):
    observed = check_plugin_sound_publish(source=source.upper(), mode=mode)
    assert observed["source"] == source
    assert observed["mode"] == mode
    assert observed["placed"] is False
    assert observed["published"] is False
    assert observed["hears"] is False
    assert observed["stored"] is False
    assert observed["delegable"] is False
    assert observed["separate_grant"] is False
    assert observed["holds_sol"] is False


def test_a_missing_mode_is_say():
    observed = check_plugin_sound_publish(source="voice")
    assert observed["mode"] == "say"


def test_coordinates_are_sent_together():
    observed = check_plugin_sound_publish(source="plugin", x=1, y=2.5, z=3)
    assert observed["placed"] is True
    assert observed["x"] == 1.0
    assert observed["y"] == 2.5
    assert observed["z"] == 3.0


@pytest.mark.parametrize("point", ({"x": 1}, {"x": 1, "y": 2}, {"z": 0}))
def test_a_partial_point_is_invalid(point):
    with pytest.raises(ObservationError) as caught:
        check_plugin_sound_publish(source="voice", **point)
    assert caught.value.code == "position_invalid"


def test_a_bool_is_not_a_meter():
    with pytest.raises(ObservationError) as caught:
        check_plugin_sound_publish(source="voice", x=True, y=1, z=1)
    assert caught.value.code == "position_invalid"


def test_a_non_finite_meter_is_invalid():
    with pytest.raises(ObservationError) as caught:
        check_plugin_sound_publish(source="voice", x=float("inf"), y=0, z=0)
    assert caught.value.code == "position_invalid"


def test_an_unknown_source_is_refused():
    with pytest.raises(ObservationError) as caught:
        check_plugin_sound_publish(source="parcel_local")
    assert caught.value.code == "bad_sound_source"


def test_an_unknown_mode_is_refused():
    with pytest.raises(ObservationError) as caught:
        check_plugin_sound_publish(source="voice", mode="yell")
    assert caught.value.code == "invalid_chat_mode"


def test_a_disabled_plugin_may_not_ask():
    with pytest.raises(ObservationError) as caught:
        check_plugin_sound_publish(source="voice", enabled=False)
    assert caught.value.code == "plugin_disabled"


@pytest.mark.parametrize(
    "flag,code",
    (
        ("separate_grant", "separate_grant"),
        ("stores", "does_not_store"),
        ("delegates", "not_delegable"),
        ("publishes", "does_not_publish"),
        ("holds_sol", "holds_sol"),
    ),
)
def test_the_ask_is_not_a_grant_and_does_not_store(flag, code):
    with pytest.raises(ObservationError) as caught:
        check_plugin_sound_publish(source="voice", **{flag: True})
    assert caught.value.code == code
