"""Observe one compact scene card.

A scene card is an inspect surface for world, current room, participants,
portals, scene objects, or movement state. It is not a raw world dump, and a
repeat inspect does not flood a heartbeat.

This module writes nothing, stores nothing, calls no Solana, keeps no balance,
and does not import the node runtime.
"""

from __future__ import annotations

_CARDS = frozenset(
    {
        "world",
        "current_room",
        "participants",
        "portals",
        "scene_objects",
        "movement_state",
    }
)
_SUMMARY_LIMIT = 240


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _balance_word(summary: str) -> bool:
    word: list[str] = []
    for char in summary.lower():
        if char.isalpha():
            word.append(char)
            continue
        if word and "".join(word) == "balance":
            return True
        word = []
    return bool(word) and "".join(word) == "balance"


def _refuse_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_scene_card(
    *,
    card: str,
    count: int,
    summary: str,
    changed: list[object],
    raw_dump: bool = False,
    heartbeat_flood: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Accept one compact scene card. Nothing is stored and no value moves."""
    if type(card) is not str or card not in _CARDS:
        raise ObservationError("bad_card")
    if type(count) is not int or count < 0:
        raise ObservationError("bad_count")
    if type(summary) is not str or summary.strip() == "" or len(summary) > _SUMMARY_LIMIT:
        raise ObservationError("bad_summary")
    if _balance_word(summary):
        raise ObservationError("unrelated")
    if type(changed) is not list:
        raise ObservationError("bad_changed")
    _refuse_true(raw_dump, "raw_dump")
    _refuse_true(heartbeat_flood, "heartbeat_flood")
    _refuse_true(holds_sol, "holds_sol")
    _refuse_true(writes_balance, "writes_balance")
    _refuse_true(routes_sol, "routes_sol")
    return {
        "kind": "scene_card",
        "card": card,
        "count": count,
        "compact": True,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "changed_count": len(changed),
    }
