import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_feature_manifest import (
    ObservationError,
    check_feature_manifest,
)


def _valid(**overrides):
    payload = {
        "permitted_channels": ("room_messages", "voice_chat"),
        "subscribed_channels": ("room_messages",),
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_feature_manifest(**_valid(**overrides))
    assert caught.value.code == code


def test_accepted():
    result = check_feature_manifest(**_valid())
    assert result == {
        "kind": "feature_manifest",
        "readable": True,
        "stored": False,
        "installed": False,
        "delivers": ("room_messages",),
    }


def test_delivery_is_subscribed_only():
    result = check_feature_manifest(
        **_valid(
            permitted_channels=("room_messages", "voice_chat", "artifacts"),
            subscribed_channels=("artifacts", "room_messages"),
        )
    )
    assert result["delivers"] == ("artifacts", "room_messages")


def test_plugin_channel():
    result = check_feature_manifest(
        **_valid(
            permitted_channels=("room_messages", "plugin:forge/render_jobs"),
            subscribed_channels=("plugin:forge/render_jobs",),
        )
    )
    assert result["delivers"] == ("plugin:forge/render_jobs",)


def test_empty_subscription():
    result = check_feature_manifest(**_valid(subscribed_channels=()))
    assert result["delivers"] == ()


def test_auto_install():
    _expect("auto_install", auto_install=True)


def test_subscribe_all():
    _expect("subscribe_all", subscribe_all=True)


def test_unauthorized_surface_flag():
    _expect("unauthorized_surface", unauthorized_surface=True)


def test_subscribed_outside_permitted():
    _expect("unauthorized_surface", subscribed_channels=("room_messages", "objects"))


def test_not_explicit():
    _expect("not_explicit", explicit=False)


def test_not_additive():
    _expect("not_additive", additive=False)


def test_not_revocable():
    _expect("not_revocable", revocable=False)


def test_not_minimal():
    _expect("not_minimal", minimal=False)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", holds_sol=1)


def test_dishonest_explicit():
    _expect("dishonest_claim", explicit="yes")


def test_bad_channels_list():
    _expect("bad_channels", permitted_channels=["room_messages", "voice_chat"])


def test_bad_channels_empty_string():
    _expect("bad_channels", subscribed_channels=("",))


def test_bad_channels_non_string():
    _expect("bad_channels", permitted_channels=("room_messages", None))


def test_bad_channels_not_a_tuple():
    _expect("bad_channels", subscribed_channels="room_messages")


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_feature_manifest(
            ("room_messages", "voice_chat"),
            ("room_messages",),
        )
