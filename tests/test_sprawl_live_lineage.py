from __future__ import annotations

import sqlite3
import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_lineage_edge as lineage
import sprawl_live_lineage as live
import sprawl_provenance_event as provenance


def _open() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    live.ensure_schema(conn)
    return conn


def _event(**overrides: object) -> dict[str, object]:
    payload = {
        "provenance_event_id": "prov-child",
        "asset_class": "item_instance",
        "asset_id": "asset-child",
        "event_type": "provenance.item_crafted",
        "actor_subject_id": "actor-1",
        "occurred_at": "2026-10-05T00:00:00Z",
        "related_record_ref": "craft-1",
        "computes_split": False,
        "rewrites_history": False,
        "destroyed": False,
        "history_kept": True,
    }
    payload.update(overrides)
    return payload


def _edge(**overrides: object) -> dict[str, object]:
    payload = {
        "lineage_edge_id": "edge-1",
        "child_asset_id": "asset-child",
        "parent_asset_id": "asset-parent",
        "edge_type": "crafted_from",
        "created_by_event_id": "prov-child",
        "edge_state": "active",
        "computes_split": False,
        "rewrites_history": False,
    }
    payload.update(overrides)
    return payload


def _rows(conn: sqlite3.Connection) -> tuple[list[tuple[object, ...]], list[tuple[object, ...]]]:
    events = list(
        conn.execute(
            "SELECT * FROM live_provenance_event ORDER BY rowid"
        )
    )
    edges = list(conn.execute("SELECT * FROM live_lineage_edge ORDER BY rowid"))
    return events, edges


def _state(conn: sqlite3.Connection) -> tuple[object, ...]:
    return (conn.total_changes, conn.in_transaction, _rows(conn))


def test_append_and_query() -> None:
    conn = _open()
    child = live.append_provenance_event(conn, **_event())
    parent = live.append_provenance_event(
        conn,
        **_event(
            provenance_event_id="prov-parent",
            asset_id="asset-parent",
            event_type="provenance.root_created",
            related_record_ref="root-1",
        ),
    )
    edge = live.append_lineage_edge(conn, **_edge())
    other = live.append_provenance_event(
        conn,
        **_event(
            provenance_event_id="prov-other",
            asset_id="asset-other",
            event_type="provenance.item_minted",
            related_record_ref="mint-1",
        ),
    )

    seen = live.query_asset(conn, "asset-child")
    assert seen["asset_id"] == "asset-child"
    assert seen["events"] == [child]
    assert seen["edges"] == [edge]
    assert seen["routes_sol"] is False
    assert child["lineage_kind"] == "composition"
    assert edge["edge_kind"] == "composition"
    assert edge["visible"] is True

    parent_seen = live.query_asset(conn, "asset-parent")
    assert parent_seen["events"] == [parent]
    assert parent_seen["edges"] == [edge]
    assert parent_seen["routes_sol"] is False

    other_seen = live.query_asset(conn, "asset-other")
    assert other_seen["events"] == [other]
    assert other_seen["edges"] == []

    missing = live.query_asset(conn, "asset-missing")
    assert missing["events"] == []
    assert missing["edges"] == []
    assert missing["routes_sol"] is False


def test_refused_append_writes_nothing() -> None:
    conn = _open()
    kept = live.append_provenance_event(conn, **_event())
    live.append_provenance_event(
        conn,
        **_event(
            provenance_event_id="prov-parent",
            asset_id="asset-parent",
            event_type="provenance.root_created",
            related_record_ref="root-1",
        ),
    )
    before = _state(conn)

    try:
        live.append_provenance_event(
            conn,
            **_event(
                provenance_event_id="prov-bad",
                event_type="provenance.unknown",
            ),
        )
    except provenance.ProvenanceEventError as exc:
        assert exc.code == "bad_event"
    else:
        raise AssertionError("bad_event")
    assert _state(conn) == before

    try:
        live.append_lineage_edge(conn, **_edge(computes_split=True))
    except lineage.LineageEdgeError as exc:
        assert exc.code == "sol_split"
    else:
        raise AssertionError("sol_split")
    assert _state(conn) == before

    try:
        live.append_lineage_edge(
            conn,
            **_edge(lineage_edge_id="edge-self", child_asset_id="asset-child", parent_asset_id="asset-child"),
        )
    except lineage.LineageEdgeError as exc:
        assert exc.code == "self_edge"
    else:
        raise AssertionError("self_edge")
    assert _state(conn) == before
    assert live.query_asset(conn, "asset-child")["events"] == [kept]
    assert live.query_asset(conn, "asset-child")["edges"] == []


def test_tables_are_append_only_and_hold_no_sol_columns() -> None:
    conn = _open()
    live.ensure_schema(conn)
    tables = [
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
    ]
    assert tables == ["live_lineage_edge", "live_provenance_event"]

    columns: set[str] = set()
    for table in tables:
        for info in conn.execute(f"PRAGMA table_info({table})"):
            columns.add(str(info[1]))
    assert "lamport" not in columns
    assert "balance" not in columns
    assert "fee" not in columns

    live.append_provenance_event(conn, **_event())
    live.append_provenance_event(
        conn,
        **_event(
            provenance_event_id="prov-parent",
            asset_id="asset-parent",
            event_type="provenance.root_created",
            related_record_ref="root-1",
        ),
    )
    live.append_lineage_edge(conn, **_edge())
    before = _rows(conn)

    for sql in (
        "UPDATE live_provenance_event SET asset_id = 'rewritten'",
        "DELETE FROM live_provenance_event",
        "UPDATE live_lineage_edge SET edge_state = 'closed'",
        "DELETE FROM live_lineage_edge",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    if conn.in_transaction:
        conn.rollback()
    assert _rows(conn) == before


def test_store_is_not_wired_into_runtime() -> None:
    runtime = (NODE / "src" / "sprawl_node_runtime.py").read_text(encoding="utf-8")
    api = (NODE / "src" / "sprawl_node_api.py").read_text(encoding="utf-8")
    source = (NODE / "src" / "sprawl_live_lineage.py").read_text(encoding="utf-8")
    assert "sprawl_live_lineage" not in runtime
    assert "sprawl_live_lineage" not in api
    assert "live_provenance_event" not in runtime
    assert "live_lineage_edge" not in runtime
    assert "check_provenance_event" in source
    assert "check_lineage_edge" in source
    assert "provenance.item_minted" not in source
    assert "minted_from_definition" not in source
    assert "_parent_recorded" in source


def test_a_missing_parent_writes_nothing() -> None:
    conn = _open()
    live.append_provenance_event(conn, **_event())
    before = _state(conn)
    try:
        live.append_lineage_edge(conn, **_edge())
    except lineage.LineageEdgeError as exc:
        assert exc.code == "parent_missing"
    else:
        raise AssertionError("parent_missing")
    assert _state(conn) == before
