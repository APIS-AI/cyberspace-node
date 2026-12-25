"""Tests for runtime subscription observation.

Cites protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3
Subscription enforcement rule.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_runtime_subscription import (  # noqa: E402
    ObservationError,
    check_runtime_subscription,
)


@pytest.mark.parametrize("channel", ["voice_chat", "objects", "plugin"])
@pytest.mark.parametrize("pushed", [True, False])
@pytest.mark.parametrize("relayed", [True, False])
@pytest.mark.parametrize("mirrored", [True, False])
def test_subscribed_channel_may_deliver(channel, pushed, relayed, mirrored):
    assert check_runtime_subscription(
        channel=channel,
        subscribed=True,
        pushed=pushed,
        relayed=relayed,
        mirrored=mirrored,
    ) == {
        "accepted": True,
        "channel": channel,
        "subscribed": True,
        "stored": False,
    }


@pytest.mark.parametrize("channel", ["voice_chat", "objects", "plugin"])
def test_unsubscribed_channel_stays_quiet(channel):
    assert check_runtime_subscription(
        channel=channel,
        subscribed=False,
        pushed=False,
        relayed=False,
        mirrored=False,
    ) == {
        "accepted": True,
        "channel": channel,
        "subscribed": False,
        "stored": False,
    }


@pytest.mark.parametrize(
    ("pushed", "relayed", "mirrored"),
    [
        (True, False, False),
        (False, True, False),
        (False, False, True),
    ],
)
def test_unsubscribed_delivery(pushed, relayed, mirrored):
    with pytest.raises(ObservationError) as caught:
        check_runtime_subscription(
            channel="voice_chat",
            subscribed=False,
            pushed=pushed,
            relayed=relayed,
            mirrored=mirrored,
        )
    assert caught.value.code == "unsubscribed_delivery"


def test_channel_unknown():
    with pytest.raises(ObservationError) as caught:
        check_runtime_subscription(
            channel="room",
            subscribed=True,
            pushed=False,
            relayed=False,
            mirrored=False,
        )
    assert caught.value.code == "channel_unknown"


@pytest.mark.parametrize("channel", ["", None])
def test_channel_missing(channel):
    with pytest.raises(ObservationError) as caught:
        check_runtime_subscription(
            channel=channel,
            subscribed=True,
            pushed=False,
            relayed=False,
            mirrored=False,
        )
    assert caught.value.code == "channel_missing"


def test_dishonest_claim():
    with pytest.raises(ObservationError) as caught:
        check_runtime_subscription(
            channel="objects",
            subscribed=1,
            pushed=False,
            relayed=False,
            mirrored=False,
        )
    assert caught.value.code == "dishonest_claim"


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_runtime_subscription("plugin", True, False, False, False)
