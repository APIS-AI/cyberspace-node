from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest

NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_attachment as attachment
import sprawl_live_attachments as live


def _conn() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _fields(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "attachment_id": "att-1",
        "parent_asset_ref": "item-1",
        "parent_class": "item_instance",
        "attached_good_id": "good-1",
        "attach_point": "left_hand",
        "attached_at": "2026-10-06T00:00:00Z",
        "local_position": "0,1,0",
        "local_rotation": "0,0,0,1",
        "local_scale": "1,1,1",
        "attachment_state": "active",
    }
    payload.update(overrides)
    return payload


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[0])
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
    ]


def _columns(conn: sqlite3.Connection) -> list[str]:
    return [str(row[1]) for row in conn.execute("PRAGMA table_info(live_attachment)")]


def _rows(conn: sqlite3.Connection) -> list[dict[str, object]]:
    if "live_attachment" not in _tables(conn):
        return []
    columns = _columns(conn)
    found: list[dict[str, object]] = []
    for row in conn.execute(
        "SELECT * FROM live_attachment ORDER BY attachment_id"
    ):
        found.append(dict(zip(columns, row)))
    return found


def test_attach_stores_one_row() -> None:
    conn = _conn()
    live.ensure_schema(conn)
    assert _tables(conn) == ["live_attachment"]
    columns = _columns(conn)
    for banned in ("lamport", "balance", "fee", "owner", "control"):
        assert all(banned not in name for name in columns)
    seen = live.attach(conn, **_fields())
    assert seen["attachment_id"] == "att-1"
    assert seen["stored"] is True
    assert seen["depth"] == 1
    assert seen["owner_changed"] is False
    assert seen["holds_sol"] is False
    assert seen["writes_balance"] is False
    assert _rows(conn) == [
        {
            "attachment_id": "att-1",
            "parent_asset_ref": "item-1",
            "parent_class": "item_instance",
            "attached_good_id": "good-1",
            "attach_point": "left_hand",
            "attached_at": "2026-10-06T00:00:00Z",
            "local_position": "0,1,0",
            "local_rotation": "0,0,0,1",
            "local_scale": "1,1,1",
            "attachment_state": "active",
            "depth": 1,
        }
    ]


def test_nested_attach_is_refused_and_writes_nothing() -> None:
    conn = _conn()
    live.attach(conn, **_fields())
    before = (_tables(conn), _columns(conn), _rows(conn))
    with pytest.raises(attachment.AttachmentError) as caught:
        live.attach(
            conn,
            **_fields(
                attachment_id="att-2",
                parent_asset_ref="good-1",
                attached_good_id="good-2",
                attach_point="clip",
            ),
        )
    assert caught.value.code == "depth_cap"
    assert (_tables(conn), _columns(conn), _rows(conn)) == before


def test_detach_removes_the_row() -> None:
    conn = _conn()
    live.attach(conn, **_fields())
    seen = live.detach(
        conn,
        attachment_id="att-1",
        binding_class="owner_detachable",
    )
    assert seen["attachment_state"] == "detached"
    assert seen["stored"] is False
    assert seen["owner_changed"] is False
    assert seen["holds_sol"] is False
    assert seen["writes_balance"] is False
    assert _rows(conn) == []


def test_consumed_detach_keeps_the_row() -> None:
    conn = _conn()
    live.attach(conn, **_fields())
    seen = live.detach(
        conn,
        attachment_id="att-1",
        binding_class="consumed_on_detach",
    )
    assert seen["attachment_state"] == "consumed"
    assert seen["stored"] is True
    assert seen["event"] == "attachment.consumed"
    assert seen["readable"] is True
    assert seen["holds_sol"] is False
    assert seen["writes_balance"] is False
    rows = _rows(conn)
    assert len(rows) == 1
    assert rows[0]["attachment_id"] == "att-1"
    assert rows[0]["attachment_state"] == "consumed"


def test_a_missing_consumed_detach_is_not_stored() -> None:
    conn = _conn()
    live.ensure_schema(conn)
    seen = live.detach(
        conn,
        attachment_id="att-missing",
        binding_class="consumed_on_detach",
    )
    assert seen["attachment_state"] == "consumed"
    assert seen["stored"] is False
    assert _rows(conn) == []
