"""Observe runtime subscription delivery. Nothing is stored.

protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3
Subscription enforcement rule: after connect, event delivery is
channel-gated. An unsubscribed channel is not pushed, relayed, or
mirrored. voice_chat, objects, and plugin are the named channels.
This function does not deliver an event, does not store anything,
opens no file, socket, database, or clock, calls no Solana, and
returns no balance.
"""

from __future__ import annotations

_CHANNELS = frozenset({"voice_chat", "objects", "plugin"})


class ObservationError(Exception):
    """Refusal from a runtime subscription observation. ``code`` is the reason."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _exact_bool(value: object) -> None:
    if value is not True and value is not False:
        raise ObservationError("dishonest_claim")


def check_runtime_subscription(
    *,
    channel: str,
    subscribed: bool,
    pushed: bool,
    relayed: bool,
    mirrored: bool,
) -> dict:
    """Observe one channel delivery claim. Keyword-only. Stores nothing.

    protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3
    Subscription enforcement rule. An unsubscribed channel is not pushed,
    relayed, or mirrored. This function does not deliver an event, does
    not store anything, opens no file, socket, database, or clock, calls
    no Solana, and returns no balance.
    """
    if type(channel) is not str or channel == "":
        raise ObservationError("channel_missing")
    _exact_bool(subscribed)
    _exact_bool(pushed)
    _exact_bool(relayed)
    _exact_bool(mirrored)
    if channel not in _CHANNELS:
        raise ObservationError("channel_unknown")
    if subscribed is False and (pushed is True or relayed is True or mirrored is True):
        raise ObservationError("unsubscribed_delivery")
    return {
        "accepted": True,
        "channel": channel,
        "subscribed": subscribed,
        "stored": False,
    }
