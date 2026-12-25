from __future__ import annotations

import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_lineage_edge as lineage


def _edge(**overrides: object) -> dict[str, object]:
    payload = {
        "lineage_edge_id": "edge-1",
        "child_asset_id": "asset-child",
        "parent_asset_id": "asset-parent",
        "edge_type": "crafted_from",
        "created_by_event_id": "event-1",
        "edge_state": "active",
        "parent_exists": True,
        "computes_split": False,
        "rewrites_history": False,
    }
    payload.update(overrides)
    return lineage.check_lineage_edge(**payload)


def _refuses(code: str, **overrides: object) -> None:
    try:
        _edge(**overrides)
    except lineage.LineageEdgeError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_composition_edge() -> None:
    seen = _edge()
    assert seen == {
        "kind": "lineage_edge",
        "lineage_edge_id": "edge-1",
        "child_asset_id": "asset-child",
        "parent_asset_id": "asset-parent",
        "edge_type": "crafted_from",
        "created_by_event_id": "event-1",
        "edge_state": "active",
        "edge_kind": "composition",
        "visible": True,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "computes_split": False,
        "rewrites_history": False,
    }


def test_commerce_edge_stays_visible_when_closed() -> None:
    seen = _edge(
        lineage_edge_id="edge-2",
        child_asset_id="asset-license",
        parent_asset_id="asset-work",
        edge_type="licensed_to",
        created_by_event_id="event-2",
        edge_state="closed",
    )
    assert seen["edge_kind"] == "commerce"
    assert seen["edge_type"] == "licensed_to"
    assert seen["edge_state"] == "closed"
    assert seen["visible"] is True
    assert seen["stored"] is False
    assert seen["holds_sol"] is False
    assert seen["writes_balance"] is False
    assert seen["routes_sol"] is False
    assert seen["computes_split"] is False
    assert seen["rewrites_history"] is False


def test_each_refusal() -> None:
    _refuses("id_missing", lineage_edge_id="")
    _refuses("id_missing", child_asset_id="")
    _refuses("id_missing", parent_asset_id="")
    _refuses("id_missing", created_by_event_id="")
    _refuses("id_missing", lineage_edge_id=None)
    _refuses("id_missing", child_asset_id=1)
    _refuses("self_edge", child_asset_id="asset-same", parent_asset_id="asset-same")
    _refuses("parent_missing", parent_exists=False)
    _refuses("bad_edge", edge_type="copied_from")
    _refuses("bad_edge", edge_type="")
    _refuses("bad_edge", edge_type=None)
    _refuses("bad_state", edge_state="gone")
    _refuses("bad_state", edge_state="")
    _refuses("bad_state", edge_state=None)
    _refuses("sol_split", computes_split=True)
    _refuses("sol_split", computes_split=1)
    _refuses("history_rewrite", rewrites_history=True)
    _refuses("history_rewrite", rewrites_history=1)


def test_module_writes_nothing() -> None:
    source = (NODE / "src" / "sprawl_lineage_edge.py").read_text(encoding="utf-8")
    assert "open(" not in source
    assert "sqlite" not in source
    assert "INSERT" not in source
    assert "import sprawl_" not in source
