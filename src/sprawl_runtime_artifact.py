"""Observe a runtime artifact claim. Nothing is stored.

protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3 Artifact Coordination:
artifacts are shared room objects. artifact edits are single-writer. lock
acquisition is explicit. lock release is explicit or timeout-based.
collaboration is not implied by room presence.

This function does not lock, write, or store an artifact. It opens no file,
socket, database, or clock, calls no Solana, and returns no balance.
"""

from __future__ import annotations

_ACTIONS = frozenset(
    {
        "share",
        "inspect",
        "acquire_lock",
        "release_lock",
        "release_timeout",
        "write",
    }
)


class ObservationError(Exception):
    """Refusal from a local observation check. Reason is ``code``."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def check_runtime_artifact(
    *,
    action: str,
    lock_held: bool,
    presence_implies_write: bool,
) -> dict:
    """Check one artifact-coordination claim. Keyword-only. Stores nothing.

    protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3 Artifact Coordination:
    artifacts are shared room objects. artifact edits are single-writer. lock
    acquisition is explicit. lock release is explicit or timeout-based.
    collaboration is not implied by room presence.

    This function does not lock, write, or store an artifact. It opens no file,
    socket, database, or clock, calls no Solana, and returns no balance.
    """
    if not isinstance(action, str) or action == "":
        raise ObservationError("action_missing")
    if lock_held is not True and lock_held is not False:
        raise ObservationError("dishonest_claim")
    if presence_implies_write is not True and presence_implies_write is not False:
        raise ObservationError("dishonest_claim")
    if action not in _ACTIONS:
        raise ObservationError("action_unknown")
    if presence_implies_write is True:
        raise ObservationError("presence_not_write")
    if action == "write" and lock_held is False:
        raise ObservationError("single_writer")
    return {
        "accepted": True,
        "action": action,
        "stored": False,
    }
