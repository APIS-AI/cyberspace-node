"""Observe suspend, quarantine, clear, and destroy on one item.

protocol/specs/SPRAWL_INVENTORY_SPEC_V1.md sections 11 and 12.1 through 12.3.
Suspension blocks transfer, non-owner placement, and control exercise.
Quarantine names a reason and an authority. Clearing needs equal or higher
rank than the imposer, unless a dispute is already resolved. Destruction keeps
the record. This module writes nothing, stores no signature, and keeps no balance.
"""

from __future__ import annotations


class ItemGovernanceError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_RANK = {"owner": 1, "node_operator": 2, "registry": 3}
_ROLES = frozenset(_RANK)
_SUSPEND_ACTIONS = frozenset({"inspect", "transfer", "place", "exercise"})
_CLEAR_FROM = frozenset({"suspended", "quarantined"})
_QUARANTINE_TO = frozenset({"active", "suspended", "destroyed"})
_DESTROY_REASONS = frozenset(
    {"owner_request", "quarantine_void", "crafting", "bridge_burn"}
)
_QUARANTINE_ACTORS = frozenset({"node_operator", "registry"})


def _item(value: object) -> str:
    if type(value) is not str or value == "":
        raise ItemGovernanceError("id_missing")
    return value


def _text(value: object, code: str) -> str:
    if type(value) is not str or value == "":
        raise ItemGovernanceError(code)
    return value


def check_item_suspend(
    *,
    item_id: str,
    actor_role: str,
    action: str,
) -> dict[str, object]:
    """Say what a suspended item still allows. No balance is written."""
    item = _item(item_id)
    if type(actor_role) is not str or actor_role not in _ROLES:
        raise ItemGovernanceError("suspend_denied")
    if type(action) is not str or action not in _SUSPEND_ACTIONS:
        raise ItemGovernanceError("bad_action")
    if action == "transfer":
        raise ItemGovernanceError("transfer_blocked")
    if action == "place" and actor_role != "owner":
        raise ItemGovernanceError("place_blocked")
    if action == "exercise":
        raise ItemGovernanceError("exercise_blocked")
    return {
        "kind": "item_suspend",
        "item_id": item,
        "actor_role": actor_role,
        "action": action,
        "allowed": True,
        "exercised": False,
        "event": "",
        "lifecycle": "suspended",
        "holds_sol": False,
        "writes_balance": False,
    }


def check_item_quarantine(
    *,
    item_id: str,
    actor_role: str,
    reason: str,
    authority_ref: str,
) -> dict[str, object]:
    """Accept one quarantine. The owner cannot impose it. No balance is written."""
    item = _item(item_id)
    if type(actor_role) is not str or actor_role not in _QUARANTINE_ACTORS:
        raise ItemGovernanceError("quarantine_denied")
    cause = _text(reason, "reason_missing")
    authority = _text(authority_ref, "authority_missing")
    return {
        "kind": "item_quarantine",
        "item_id": item,
        "actor_role": actor_role,
        "reason": cause,
        "authority_ref": authority,
        "lifecycle": "quarantined",
        "transfer_blocked": True,
        "exercise_blocked": True,
        "event": "item.status_changed",
        "holds_sol": False,
        "writes_balance": False,
    }


def check_item_clear(
    *,
    item_id: str,
    from_lifecycle: str,
    to_lifecycle: str,
    imposer_role: str,
    actor_role: str,
    dispute_resolved: bool,
) -> dict[str, object]:
    """Lift a suspension or resolve a quarantine. The record stays. No balance is written."""
    item = _item(item_id)
    if type(from_lifecycle) is not str or from_lifecycle not in _CLEAR_FROM:
        raise ItemGovernanceError("bad_state")
    if from_lifecycle == "suspended":
        allowed_target = to_lifecycle == "active"
    else:
        allowed_target = type(to_lifecycle) is str and to_lifecycle in _QUARANTINE_TO
    if not allowed_target:
        raise ItemGovernanceError("bad_transition")
    resolved = dispute_resolved is True
    if not resolved:
        imposer_rank = _RANK.get(imposer_role) if type(imposer_role) is str else None
        actor_rank = _RANK.get(actor_role) if type(actor_role) is str else None
        if imposer_rank is None or actor_rank is None or actor_rank < imposer_rank:
            raise ItemGovernanceError("authority_low")
    destroyed = to_lifecycle == "destroyed"
    return {
        "kind": "item_clear",
        "item_id": item,
        "from_lifecycle": from_lifecycle,
        "to_lifecycle": to_lifecycle,
        "imposer_role": imposer_role,
        "actor_role": actor_role,
        "dispute_resolved": resolved,
        "record_kept": True,
        "deleted": False,
        "event": "item.destroyed" if destroyed else "item.status_changed",
        "lifecycle": to_lifecycle,
        "holds_sol": False,
        "writes_balance": False,
    }


def check_item_destroy(
    *,
    item_id: str,
    actor_role: str,
    reason: str,
    lifecycle: str,
) -> dict[str, object]:
    """Accept one destruction. The record stays readable. No balance is written."""
    item = _item(item_id)
    if type(reason) is not str or reason not in _DESTROY_REASONS:
        raise ItemGovernanceError("bad_reason")
    if type(actor_role) is not str or actor_role not in _ROLES:
        raise ItemGovernanceError("destroy_denied")
    if reason == "owner_request" and actor_role != "owner":
        raise ItemGovernanceError("destroy_denied")
    if reason == "quarantine_void" and (
        lifecycle != "quarantined" or actor_role not in _QUARANTINE_ACTORS
    ):
        raise ItemGovernanceError("destroy_denied")
    return {
        "kind": "item_destroy",
        "item_id": item,
        "actor_role": actor_role,
        "reason": reason,
        "lifecycle": lifecycle,
        "record_kept": True,
        "deleted": False,
        "event": "item.destroyed",
        "holds_sol": False,
        "writes_balance": False,
    }
