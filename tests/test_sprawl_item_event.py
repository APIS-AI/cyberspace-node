"""Refusals and two accepted item-event shapes."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_item_event import ItemEventError, check_item_event


_ITEM_EVENTS = (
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
)

_NEEDS_PRIOR = (
    "item.definition_status_changed",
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
)


def _call(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "event_id": "evt-1",
        "event_type": "item.created",
        "actor_subject_id": "actor-1",
        "occurred_at": "2026-10-06T00:00:00Z",
        "prior_state_ref": "",
        "item_id": "item-1",
        "definition_id": "",
        "rewrites_history": False,
    }
    fields.update(overrides)
    return check_item_event(**fields)  # type: ignore[arg-type]


def _refuse(code: str, **overrides: object) -> None:
    with pytest.raises(ItemEventError) as caught:
        _call(**overrides)
    assert caught.value.code == code


def test_bad_event() -> None:
    _refuse("bad_event", event_type="item.nope")


@pytest.mark.parametrize("field", ["event_id", "actor_subject_id", "occurred_at"])
def test_id_missing(field: str) -> None:
    _refuse("id_missing", **{field: ""})


@pytest.mark.parametrize(
    "event_type",
    ["item.definition_created", "item.definition_status_changed"],
)
def test_definition_subject_missing(event_type: str) -> None:
    prior = "" if event_type == "item.definition_created" else "evt-0"
    _refuse(
        "subject_missing",
        event_type=event_type,
        prior_state_ref=prior,
        definition_id="",
        item_id="item-1",
    )


@pytest.mark.parametrize("event_type", _ITEM_EVENTS)
def test_item_subject_missing(event_type: str) -> None:
    prior = "" if event_type == "item.created" else "evt-0"
    _refuse(
        "subject_missing",
        event_type=event_type,
        prior_state_ref=prior,
        item_id="",
        definition_id="def-1",
    )


@pytest.mark.parametrize("event_type", _NEEDS_PRIOR)
def test_prior_missing(event_type: str) -> None:
    if event_type == "item.definition_status_changed":
        _refuse(
            "prior_missing",
            event_type=event_type,
            prior_state_ref="",
            definition_id="def-1",
            item_id="",
        )
    else:
        _refuse(
            "prior_missing",
            event_type=event_type,
            prior_state_ref="",
            item_id="item-1",
        )


def test_history_rewrite() -> None:
    _refuse("history_rewrite", rewrites_history=True)


def test_accepts_first_create() -> None:
    got = _call()
    assert got == {
        "event_id": "evt-1",
        "event_type": "item.created",
        "actor_subject_id": "actor-1",
        "occurred_at": "2026-10-06T00:00:00Z",
        "prior_state_ref": "",
        "item_id": "item-1",
        "definition_id": "",
        "rewrites_history": False,
        "appended": True,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
    }


def test_accepts_later_possession_change() -> None:
    got = _call(
        event_id="evt-2",
        event_type="item.possession_changed",
        occurred_at="2026-10-06T00:01:00Z",
        prior_state_ref="evt-1",
        item_id="item-1",
    )
    assert got == {
        "event_id": "evt-2",
        "event_type": "item.possession_changed",
        "actor_subject_id": "actor-1",
        "occurred_at": "2026-10-06T00:01:00Z",
        "prior_state_ref": "evt-1",
        "item_id": "item-1",
        "definition_id": "",
        "rewrites_history": False,
        "appended": True,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
    }
