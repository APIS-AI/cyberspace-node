"""A new item is an entry pointing at the type template's hash."""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import sprawl_inventory_folders as folders


def _db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE objects (
            object_id TEXT PRIMARY KEY,
            room_id TEXT,
            owner_identity_id TEXT,
            object_kind TEXT,
            display_name TEXT,
            state_json TEXT,
            metadata_json TEXT,
            created_at TEXT,
            updated_at TEXT
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE asset_possession_records (
            possession_id TEXT PRIMARY KEY,
            asset_class TEXT,
            asset_id TEXT,
            possessor_subject_id TEXT,
            possessor_subject_type TEXT,
            location_type TEXT,
            location_ref TEXT,
            status TEXT,
            effective_from TEXT,
            effective_until TEXT,
            metadata_json TEXT
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE inventory_item_folders (
            object_id TEXT PRIMARY KEY,
            owner_identity_id TEXT,
            folder_path TEXT
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE inventory_folders (
            folder_id TEXT PRIMARY KEY,
            owner_identity_id TEXT,
            name TEXT,
            path TEXT,
            parent_path TEXT,
            created_at TEXT
        )
        """
    )
    return conn


def _hold(conn: sqlite3.Connection):
    def ensure(row: sqlite3.Row) -> None:
        conn.execute(
            """
            INSERT INTO asset_possession_records (
                possession_id, asset_class, asset_id, possessor_subject_id, possessor_subject_type,
                location_type, location_ref, status, effective_from, effective_until, metadata_json
            ) VALUES (?, 'object', ?, ?, 'canonical_identity', 'owner_inventory', ?, 'present', ?, NULL, '{}')
            """,
            (
                f"poss-{row['object_id']}",
                row["object_id"],
                row["owner_identity_id"],
                row["owner_identity_id"],
                row["created_at"],
            ),
        )

    return ensure


def _create(conn: sqlite3.Connection, object_id: str, template: dict) -> dict:
    return folders.create_typed_item(
        conn,
        "ada",
        folder_path="object",
        plugin_id="plugin.document",
        definition_id="document.blank",
        definition_type="document",
        name="Document",
        template=template,
        new_object_id=object_id,
        ensure_assets=_hold(conn),
    )


def test_two_new_items_share_the_template_hash() -> None:
    conn = _db()
    template = {"text": ""}
    first = _create(conn, "item-a", template)
    second = _create(conn, "item-b", template)
    assert first["content_hash"] == second["content_hash"]
    assert first["plugin_id"] == "plugin.document"
    assert first["definition_id"] == "document.blank"
    assert "body" not in first
    assert "template" not in first
    assert conn.execute("SELECT COUNT(*) AS n FROM inventory_content").fetchone()["n"] == 1
    stored = json.loads(
        conn.execute("SELECT state_json, metadata_json FROM objects WHERE object_id = 'item-a'").fetchone()["metadata_json"]
    )
    assert set(stored) == {
        "artifact_kind",
        "content_hash",
        "copyable",
        "definition_id",
        "definition_type",
        "plugin_id",
    }
    assert stored["artifact_kind"] == "document"
    assert json.loads(
        conn.execute("SELECT state_json FROM objects WHERE object_id = 'item-a'").fetchone()["state_json"]
    ) == {}
    listed = folders.list_folder(conn, "ada", "object")
    assert len(listed["items"]) == 2
    assert all("body" not in item and "template" not in item for item in listed["items"])
    skeleton = folders.list_skeleton(conn, "ada")
    assert all("items" not in folder for folder in skeleton["folders"])


def test_an_edit_forks_only_that_entry() -> None:
    conn = _db()
    template = {"text": ""}
    first = _create(conn, "item-a", template)
    second = _create(conn, "item-b", template)
    copied = folders.copy_item(
        conn,
        "ada",
        object_id="item-a",
        folder_path="object",
        new_object_id="item-c",
        ensure_assets=_hold(conn),
    )
    assert copied["content_hash"] == first["content_hash"]
    assert conn.execute("SELECT COUNT(*) AS n FROM inventory_content").fetchone()["n"] == 1
    edited = folders.edit_typed_item(conn, "ada", object_id="item-a", body={"text": "hi"})
    assert edited["content_hash"] != first["content_hash"]
    assert "body" not in edited
    again = folders.list_folder(conn, "ada", "object")
    by_id = {item["object_id"]: item for item in again["items"]}
    assert by_id["item-a"]["content_hash"] == edited["content_hash"]
    assert by_id["item-b"]["content_hash"] == second["content_hash"]
    assert by_id["item-c"]["content_hash"] == second["content_hash"]
    assert conn.execute("SELECT COUNT(*) AS n FROM inventory_content").fetchone()["n"] == 2
    restored = folders.edit_typed_item(conn, "ada", object_id="item-a", body=template)
    assert restored["content_hash"] == second["content_hash"]
    assert conn.execute("SELECT COUNT(*) AS n FROM inventory_content").fetchone()["n"] == 2
    assert folders.read_content(conn, "ada", second["content_hash"])["body"] == template
    with pytest.raises(folders.InventoryFolderError) as raised:
        folders.read_content(conn, "mina", second["content_hash"])
    assert str(raised.value) == "content_missing"


def test_a_missing_template_is_refused() -> None:
    conn = _db()
    with pytest.raises(folders.InventoryFolderError) as raised:
        _create(conn, "item-a", None)  # type: ignore[arg-type]
    assert str(raised.value) == "template_missing"
    assert conn.execute("SELECT COUNT(*) AS n FROM objects").fetchone()["n"] == 0
