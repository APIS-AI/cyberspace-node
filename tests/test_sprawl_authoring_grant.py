from __future__ import annotations

import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_authoring_grant as grants


_ACTIONS = (
    "room.create",
    "room.edit",
    "room.delete",
    "portal.create",
    "portal.edit",
    "portal.delete",
    "portal.place",
)
_EDIT_FIELDS = ("move", "resize", "bounds", "chat_binding", "map_visibility")


def _grant(**overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "action": "room.create",
        "permissions": ["room.create"],
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "moves_hold": False,
    }
    body.update(overrides)
    return grants.check_authoring_grant(**body)  # type: ignore[arg-type]


def _refuses(code: str, **overrides: object) -> None:
    try:
        _grant(**overrides)
    except grants.AuthoringError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _accepted(granted: dict[str, object], action: str) -> None:
    assert granted["kind"] == "authoring_grant"
    assert granted["action"] == action
    assert granted["stored"] is False
    assert granted["geometry_changed"] is False
    assert granted["holds_sol"] is False
    assert granted["writes_balance"] is False
    assert granted["routes_sol"] is False
    assert granted["moves_hold"] is False


def test_each_action_matches_its_permission_key() -> None:
    for action in _ACTIONS:
        if action == "portal.place":
            granted = _grant(
                action=action,
                permissions=["portal.create"],
                receiving_room_edit=True,
                only_possession=False,
            )
        else:
            granted = _grant(action=action, permissions=[action])
        _accepted(granted, action)
        assert granted["stored"] is False
    via_edit = _grant(
        action="portal.place",
        permissions=["portal.edit"],
        receiving_room_edit=True,
    )
    _accepted(via_edit, "portal.place")
    for action in _ACTIONS:
        if action == "portal.place":
            _refuses(
                "missing_permission",
                action=action,
                permissions=["room.edit"],
                receiving_room_edit=True,
            )
        else:
            _refuses("missing_permission", action=action, permissions=[])


def test_room_edit_fields_still_require_room_edit() -> None:
    for field in _EDIT_FIELDS:
        granted = _grant(
            action="room.edit",
            permissions=["room.edit"],
            field=field,
        )
        _accepted(granted, "room.edit")
        assert granted["field"] == field
        assert granted["geometry_changed"] is False
        _refuses(
            "missing_permission",
            action="room.edit",
            permissions=["room.create"],
            field=field,
        )
    plain = _grant(action="room.edit", permissions=["room.edit"])
    assert plain["field"] is None
    _refuses("bad_field", action="room.edit", permissions=["room.edit"], field="teleport")
    _refuses("bad_field", action="room.edit", permissions=["room.edit"], field="")
    _refuses("missing_permission", action="room.edit", permissions=["portal.edit"], field="move")


def test_archive_and_complete_still_require_room_delete() -> None:
    for retire in ("archive", "complete"):
        granted = _grant(
            action="room.delete",
            permissions=["room.delete"],
            retire=retire,
        )
        _accepted(granted, "room.delete")
        assert granted["retire"] == retire
        _refuses(
            "missing_permission",
            action="room.delete",
            permissions=["room.edit"],
            retire=retire,
        )
    plain = _grant(action="room.delete", permissions=["room.delete"])
    assert plain["retire"] is None
    _refuses("bad_retire", action="room.delete", permissions=["room.delete"], retire="drop")
    _refuses("bad_retire", action="room.delete", permissions=["room.delete"], retire="")


def test_portal_placement_with_and_without_room_edit() -> None:
    placed = _grant(
        action="portal.place",
        permissions=["portal.create"],
        receiving_room_edit=True,
        only_possession=False,
    )
    _accepted(placed, "portal.place")
    edited = _grant(
        action="portal.place",
        permissions=["portal.edit", "room.edit"],
        receiving_room_edit=True,
    )
    _accepted(edited, "portal.place")
    _refuses(
        "needs_room_edit",
        action="portal.place",
        permissions=["portal.create"],
        receiving_room_edit=False,
    )
    _refuses(
        "needs_room_edit",
        action="portal.place",
        permissions=["portal.create", "room.edit"],
        receiving_room_edit=False,
    )
    _refuses(
        "missing_permission",
        action="portal.place",
        permissions=["room.edit"],
        receiving_room_edit=True,
    )
    _refuses(
        "missing_permission",
        action="portal.place",
        permissions=["portal.delete"],
        receiving_room_edit=True,
    )


def test_possession_alone_cannot_place_a_portal_end() -> None:
    _refuses(
        "possession_insufficient",
        action="portal.place",
        permissions=["portal.create"],
        receiving_room_edit=True,
        only_possession=True,
    )
    _refuses(
        "possession_insufficient",
        action="portal.place",
        permissions=[],
        receiving_room_edit=False,
        only_possession=True,
    )
    held = ["portal.create"]
    before = list(held)
    granted = _grant(
        action="portal.place",
        permissions=held,
        receiving_room_edit=True,
        only_possession=False,
    )
    _accepted(granted, "portal.place")
    assert held == before


def test_each_refusal_code() -> None:
    _refuses("bad_action", action="room.move", permissions=["room.edit"])
    _refuses("bad_action", action="portal.archive", permissions=["portal.delete"])
    _refuses("bad_action", action="", permissions=["room.create"])
    _refuses("missing_permission", action="room.create", permissions=["room.edit"])
    _refuses("missing_permission", action="portal.create", permissions=["portal.edit"])
    _refuses("missing_permission", action="portal.delete", permissions=[])
    _refuses("bad_field", action="room.edit", permissions=["room.edit"], field="shape")
    _refuses("bad_retire", action="room.delete", permissions=["room.delete"], retire="hide")
    _refuses(
        "needs_room_edit",
        action="portal.place",
        permissions=["portal.edit"],
        receiving_room_edit=False,
    )
    _refuses(
        "possession_insufficient",
        action="portal.place",
        permissions=["portal.edit"],
        receiving_room_edit=True,
        only_possession=True,
    )
    _refuses("moves_hold", action="room.create", permissions=["room.create"], moves_hold=True)
    _refuses("holds_sol", action="room.edit", permissions=["room.edit"], holds_sol=True)
    _refuses(
        "writes_balance",
        action="room.delete",
        permissions=["room.delete"],
        writes_balance=True,
    )
    _refuses(
        "routes_sol",
        action="portal.delete",
        permissions=["portal.delete"],
        routes_sol=True,
    )
    _refuses("moves_hold", moves_hold=1)
    _refuses("holds_sol", holds_sol=1)
    _refuses("writes_balance", writes_balance=1)
    _refuses("routes_sol", routes_sol=1)


def test_calls_are_keyword_only_and_the_module_writes_nothing() -> None:
    try:
        grants.check_authoring_grant("room.create", ["room.create"])  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("keyword-only")
    source = (NODE / "src" / "sprawl_authoring_grant.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "sqlite" not in lowered
    assert "insert" not in lowered
    assert "open(" not in lowered
    assert "import sprawl_" not in lowered
    assert "from sprawl_" not in lowered
    assert "import solana" not in lowered
    assert "from solana" not in lowered
    assert "signature" not in lowered
