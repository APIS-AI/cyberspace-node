"""Check one item event shape. This module writes nothing.

protocol/specs/SPRAWL_INVENTORY_SPEC_V1.md section 13.
An event is an append-only record. Nothing here is stored, signed, or charged.
"""

from __future__ import annotations


class ItemEventError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_EVENT_TYPES = frozenset(
    {
        "item.definition_created",
        "item.definition_status_changed",
        "item.created",
        "item.destroyed",
        "item.status_changed",
        "item.possession_changed",
        "item.spawned_in_node",
        "item.returned_to_owner",
        "item.return_batch",
        "item.recall_requested",
        "item.recall_denied",
        "item.placed_in_container",
        "item.removed_from_container",
        "item.quantity_split",
        "item.quantity_merged",
    }
)

_DEFINITION_EVENTS = frozenset(
    {
        "item.definition_created",
        "item.definition_status_changed",
    }
)

_EMPTY_PRIOR_OK = frozenset(
    {
        "item.definition_created",
        "item.created",
    }
)


def _required_text(value: object, code: str) -> str:
    if type(value) is not str or value == "":
        raise ItemEventError(code)
    return value


def _subject(event_type: str, item_id: object, definition_id: object) -> tuple[str, str]:
    if type(item_id) is not str or type(definition_id) is not str:
        raise ItemEventError("subject_missing")
    if event_type in _DEFINITION_EVENTS:
        if definition_id == "":
            raise ItemEventError("subject_missing")
    elif item_id == "":
        raise ItemEventError("subject_missing")
    return item_id, definition_id


def _prior(event_type: str, prior_state_ref: object) -> str:
    if type(prior_state_ref) is not str:
        raise ItemEventError("prior_missing")
    if prior_state_ref == "" and event_type not in _EMPTY_PRIOR_OK:
        raise ItemEventError("prior_missing")
    return prior_state_ref


def _no_rewrite(value: object) -> None:
    if type(value) is not bool or value:
        raise ItemEventError("history_rewrite")


def check_item_event(
    *,
    event_id: str,
    event_type: str,
    actor_subject_id: str,
    occurred_at: str,
    prior_state_ref: str,
    item_id: str = "",
    definition_id: str = "",
    rewrites_history: bool = False,
) -> dict[str, object]:
    """Accept one item event. The record is not stored."""
    event = _required_text(event_id, "id_missing")
    actor = _required_text(actor_subject_id, "id_missing")
    when = _required_text(occurred_at, "id_missing")
    if type(event_type) is not str or event_type not in _EVENT_TYPES:
        raise ItemEventError("bad_event")
    item, definition = _subject(event_type, item_id, definition_id)
    prior = _prior(event_type, prior_state_ref)
    _no_rewrite(rewrites_history)
    return {
        "event_id": event,
        "event_type": event_type,
        "actor_subject_id": actor,
        "occurred_at": when,
        "prior_state_ref": prior,
        "item_id": item,
        "definition_id": definition,
        "rewrites_history": False,
        "appended": True,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
    }
