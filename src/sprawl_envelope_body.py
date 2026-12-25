"""Observe an opaque protocol body without interpreting it.

protocol/specs/SPRAWL_PROTOCOL_ENVELOPE_SPEC_V1.md sections 8 and 9.
This check writes nothing, stores nothing, and calls no Solana.
It keeps no balance and does not import the node runtime or any other sprawl module.
Meaning belongs to higher layers. Unknown fields stay preserved. Unknown kinds are ignored.
"""

from __future__ import annotations

_LIMITED_REASONS = frozenset({"auth", "routing", "registry", "lock"})


class ObservationError(Exception):
    """Refusal from check_opaque_body. code is the refusal id."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def check_opaque_body(
    *,
    interpreted: bool = False,
    reason: str | None = None,
    unknown_field_dropped: bool = False,
    unknown_kind_fatal: bool = False,
    names_renderer: bool = False,
    names_media: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Observe one opaque body. Keyword-only. The call stores nothing.

    A body is not sampled or interpreted. Limited interpretation is reported
    only when interpreted is true and reason is auth, routing, registry, or lock.
    """
    if interpreted is True and reason not in _LIMITED_REASONS:
        raise ObservationError("body_interpreted")
    if unknown_field_dropped is True:
        raise ObservationError("field_dropped")
    if unknown_kind_fatal is True:
        raise ObservationError("kind_fatal")
    if names_renderer is True:
        raise ObservationError("renderer")
    if names_media is True:
        raise ObservationError("raw_media")
    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")

    seen: dict[str, object] = {
        "kind": "opaque_body",
        "readable": True,
        "stored": False,
        "opaque": True,
        "fields_preserved": True,
    }
    if interpreted is True:
        seen["reason"] = reason
        seen["limited_to"] = reason
    seen["holds_sol"] = False
    seen["writes_balance"] = False
    seen["routes_sol"] = False
    return seen
