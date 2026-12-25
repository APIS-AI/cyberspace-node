"""Tests for room lifecycle observation.

Cites protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3 Room Lifecycle.

Actions are create, join, leave, complete, and archive. A room must be complete
before it is archived. Completed rooms are not deleted silently. These tests
only observe check_runtime_room. They do not create, join, leave, complete,
archive, or delete a room.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_runtime_room import ObservationError, check_runtime_room

_OPEN_ACTIONS = ("create", "join", "leave", "complete")
_OPEN_STATUSES = ("active", "complete")
_STATUSES = ("active", "complete", "archived")


@pytest.mark.parametrize("action", _OPEN_ACTIONS)
@pytest.mark.parametrize("status", _OPEN_STATUSES)
def test_open_actions_accepted(action: str, status: str) -> None:
    assert check_runtime_room(action=action, status=status) == {
        "accepted": True,
        "action": action,
        "status": status,
        "stored": False,
    }


def test_archive_only_when_complete() -> None:
    assert check_runtime_room(action="archive", status="complete") == {
        "accepted": True,
        "action": "archive",
        "stored": False,
    }


@pytest.mark.parametrize("status", ("active", "archived"))
def test_archive_before_complete(status: str) -> None:
    with pytest.raises(ObservationError) as exc:
        check_runtime_room(action="archive", status=status)
    assert exc.value.code == "archive_before_complete"


@pytest.mark.parametrize("action", _OPEN_ACTIONS)
def test_room_closed_when_archived(action: str) -> None:
    with pytest.raises(ObservationError) as exc:
        check_runtime_room(action=action, status="archived")
    assert exc.value.code == "room_closed"


@pytest.mark.parametrize("status", _STATUSES)
def test_silent_delete(status: str) -> None:
    with pytest.raises(ObservationError) as exc:
        check_runtime_room(action="delete", status=status)
    assert exc.value.code == "silent_delete"


def test_action_unknown() -> None:
    with pytest.raises(ObservationError) as exc:
        check_runtime_room(action="resize", status="active")
    assert exc.value.code == "action_unknown"


def test_status_unknown() -> None:
    with pytest.raises(ObservationError) as exc:
        check_runtime_room(action="create", status="open")
    assert exc.value.code == "status_unknown"


@pytest.mark.parametrize("action", ("", None))
def test_action_missing(action: object) -> None:
    with pytest.raises(ObservationError) as exc:
        check_runtime_room(action=action, status="active")
    assert exc.value.code == "action_missing"


@pytest.mark.parametrize("status", ("", None))
def test_status_missing(status: object) -> None:
    with pytest.raises(ObservationError) as exc:
        check_runtime_room(action="create", status=status)
    assert exc.value.code == "status_missing"


def test_positional_type_error() -> None:
    with pytest.raises(TypeError):
        check_runtime_room("create", "active")
