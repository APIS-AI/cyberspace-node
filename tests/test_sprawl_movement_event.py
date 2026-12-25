from __future__ import annotations

import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_movement_event as movement


_BASE = {
    "kind": "movement_event",
    "emitted": True,
    "compact": True,
    "stored": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _card(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "event_kind": "position_changed",
        "reason": None,
        "compact": True,
        "snapshot": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    payload.update(overrides)
    return movement.check_movement_event(**payload)


def _refuses(code: str, **overrides: object) -> None:
    try:
        _card(**overrides)
    except movement.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_position_changed() -> None:
    card = _card()
    assert card == {**_BASE, "event_kind": "position_changed"}
    assert "reason" not in card


def test_room_transition_ignores_reason() -> None:
    card = _card(event_kind="room_transition", reason="unused")
    assert card == {**_BASE, "event_kind": "room_transition"}
    assert "reason" not in card


def test_portal_traversal_ignores_empty_reason() -> None:
    card = _card(event_kind="portal_traversal", reason="")
    assert card == {**_BASE, "event_kind": "portal_traversal"}
    assert "reason" not in card


def test_move_rejected_includes_reason() -> None:
    card = _card(event_kind="move_rejected", reason="door shut")
    assert card == {
        **_BASE,
        "event_kind": "move_rejected",
        "reason": "door shut",
    }
    assert card["stored"] is False
    assert card["holds_sol"] is False
    assert card["writes_balance"] is False
    assert card["routes_sol"] is False
    assert card["emitted"] is True
    assert card["compact"] is True


def test_refuses_bad_event() -> None:
    _refuses("bad_event", event_kind="teleport")
    _refuses("bad_event", event_kind="")
    _refuses("bad_event", event_kind=None)
    _refuses("bad_event", event_kind="position changed")


def test_refuses_reason_missing() -> None:
    _refuses("reason_missing", event_kind="move_rejected")
    _refuses("reason_missing", event_kind="move_rejected", reason=None)
    _refuses("reason_missing", event_kind="move_rejected", reason="")


def test_refuses_heavy_snapshot() -> None:
    _refuses("heavy_snapshot", snapshot=True)
    _refuses("heavy_snapshot", event_kind="portal_traversal", snapshot=True)


def test_refuses_not_compact() -> None:
    _refuses("not_compact", compact=False)


def test_refuses_holds_sol() -> None:
    _refuses("holds_sol", holds_sol=True)


def test_refuses_writes_balance() -> None:
    _refuses("writes_balance", writes_balance=True)


def test_refuses_routes_sol() -> None:
    _refuses("routes_sol", routes_sol=True)


def test_keyword_only() -> None:
    try:
        movement.check_movement_event("position_changed")
    except TypeError:
        return
    raise AssertionError("positional")
