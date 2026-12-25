"""Observe sound.publish as a plugin action.

protocol/specs/SPRAWL_PLUGIN_HOST_API_V1.md section 14.2.
source is voice, stream, user_sound, or plugin. mode is whisper, say,
or shout, and a missing mode is say. x, y, and z are optional meters
and are sent together. An integer or a float is a meter. A bool is not.
An enabled plugin in this session may ask. This action is not a separate
grant, it does not store the sound, and it is not delegable. Who can
hear stays in node/sprawl_chat_reach.py. This check does not publish
the sound, does not join, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_SOURCES = frozenset({"voice", "stream", "user_sound", "plugin"})
_MODES = frozenset({"whisper", "say", "shout"})


def _bool(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(field)
    return value


def _refuse(value: object, field: str, code: str) -> None:
    if _bool(value, field) is True:
        raise ObservationError(code)


def _source(value: object) -> str:
    if type(value) is not str:
        raise ObservationError("bad_sound_source")
    kind = value.strip().lower()
    if kind not in _SOURCES:
        raise ObservationError("bad_sound_source")
    return kind


def _mode(value: object) -> str:
    if value is None or value == "":
        return "say"
    if type(value) is not str:
        raise ObservationError("invalid_chat_mode")
    mode = value.strip().lower()
    if mode == "":
        return "say"
    if mode not in _MODES:
        raise ObservationError("invalid_chat_mode")
    return mode


def _number(value: object) -> float:
    if type(value) is bool or type(value) not in (int, float):
        raise ObservationError("position_invalid")
    number = float(value)
    if number != number or number in (float("inf"), float("-inf")):
        raise ObservationError("position_invalid")
    return number


def check_plugin_sound_publish(
    *,
    source: str,
    mode: object = None,
    x: object = None,
    y: object = None,
    z: object = None,
    enabled: bool = True,
    separate_grant: bool = False,
    stores: bool = False,
    delegates: bool = False,
    publishes: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one sound ask. Nothing is published and nobody is listed."""
    kind = _source(source)
    spoken = _mode(mode)
    present = x is not None or y is not None or z is not None
    point: tuple[float, float, float] | None = None
    if present:
        if x is None or y is None or z is None:
            raise ObservationError("position_invalid")
        point = (_number(x), _number(y), _number(z))
    if _bool(enabled, "enabled") is False:
        raise ObservationError("plugin_disabled")
    _refuse(separate_grant, "separate_grant", "separate_grant")
    _refuse(stores, "stores", "does_not_store")
    _refuse(delegates, "delegates", "not_delegable")
    _refuse(publishes, "publishes", "does_not_publish")
    _refuse(joins, "joins", "does_not_join")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "plugin_sound_publish",
        "readable": True,
        "stored": False,
        "published": False,
        "hears": False,
        "delegable": False,
        "joins": False,
        "separate_grant": False,
        "action_id": "sound.publish",
        "permission_id": "sound.publish",
        "scope": "session",
        "source": kind,
        "mode": spoken,
        "placed": point is not None,
        "x": None if point is None else point[0],
        "y": None if point is None else point[1],
        "z": None if point is None else point[2],
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
