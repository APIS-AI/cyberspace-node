"""Observe Sprawl room lifecycle transitions without performing them.

Cites protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3 Room Lifecycle.

Actions are create, join, leave, complete, and archive. A room must be complete
before it is archived. Completed rooms are not deleted silently.

check_runtime_room does not create, join, leave, complete, archive, or delete a
room. It writes nothing, opens no file, socket, database, or clock, calls no
Solana, and returns no balance.
"""

from __future__ import annotations

_ACTIONS = frozenset({"create", "join", "leave", "complete", "archive", "delete"})
_STATUSES = frozenset({"active", "complete", "archived"})
_OPEN_ACTIONS = frozenset({"create", "join", "leave", "complete"})


class ObservationError(Exception):
    """Rejected room-lifecycle observation. The reason is .code."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def check_runtime_room(*, action: str, status: str) -> dict:
    """Observe whether a room action is allowed for a status.

    Cites protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3 Room Lifecycle.

    Actions are create, join, leave, complete, and archive. A room must be
    complete before it is archived. Completed rooms are not deleted silently.

    This function does not create, join, leave, complete, archive, or delete a
    room. It writes nothing, opens no file, socket, database, or clock, calls no
    Solana, and returns no balance.
    """
    if not isinstance(action, str) or action == "":
        raise ObservationError("action_missing")
    if not isinstance(status, str) or status == "":
        raise ObservationError("status_missing")
    if action not in _ACTIONS:
        raise ObservationError("action_unknown")
    if status not in _STATUSES:
        raise ObservationError("status_unknown")
    if action == "delete":
        raise ObservationError("silent_delete")
    if action == "archive" and status != "complete":
        raise ObservationError("archive_before_complete")
    if action == "archive" and status == "complete":
        return {"accepted": True, "action": "archive", "stored": False}
    if action in _OPEN_ACTIONS and status == "archived":
        raise ObservationError("room_closed")
    return {
        "accepted": True,
        "action": action,
        "status": status,
        "stored": False,
    }
