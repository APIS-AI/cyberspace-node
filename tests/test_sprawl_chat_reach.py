"""Chat and sound reach is meters, parcel privacy, and a node cap."""

from __future__ import annotations

import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest


NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

import sprawl_chat_reach as chat


NOW = datetime(2026, 10, 22, tzinfo=UTC)


def test_ranges_and_defaults() -> None:
    assert chat.range_card() == {
        "whisper_meters": 10.0,
        "say_meters": 20.0,
        "shout": "receiving_parcels",
    }
    blank = chat.read_parcel_chat({})
    assert blank["emit_public"] is True
    assert blank["receive_outside"] is True
    assert blank["max_chars"] is None
    assert blank["max_per_minute"] is None
    stored = chat.read_parcel_chat(
        {
            "chat": {
                "emit_public": False,
                "receive_outside": "yes",
                "max_chars": 5,
                "max_per_minute": True,
            }
        }
    )
    assert stored["emit_public"] is False
    assert stored["receive_outside"] is True
    assert stored["max_chars"] == 5
    assert stored["max_per_minute"] is None


def test_node_cap_and_parcel_cap() -> None:
    unset = chat.read_node_chat({}, fallback_chars=512, fallback_per_minute=120)
    assert unset == {
        "max_chars": 512,
        "max_per_minute": 120,
        "chars_configured": False,
        "rate_configured": False,
    }
    chars_only = chat.read_node_chat({"max_chars": 40}, fallback_chars=512, fallback_per_minute=120)
    assert chars_only["max_chars"] == 40
    assert chars_only["max_per_minute"] == 120
    assert chars_only["chars_configured"] is True
    assert chars_only["rate_configured"] is False
    corrupt = chat.read_node_chat({"max_chars": 0, "max_per_minute": 10}, fallback_chars=512, fallback_per_minute=120)
    assert corrupt["max_chars"] == 512
    assert corrupt["max_per_minute"] == 120
    assert corrupt["chars_configured"] is False
    assert corrupt["rate_configured"] is False
    assert chat.parcel_cap(None, 10) is None
    assert chat.parcel_cap(5, 10) == 5
    assert chat.effective_limits(10, 30, 5, None) == (5, 30)
    assert chat.effective_limits(10, 30, None, 1) == (10, 1)
    with pytest.raises(chat.ChatReachError, match="parcel_chat_limit_above_node"):
        chat.parcel_cap(11, 10)
    with pytest.raises(chat.ChatReachError, match="invalid_chat_limit"):
        chat.node_chat_limits(True, 10)
    with pytest.raises(chat.ChatReachError, match="invalid_chat_limit"):
        chat.node_chat_limits(10, 601)


def test_rental_held() -> None:
    future = (NOW + timedelta(days=1)).isoformat()
    past = (NOW - timedelta(days=1)).isoformat()
    assert chat.rental_held("active", "", "", now=NOW) is True
    assert chat.rental_held("active", future, "", now=NOW) is True
    assert chat.rental_held("active", past, "", now=NOW) is False
    assert chat.rental_held("active", future, "2026-10-01T00:00:00+00:00", now=NOW) is False
    assert chat.rental_held("ended", future, "", now=NOW) is False
    assert chat.rental_held("cancelled", "", "", now=NOW) is False
    assert chat.rental_held("active", "not-a-date", "", now=NOW) is False


def _hear(**kwargs):
    base = {
        "mode": "say",
        "speaker_parcel": "a",
        "listener_parcel": "a",
        "speaker_position": (0, 0, 0),
        "listener_position": (0, 0, 0),
    }
    base.update(kwargs)
    return chat.hears(**base)


def test_whisper_and_say_use_meters_inside_one_parcel() -> None:
    close = _hear(mode="whisper", listener_position=(10, 0, 0))
    assert close["hears"] is True
    assert close["reason"] == "same_parcel"
    assert close["holds_sol"] is False
    missed = _hear(mode="whisper", listener_position=(10.1, 0, 0))
    assert missed["hears"] is False
    assert missed["reason"] == "out_of_range"
    said = _hear(listener_position=(20, 0, 0))
    assert said["hears"] is True
    assert said["reason"] == "same_parcel"
    far = _hear(listener_position=(20.1, 0, 0))
    assert far["reason"] == "out_of_range"
    missing = _hear(listener_position=None)
    assert missing["reason"] == "position_missing"


def test_shout_crosses_only_when_both_sides_are_public() -> None:
    same = _hear(mode="shout", speaker_position=None, listener_position=None, speaker_emits_public=False)
    assert same["hears"] is True
    assert same["reason"] == "same_parcel"
    blocked = _hear(
        mode="shout",
        listener_parcel="b",
        listener_position=(1000, 0, 0),
        speaker_emits_public=False,
    )
    assert blocked["reason"] == "emit_private"
    closed = _hear(
        mode="shout",
        listener_parcel="b",
        listener_position=(1000, 0, 0),
        listener_receives_outside=False,
    )
    assert closed["reason"] == "receive_closed"
    heard = _hear(mode="shout", listener_parcel="b", listener_position=(1000, 0, 0))
    assert heard["hears"] is True
    assert heard["reason"] == "shout"
    private_say = _hear(
        listener_parcel="b",
        listener_position=(15, 0, 0),
        speaker_emits_public=False,
    )
    assert private_say["reason"] == "emit_private"
    closed_say = _hear(
        listener_parcel="b",
        listener_position=(15, 0, 0),
        listener_receives_outside=False,
    )
    assert closed_say["reason"] == "receive_closed"
    crossing = _hear(listener_parcel="b", listener_position=(15, 0, 0))
    assert crossing["hears"] is True
    assert crossing["reason"] == "in_range"
    open_ground = _hear(
        mode="shout",
        speaker_parcel="",
        listener_parcel="b",
        listener_position=(1000, 0, 0),
    )
    assert open_ground["hears"] is True
    assert open_ground["same_parcel"] is False
    private_open = _hear(
        mode="shout",
        speaker_parcel="a",
        listener_parcel="",
        listener_position=(1000, 0, 0),
        speaker_emits_public=False,
    )
    assert private_open["reason"] == "emit_private"
    with pytest.raises(chat.ChatReachError, match="invalid_chat_mode"):
        _hear(mode="yell")
    with pytest.raises(chat.ChatReachError, match="invalid_chat_privacy"):
        _hear(speaker_emits_public="yes")
    with pytest.raises(chat.ChatReachError, match="position_invalid"):
        _hear(listener_position=(1, 2))


def test_sound_uses_the_same_reach() -> None:
    heard = chat.check_sound_reach(
        source=" Plugin ",
        mode="shout",
        speaker_parcel="a",
        listener_parcel="b",
        speaker_position=(0, 0, 0),
        listener_position=(1000, 0, 0),
    )
    assert heard["source"] == "plugin"
    assert heard["kind"] == "sound"
    assert heard["hears"] is True
    assert heard["holds_sol"] is False
    assert heard["routes_sol"] is False
    with pytest.raises(chat.ChatReachError, match="bad_sound_source"):
        chat.check_sound_reach(
            source="dj",
            mode="say",
            speaker_parcel="a",
            listener_parcel="a",
            speaker_position=(0, 0, 0),
            listener_position=(1, 0, 0),
        )
