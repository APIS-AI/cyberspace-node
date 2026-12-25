"""Observe a telemetry affordance.

protocol/specs/SPRAWL_PREDICTIVE_GHOSTING_AND_TELEMETRY_SPEC_V1.md
Affordance Model. An affordance is a semantic socket, not a mandatory
full-stream media feed. Names such as telemetry_socket, heat_curve, and
state_channels are ordinary labels, not a closed set.

Observation only. Writes nothing, stores nothing, calls no Solana, and
keeps no balance. This module does not import the node runtime and does
not define a renderer.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_SUBSCRIBE_MODES = frozenset({"hard", "ghost"})


def _present_id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("id_missing")
    return value


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_affordance(
    *,
    object_id: str,
    affordance: str,
    channel: str,
    subscribes: str,
    raw_video: bool = False,
    full_stream: bool = False,
    renderer_defined: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one affordance socket. Nothing is stored."""
    observed_object = _present_id(object_id)
    observed_affordance = _present_id(affordance)
    observed_channel = _present_id(channel)
    if type(subscribes) is not str or subscribes not in _SUBSCRIBE_MODES:
        raise ObservationError("bad_subscribe")
    _refuse_when_true(raw_video, "raw_media")
    _refuse_when_true(full_stream, "raw_media")
    _refuse_when_true(renderer_defined, "renderer")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "affordance",
        "readable": True,
        "stored": False,
        "subscribes": subscribes,
        "raw_media": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "object_id": observed_object,
        "affordance": observed_affordance,
        "channel": observed_channel,
    }
