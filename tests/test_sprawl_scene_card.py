from __future__ import annotations

import inspect
import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_scene_card as cards


_CARDS = (
    "world",
    "current_room",
    "participants",
    "portals",
    "scene_objects",
    "movement_state",
)


def _card(**overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "card": "world",
        "count": 1,
        "summary": "one compact room",
        "changed": ["door"],
        "raw_dump": False,
        "heartbeat_flood": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return cards.check_scene_card(**body)  # type: ignore[arg-type]


def _refuses(code: str, **overrides: object) -> None:
    try:
        _card(**overrides)
    except cards.ObservationError as exc:
        assert exc.code == code
        assert exc.args == (code,)
    else:
        raise AssertionError(code)


def _accepted(result: dict[str, object], card: str, count: int, changed_count: int) -> None:
    assert result == {
        "kind": "scene_card",
        "card": card,
        "count": count,
        "compact": True,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "changed_count": changed_count,
    }


def test_keyword_only_and_no_runtime_import() -> None:
    signature = inspect.signature(cards.check_scene_card)
    assert list(signature.parameters) == [
        "card",
        "count",
        "summary",
        "changed",
        "raw_dump",
        "heartbeat_flood",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    ]
    for parameter in signature.parameters.values():
        assert parameter.kind is inspect.Parameter.KEYWORD_ONLY
    source = (NODE / "src" / "sprawl_scene_card.py").read_text(encoding="utf-8")
    assert "import sprawl_node_runtime" not in source
    assert "import solana" not in source.lower()
    try:
        cards.check_scene_card("world", 0, "empty room", [])  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")


def test_every_card_name_is_compact_and_unstored() -> None:
    for name in _CARDS:
        quiet = _card(card=name, count=0, summary="nothing new", changed=[])
        _accepted(quiet, name, 0, 0)
        changed = _card(card=name, count=2, summary="two updates", changed=["a", "b"])
        _accepted(changed, name, 2, 2)
        again = _card(card=name, count=2, summary="two updates", changed=["a", "b"])
        _accepted(again, name, 2, 2)


def test_every_refusal() -> None:
    _refuses("bad_card", card="inventory")
    _refuses("bad_card", card="")
    _refuses("bad_card", card="World")
    _refuses("bad_card", card=None)
    _refuses("bad_card", card=1)
    _refuses("bad_count", count=-1)
    _refuses("bad_count", count=True)
    _refuses("bad_count", count=1.0)
    _refuses("bad_count", count="1")
    _refuses("bad_count", count=None)
    _refuses("bad_summary", summary="")
    _refuses("bad_summary", summary="   ")
    _refuses("bad_summary", summary=None)
    _refuses("bad_summary", summary=12)
    _refuses("bad_summary", summary="x" * 241)
    _refuses("unrelated", summary="shows a balance")
    _refuses("unrelated", summary="Balance due")
    _refuses("unrelated", summary="no BALANCE here")
    _refuses("bad_changed", changed=None)
    _refuses("bad_changed", changed=("door",))
    _refuses("bad_changed", changed="door")
    _refuses("bad_changed", changed={"door": 1})
    _refuses("raw_dump", raw_dump=True)
    _refuses("heartbeat_flood", heartbeat_flood=True)
    _refuses("holds_sol", holds_sol=True)
    _refuses("writes_balance", writes_balance=True)
    _refuses("routes_sol", routes_sol=True)


def test_balance_as_part_of_another_word_stays_a_summary() -> None:
    result = _card(summary="the door is unbalanced", count=3, changed=[1, 2, 3])
    _accepted(result, "world", 3, 3)
    edge = _card(summary="x" * 240, count=0, changed=[])
    _accepted(edge, "world", 0, 0)
