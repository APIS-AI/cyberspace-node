"""Who can hear chat and sound, and how long or how often they may speak.

A parcel emits in public and receives outside chat unless its owner says
otherwise. A renter may set a shorter message and a slower rate, and neither
can pass the node owner's cap. Whisper is 10 meters. Say is 20 meters. Shout
reaches every parcel on the node that receives outside chat. Sound uses the
same reach. Nothing here is stored, and nothing here holds SOL.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any


WHISPER_METERS = 10.0
SAY_METERS = 20.0
MODES = ("whisper", "say", "shout")
SOUND_SOURCES = ("voice", "stream", "user_sound", "plugin")
MAX_CHAT_CHARS = 8000
MAX_CHAT_PER_MINUTE = 600
_RANGES = {"whisper": WHISPER_METERS, "say": SAY_METERS}
_RELEASED = frozenset({"ended", "cancelled", "canceled", "evicted", "expired", "inactive"})


class ChatReachError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def range_card() -> dict[str, Any]:
    return {
        "whisper_meters": WHISPER_METERS,
        "say_meters": SAY_METERS,
        "shout": "receiving_parcels",
    }


def normalize_mode(value: Any) -> str:
    mode = str(value or "say").strip().lower()
    if mode not in MODES:
        raise ChatReachError("invalid_chat_mode")
    return mode


def _whole_number(value: Any, *, code: str, upper: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ChatReachError(code)
    if value < 1 or value > upper:
        raise ChatReachError(code)
    return value


def node_chat_limits(max_chars: Any, max_per_minute: Any) -> tuple[int, int]:
    return (
        _whole_number(max_chars, code="invalid_chat_limit", upper=MAX_CHAT_CHARS),
        _whole_number(max_per_minute, code="invalid_chat_limit", upper=MAX_CHAT_PER_MINUTE),
    )


def read_node_chat(stored: Any, *, fallback_chars: int, fallback_per_minute: int) -> dict[str, Any]:
    raw = stored if isinstance(stored, dict) else {}
    chars_configured = "max_chars" in raw
    rate_configured = "max_per_minute" in raw
    chars = raw["max_chars"] if chars_configured else int(fallback_chars or 512)
    rate = raw["max_per_minute"] if rate_configured else int(fallback_per_minute or 120)
    try:
        limited = node_chat_limits(chars, rate)
    except ChatReachError:
        limited = node_chat_limits(512, 120)
        chars_configured = False
        rate_configured = False
    return {
        "max_chars": limited[0],
        "max_per_minute": limited[1],
        "chars_configured": chars_configured,
        "rate_configured": rate_configured,
    }


def parcel_cap(value: Any, node_cap: int) -> int | None:
    """None inherits the node cap. A set value cannot pass it."""
    if value is None:
        return None
    number = _whole_number(value, code="invalid_chat_limit", upper=MAX_CHAT_CHARS)
    if number > int(node_cap):
        raise ChatReachError("parcel_chat_limit_above_node")
    return number


def effective_limits(
    node_chars: int,
    node_rate: int,
    parcel_chars: int | None,
    parcel_rate: int | None,
) -> tuple[int, int]:
    chars = node_chars if parcel_chars is None else min(node_chars, parcel_chars)
    rate = node_rate if parcel_rate is None else min(node_rate, parcel_rate)
    return chars, rate


def read_parcel_chat(metadata: Any) -> dict[str, Any]:
    raw = {}
    if isinstance(metadata, dict):
        chat = metadata.get("chat")
        if isinstance(chat, dict):
            raw = chat
    emit = raw.get("emit_public", True)
    receive = raw.get("receive_outside", True)
    max_chars = raw.get("max_chars")
    max_rate = raw.get("max_per_minute")
    return {
        "emit_public": emit if isinstance(emit, bool) else True,
        "receive_outside": receive if isinstance(receive, bool) else True,
        "max_chars": max_chars if isinstance(max_chars, int) and not isinstance(max_chars, bool) else None,
        "max_per_minute": max_rate if isinstance(max_rate, int) and not isinstance(max_rate, bool) else None,
    }


def parcel_privacy(emit_public: Any, receive_outside: Any) -> dict[str, bool]:
    if not isinstance(emit_public, bool) or not isinstance(receive_outside, bool):
        raise ChatReachError("invalid_chat_privacy")
    return {"emit_public": emit_public, "receive_outside": receive_outside}


def rental_held(status: Any, end: Any, evicted: Any, *, now: datetime | None = None) -> bool:
    if str(evicted or "").strip():
        return False
    state = str(status or "").strip().lower()
    if state in _RELEASED:
        return False
    text = str(end or "").strip()
    if not text:
        return True
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return False
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    moment = now or datetime.now(UTC)
    return parsed > moment


def _position(value: Any) -> tuple[float, float, float] | None:
    if value is None:
        return None
    if not isinstance(value, (tuple, list)) or len(value) != 3:
        raise ChatReachError("position_invalid")
    try:
        point = (float(value[0]), float(value[1]), float(value[2]))
    except (TypeError, ValueError) as exc:
        raise ChatReachError("position_invalid") from exc
    if not all(number == number and abs(number) != float("inf") for number in point):
        raise ChatReachError("position_invalid")
    return point


def _distance(
    left: tuple[float, float, float] | None,
    right: tuple[float, float, float] | None,
) -> float | None:
    if left is None or right is None:
        return None
    return ((left[0] - right[0]) ** 2 + (left[1] - right[1]) ** 2 + (left[2] - right[2]) ** 2) ** 0.5


def hears(
    *,
    mode: Any,
    speaker_parcel: Any,
    listener_parcel: Any,
    speaker_position: Any,
    listener_position: Any,
    speaker_emits_public: Any = True,
    listener_receives_outside: Any = True,
) -> dict[str, Any]:
    """Whether the listener hears this chat or sound.

    Inside one parcel, whisper and say use meters and shout fills the parcel.
    Crossing a parcel boundary also needs the speaker to emit and the listener
    to receive. Both of those default to public. Open ground is not a parcel.
    """
    normalized = normalize_mode(mode)
    if not isinstance(speaker_emits_public, bool) or not isinstance(listener_receives_outside, bool):
        raise ChatReachError("invalid_chat_privacy")
    speaker = str(speaker_parcel or "").strip()
    listener = str(listener_parcel or "").strip()
    same = bool(speaker) and speaker == listener
    origin = _position(speaker_position)
    destination = _position(listener_position)
    result = {
        "hears": False,
        "mode": normalized,
        "reason": "",
        "same_parcel": same,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    if normalized == "shout":
        if same:
            result["hears"] = True
            result["reason"] = "same_parcel"
            return result
        if not speaker_emits_public:
            result["reason"] = "emit_private"
            return result
        if not listener_receives_outside:
            result["reason"] = "receive_closed"
            return result
        result["hears"] = True
        result["reason"] = "shout"
        return result
    distance = _distance(origin, destination)
    if distance is None:
        result["reason"] = "position_missing"
        return result
    if distance > _RANGES[normalized]:
        result["reason"] = "out_of_range"
        return result
    if not same:
        if not speaker_emits_public:
            result["reason"] = "emit_private"
            return result
        if not listener_receives_outside:
            result["reason"] = "receive_closed"
            return result
    result["hears"] = True
    result["reason"] = "same_parcel" if same else "in_range"
    return result


def check_sound_reach(
    *,
    source: Any,
    mode: Any,
    speaker_parcel: Any,
    listener_parcel: Any,
    speaker_position: Any,
    listener_position: Any,
    speaker_emits_public: Any = True,
    listener_receives_outside: Any = True,
) -> dict[str, Any]:
    """Voice, a DJ stream, a sound effect, and a plugin stream use chat reach."""
    kind = str(source or "").strip().lower()
    if kind not in SOUND_SOURCES:
        raise ChatReachError("bad_sound_source")
    result = hears(
        mode=mode,
        speaker_parcel=speaker_parcel,
        listener_parcel=listener_parcel,
        speaker_position=speaker_position,
        listener_position=listener_position,
        speaker_emits_public=speaker_emits_public,
        listener_receives_outside=listener_receives_outside,
    )
    result["source"] = kind
    result["kind"] = "sound"
    return result
