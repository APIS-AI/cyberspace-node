from __future__ import annotations

import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_provenance_event as provenance


ACTOR = "actor-1"


def _event(**overrides: object) -> dict[str, object]:
    payload = {
        "provenance_event_id": "prov-1",
        "asset_class": "item_instance",
        "asset_id": "item-1",
        "event_type": "provenance.item_crafted",
        "actor_subject_id": ACTOR,
        "occurred_at": "2026-10-05T00:00:00Z",
        "related_record_ref": "craft-1",
        "computes_split": False,
        "rewrites_history": False,
        "destroyed": False,
        "history_kept": True,
    }
    payload.update(overrides)
    return provenance.check_provenance_event(**payload)


def _refuses(code: str, **overrides: object) -> None:
    try:
        _event(**overrides)
    except provenance.ProvenanceEventError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_refuses_bad_asset() -> None:
    _refuses("bad_asset", asset_class="room")
    _refuses("bad_asset", asset_class="")
    _refuses("bad_asset", asset_class=None)


def test_refuses_missing_ids() -> None:
    for field in (
        "provenance_event_id",
        "asset_id",
        "actor_subject_id",
        "occurred_at",
        "related_record_ref",
    ):
        _refuses("id_missing", **{field: ""})
        _refuses("id_missing", **{field: None})


def test_refuses_bad_event() -> None:
    _refuses("bad_event", event_type="item_crafted")
    _refuses("bad_event", event_type="provenance.unknown")
    _refuses("bad_event", event_type="")


def test_refuses_sol_split() -> None:
    _refuses("sol_split", computes_split=True)


def test_refuses_history_rewrite() -> None:
    _refuses("history_rewrite", rewrites_history=True)


def test_refuses_history_erased() -> None:
    _refuses("history_erased", destroyed=True, history_kept=False)


def test_composition_event() -> None:
    crafted = _event()
    assert crafted == {
        "provenance_event_id": "prov-1",
        "asset_class": "item_instance",
        "asset_id": "item-1",
        "event_type": "provenance.item_crafted",
        "actor_subject_id": ACTOR,
        "occurred_at": "2026-10-05T00:00:00Z",
        "related_record_ref": "craft-1",
        "lineage_kind": "composition",
        "computes_split": False,
        "rewrites_history": False,
        "destroyed": False,
        "history_kept": True,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    destroyed = _event(
        provenance_event_id="prov-destroyed",
        event_type="provenance.item_destroyed",
        related_record_ref="destroy-1",
        destroyed=True,
        history_kept=True,
    )
    assert destroyed["lineage_kind"] == "composition"
    assert destroyed["destroyed"] is True
    assert destroyed["history_kept"] is True
    assert destroyed["stored"] is False
    for event_type in (
        "provenance.item_minted",
        "provenance.item_crafted",
        "provenance.item_destroyed",
        "provenance.attached_good_created",
        "provenance.attachment_created",
        "provenance.attachment_removed",
    ):
        assert _event(event_type=event_type)["lineage_kind"] == "composition"


def test_commerce_event() -> None:
    sold = _event(
        provenance_event_id="prov-sale",
        asset_class="attached_good",
        asset_id="good-1",
        event_type="provenance.ownership_changed",
        related_record_ref="sale-1",
    )
    assert sold["lineage_kind"] == "commerce"
    assert sold["asset_class"] == "attached_good"
    assert sold["stored"] is False
    assert sold["holds_sol"] is False
    assert sold["writes_balance"] is False
    assert sold["routes_sol"] is False
    assert sold["computes_split"] is False
    for event_type in (
        "provenance.ownership_changed",
        "provenance.possession_changed",
        "provenance.control_changed",
        "provenance.custody_changed",
        "provenance.license_granted",
        "provenance.license_revoked",
        "provenance.license_expired",
        "provenance.market_sale_state_changed",
        "provenance.bridge_state_changed",
    ):
        assert _event(event_type=event_type)["lineage_kind"] == "commerce"


def test_root_event() -> None:
    root = _event(
        provenance_event_id="prov-root",
        asset_class="attached_good",
        asset_id="good-root",
        event_type="provenance.root_created",
        related_record_ref="root-1",
    )
    assert root["lineage_kind"] == "root"
    assert root["event_type"] == "provenance.root_created"
    assert root["stored"] is False
    assert root["holds_sol"] is False
    assert root["writes_balance"] is False
    assert root["routes_sol"] is False
