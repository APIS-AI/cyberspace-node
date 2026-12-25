import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_subscription_gate import (
    ObservationError,
    check_subscription_gate,
)


_OPT_IN = (
    "room_presence",
    "room_messages",
    "artifacts",
    "objects",
    "positions",
    "commerce",
    "plugin",
)


def _valid(**overrides):
    payload = {
        "permitted": _OPT_IN,
        "subscribed": ("room_presence",),
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_subscription_gate(**_valid(**overrides))
    assert caught.value.code == code


def test_default_delivery_is_presence_only():
    result = check_subscription_gate(**_valid())
    assert result == {
        "kind": "subscription_gate",
        "readable": True,
        "stored": False,
        "delivers": ("room_presence",),
    }


def test_room_messages_without_voice_delivers_messages_only():
    result = check_subscription_gate(
        **_valid(subscribed=("room_messages",))
    )
    assert result["delivers"] == ("room_messages",)
    assert "voice" not in result["delivers"]
    assert "voice_chat" not in result["delivers"]


def test_presence_without_room_messages_delivers_presence_only():
    result = check_subscription_gate(
        **_valid(
            permitted=("room_presence", "room_messages"),
            subscribed=("room_presence",),
        )
    )
    assert result["delivers"] == ("room_presence",)
    assert "room_messages" not in result["delivers"]


def test_opt_in_channels_deliver_only_when_subscribed():
    subscribed = ("artifacts", "objects", "positions", "commerce", "plugin")
    result = check_subscription_gate(**_valid(subscribed=subscribed))
    assert result["delivers"] == subscribed
    assert "room_presence" not in result["delivers"]
    assert "room_messages" not in result["delivers"]


def test_delivery_preserves_subscribed_order():
    subscribed = ("positions", "artifacts", "room_messages")
    result = check_subscription_gate(**_valid(subscribed=subscribed))
    assert result["delivers"] == subscribed


def test_empty_subscription_delivers_nothing():
    result = check_subscription_gate(**_valid(subscribed=()))
    assert result["delivers"] == ()
    assert result["stored"] is False


def test_commerce_channel_is_not_a_balance_feed():
    result = check_subscription_gate(
        **_valid(
            permitted=("commerce",),
            subscribed=("commerce",),
        )
    )
    assert result["delivers"] == ("commerce",)
    assert result["stored"] is False


def test_balance_feed_even_if_commerce_subscribed():
    _expect(
        "balance_feed",
        permitted=("commerce", "room_presence"),
        subscribed=("commerce",),
        balance_feed=True,
    )


def test_direct_messages_subscription_is_kernel_dm():
    _expect(
        "kernel_dm",
        permitted=_OPT_IN,
        subscribed=("direct_messages",),
    )


def test_direct_messages_among_opt_in_is_kernel_dm():
    _expect(
        "kernel_dm",
        subscribed=("room_presence", "direct_messages"),
    )


def test_kernel_dm_flag():
    _expect("kernel_dm", kernel_dm=True)


def test_channel_outside_permitted_is_unauthorized():
    _expect(
        "unauthorized",
        permitted=("room_presence",),
        subscribed=("room_messages",),
    )


def test_unauthorized_before_hidden_only():
    _expect(
        "unauthorized",
        permitted=("room_presence",),
        subscribed=("artifacts",),
        hidden_only=True,
    )


def test_hidden_only():
    _expect("hidden_only", hidden_only=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", holds_sol=1)


def test_dishonest_claim_on_each_flag():
    for name in (
        "hidden_only",
        "balance_feed",
        "kernel_dm",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    ):
        _expect("dishonest_claim", **{name: "yes"})


def test_bad_channels_not_a_tuple():
    _expect("bad_channels", subscribed=["room_presence"])
    _expect("bad_channels", permitted="room_presence")


def test_bad_channels_unknown_voice_and_duplicates():
    _expect("bad_channels", subscribed=("voice_chat",))
    _expect("bad_channels", subscribed=("voice",))
    _expect("bad_channels", subscribed=("room_presence", "room_presence"))
    _expect("bad_channels", subscribed=("",))
    _expect("bad_channels", subscribed=("room_presence", None))
    _expect("bad_channels", permitted=("direct_messages",))


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_subscription_gate(_OPT_IN, ("room_presence",))
