"""Folder skeleton for an identity's inventory.

The skeleton is the same folders for everyone and never contains items.
Items stay out of that directory and are read one folder at a time.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import UTC, datetime
from typing import Any, Callable

import sqlite3

ASSET_CLASS_OBJECT = "object"
SKELETON_PATH = "object"

SKELETON_FOLDERS: tuple[dict[str, Any], ...] = (
    {
        "folder_id": SKELETON_PATH,
        "name": SKELETON_PATH,
        "path": SKELETON_PATH,
        "parent_path": "",
        "system": True,
    },
)


class InventoryFolderError(RuntimeError):
    """A folder or item request that the caller can correct."""


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _segment(name: str) -> str:
    text = str(name or "").strip()
    if (
        not text
        or text in {".", ".."}
        or "/" in text
        or "\\" in text
        or len(text) > 64
        or any(ord(ch) < 32 for ch in text)
    ):
        raise InventoryFolderError("invalid_folder_name")
    return text


def normalize_path(path: str) -> str:
    text = str(path or "").strip().strip("/")
    if not text or "\\" in text or "//" in text:
        raise InventoryFolderError("invalid_folder_path")
    parts = text.split("/")
    cleaned = [_segment(part) for part in parts]
    return "/".join(cleaned)


def skeleton_record(*, item_count: int = 0) -> dict[str, Any]:
    folder = dict(SKELETON_FOLDERS[0])
    folder["item_count"] = int(item_count)
    return folder


def tree_from(folders: list[dict[str, Any]]) -> list[dict[str, Any]]:
    nodes: dict[str, dict[str, Any]] = {}
    for folder in folders:
        nodes[str(folder["path"])] = {
            "name": folder["name"],
            "path": folder["path"],
            "parent_path": folder["parent_path"],
            "system": bool(folder["system"]),
            "item_count": int(folder.get("item_count") or 0),
            "children": [],
        }
    roots: list[dict[str, Any]] = []
    for folder in folders:
        node = nodes[str(folder["path"])]
        parent = str(folder.get("parent_path") or "")
        if parent and parent in nodes:
            nodes[parent]["children"].append(node)
        else:
            roots.append(node)
    for node in nodes.values():
        node["children"].sort(key=lambda item: (str(item["name"]).lower(), str(item["path"])))
    roots.sort(key=lambda item: (str(item["name"]).lower(), str(item["path"])))
    return roots


def _copyable(metadata: dict[str, Any], state: dict[str, Any]) -> bool:
    if "copyable" in metadata:
        return bool(metadata["copyable"])
    if "copyable" in state:
        return bool(state["copyable"])
    return False


def _loads(raw: str | None) -> dict[str, Any]:
    try:
        value = json.loads(raw or "{}")
    except json.JSONDecodeError:
        return {}
    return value if isinstance(value, dict) else {}


def _known_paths(conn: sqlite3.Connection, identity_id: str) -> set[str]:
    rows = conn.execute(
        "SELECT path FROM inventory_folders WHERE owner_identity_id = ?",
        (identity_id,),
    ).fetchall()
    return {SKELETON_PATH, *(str(row["path"]) for row in rows)}


def _require_known_folder(conn: sqlite3.Connection, identity_id: str, path: str) -> str:
    folder_path = normalize_path(path)
    if folder_path not in _known_paths(conn, identity_id):
        raise InventoryFolderError("folder_not_found")
    return folder_path


def _counts(conn: sqlite3.Connection, identity_id: str) -> dict[str, int]:
    rows = conn.execute(
        """
        SELECT COALESCE(inventory_item_folders.folder_path, ?) AS folder_path, COUNT(*) AS n
        FROM objects
        JOIN asset_possession_records
          ON asset_possession_records.asset_class = ?
         AND asset_possession_records.asset_id = objects.object_id
         AND asset_possession_records.effective_until IS NULL
        LEFT JOIN inventory_item_folders
          ON inventory_item_folders.object_id = objects.object_id
        WHERE objects.owner_identity_id = ?
          AND asset_possession_records.location_type = 'owner_inventory'
          AND asset_possession_records.location_ref = ?
        GROUP BY 1
        """,
        (SKELETON_PATH, ASSET_CLASS_OBJECT, identity_id, identity_id),
    ).fetchall()
    return {str(row["folder_path"]): int(row["n"]) for row in rows}


def list_skeleton(conn: sqlite3.Connection, identity_id: str) -> dict[str, Any]:
    """Folders only. The system folder is object, and it has no items in this payload."""
    counts = _counts(conn, identity_id)
    folders = [skeleton_record(item_count=counts.get(SKELETON_PATH, 0))]
    rows = conn.execute(
        """
        SELECT folder_id, name, path, parent_path, created_at
        FROM inventory_folders
        WHERE owner_identity_id = ?
        ORDER BY path ASC
        """,
        (identity_id,),
    ).fetchall()
    for row in rows:
        path = str(row["path"])
        if path == SKELETON_PATH:
            continue
        folders.append(
            {
                "folder_id": str(row["folder_id"]),
                "name": str(row["name"]),
                "path": path,
                "parent_path": str(row["parent_path"] or ""),
                "system": False,
                "item_count": counts.get(path, 0),
            }
        )
    return {"folders": folders, "tree": tree_from(folders)}


def _held_rows(conn: sqlite3.Connection, identity_id: str, folder_path: str) -> list[sqlite3.Row]:
    if folder_path == SKELETON_PATH:
        clause = """
          AND (
            inventory_item_folders.object_id IS NULL
            OR inventory_item_folders.folder_path = ?
          )
        """
        params: tuple[Any, ...] = (
            ASSET_CLASS_OBJECT,
            identity_id,
            identity_id,
            folder_path,
        )
    else:
        clause = "AND inventory_item_folders.folder_path = ?"
        params = (ASSET_CLASS_OBJECT, identity_id, identity_id, folder_path)
    return list(
        conn.execute(
            f"""
            SELECT objects.object_id, objects.object_kind, objects.display_name,
                   objects.metadata_json, objects.state_json, objects.created_at,
                   inventory_item_folders.folder_path
            FROM objects
            JOIN asset_possession_records
              ON asset_possession_records.asset_class = ?
             AND asset_possession_records.asset_id = objects.object_id
             AND asset_possession_records.effective_until IS NULL
            LEFT JOIN inventory_item_folders
              ON inventory_item_folders.object_id = objects.object_id
            WHERE objects.owner_identity_id = ?
              AND asset_possession_records.location_type = 'owner_inventory'
              AND asset_possession_records.location_ref = ?
              {clause}
            ORDER BY objects.created_at ASC, objects.object_id ASC
            """,
            params,
        ).fetchall()
    )


def _item_from_row(row: sqlite3.Row, folder_path: str) -> dict[str, Any]:
    metadata = _loads(row["metadata_json"])
    state = _loads(row["state_json"])
    item = {
        "object_id": str(row["object_id"]),
        "object_kind": str(row["object_kind"] or ""),
        "display_name": str(row["display_name"] or ""),
        "copyable": _copyable(metadata, state),
        "folder_path": folder_path,
        "created_at": str(row["created_at"] or ""),
    }
    item.update(_type_fields(metadata))
    return item


def _type_fields(metadata: dict[str, Any]) -> dict[str, str]:
    fields: dict[str, str] = {}
    for key in ("plugin_id", "definition_id", "definition_type", "content_hash"):
        value = metadata.get(key)
        if isinstance(value, str) and value.strip():
            fields[key] = value.strip()
    return fields


def list_folder(conn: sqlite3.Connection, identity_id: str, path: str) -> dict[str, Any]:
    """Items directly in one folder. Child folders are not included."""
    folder_path = _require_known_folder(conn, identity_id, path)
    items = [_item_from_row(row, folder_path) for row in _held_rows(conn, identity_id, folder_path)]
    return {"path": folder_path, "items": items}


def create_folder(
    conn: sqlite3.Connection,
    identity_id: str,
    *,
    parent_path: str,
    name: str,
) -> dict[str, Any]:
    parent = str(parent_path or "").strip()
    if not parent:
        raise InventoryFolderError("folder_parent_missing")
    parent = _require_known_folder(conn, identity_id, parent)
    segment = _segment(name)
    path = f"{parent}/{segment}"
    if path in _known_paths(conn, identity_id):
        raise InventoryFolderError("folder_exists")
    folder_id = str(uuid.uuid4())
    created_at = _now()
    conn.execute(
        """
        INSERT INTO inventory_folders (
            folder_id, owner_identity_id, name, path, parent_path, created_at
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        (folder_id, identity_id, segment, path, parent, created_at),
    )
    return {
        "folder_id": folder_id,
        "name": segment,
        "path": path,
        "parent_path": parent,
        "system": False,
        "item_count": 0,
    }


def _require_held(
    conn: sqlite3.Connection,
    identity_id: str,
    object_id: str,
) -> sqlite3.Row:
    key = str(object_id or "").strip()
    if not key or "/" in key:
        raise InventoryFolderError("object_id_missing")
    row = conn.execute(
        """
        SELECT objects.object_id, objects.owner_identity_id, objects.object_kind,
               objects.display_name, objects.room_id, objects.state_json, objects.metadata_json,
               objects.created_at, objects.updated_at,
               asset_possession_records.location_type, asset_possession_records.location_ref
        FROM objects
        LEFT JOIN asset_possession_records
          ON asset_possession_records.asset_class = ?
         AND asset_possession_records.asset_id = objects.object_id
         AND asset_possession_records.effective_until IS NULL
        WHERE objects.object_id = ?
        """,
        (ASSET_CLASS_OBJECT, key),
    ).fetchone()
    if row is None:
        raise InventoryFolderError("artifact_not_inventory")
    if (
        str(row["object_kind"] or "") != "artifact"
        or row["room_id"]
        or str(row["owner_identity_id"] or "") != identity_id
        or str(row["location_type"] or "") != "owner_inventory"
        or str(row["location_ref"] or "") != identity_id
    ):
        raise InventoryFolderError("artifact_not_inventory")
    return row


def _set_folder(conn: sqlite3.Connection, identity_id: str, object_id: str, folder_path: str) -> None:
    if folder_path == SKELETON_PATH:
        conn.execute("DELETE FROM inventory_item_folders WHERE object_id = ?", (object_id,))
        return
    conn.execute(
        """
        INSERT INTO inventory_item_folders (object_id, owner_identity_id, folder_path)
        VALUES (?, ?, ?)
        ON CONFLICT(object_id) DO UPDATE SET
            owner_identity_id = excluded.owner_identity_id,
            folder_path = excluded.folder_path
        """,
        (object_id, identity_id, folder_path),
    )


def clear_item_folder(conn: sqlite3.Connection, object_id: str) -> None:
    conn.execute("DELETE FROM inventory_item_folders WHERE object_id = ?", (object_id,))


def move_item(
    conn: sqlite3.Connection,
    identity_id: str,
    *,
    object_id: str,
    folder_path: str,
) -> dict[str, Any]:
    """Drag. Moving does not need the copy permission."""
    row = _require_held(conn, identity_id, object_id)
    target = _require_known_folder(conn, identity_id, folder_path)
    _set_folder(conn, identity_id, str(row["object_id"]), target)
    return _item_from_row(row, target)


def copy_item(
    conn: sqlite3.Connection,
    identity_id: str,
    *,
    object_id: str,
    folder_path: str,
    new_object_id: str,
    ensure_assets: Callable[[sqlite3.Row], None],
) -> dict[str, Any]:
    """A second item in the folder. Refused when the item cannot be copied."""
    row = _require_held(conn, identity_id, object_id)
    metadata = _loads(row["metadata_json"])
    state = _loads(row["state_json"])
    if not _copyable(metadata, state):
        raise InventoryFolderError("artifact_not_copyable")
    target = _require_known_folder(conn, identity_id, folder_path)
    created_at = _now()
    conn.execute(
        """
        INSERT INTO objects (
            object_id, room_id, owner_identity_id, object_kind, display_name,
            state_json, metadata_json, created_at, updated_at
        ) VALUES (?, NULL, ?, 'artifact', ?, ?, ?, ?, ?)
        """,
        (
            new_object_id,
            identity_id,
            str(row["display_name"] or ""),
            row["state_json"] or "{}",
            row["metadata_json"] or "{}",
            created_at,
            created_at,
        ),
    )
    created = conn.execute(
        """
        SELECT object_id, room_id, owner_identity_id, object_kind, display_name,
               state_json, metadata_json, created_at, updated_at
        FROM objects
        WHERE object_id = ?
        """,
        (new_object_id,),
    ).fetchone()
    if created is None:
        raise InventoryFolderError("artifact_not_inventory")
    ensure_assets(created)
    _set_folder(conn, identity_id, new_object_id, target)
    copied = {
        "object_id": new_object_id,
        "object_kind": "artifact",
        "display_name": str(row["display_name"] or ""),
        "copyable": True,
        "folder_path": target,
        "created_at": created_at,
    }
    copied.update(_type_fields(metadata))
    return copied


_TEMPLATE_LIMIT = 65536


def ensure_content_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS inventory_content (
            content_hash TEXT PRIMARY KEY,
            body_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )


def canonical_body(body: Any) -> str:
    """One encoding for a template. The same bytes share one hash."""
    if type(body) is not dict:
        raise InventoryFolderError("template_missing")
    try:
        encoded = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise InventoryFolderError("template_missing") from exc
    if len(encoded) > _TEMPLATE_LIMIT:
        raise InventoryFolderError("template_too_large")
    return encoded.decode("utf-8")


def store_content(conn: sqlite3.Connection, body: Any) -> str:
    """Store the body once. A second item with the same bytes does not write it again."""
    ensure_content_table(conn)
    text = canonical_body(body)
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    conn.execute(
        """
        INSERT INTO inventory_content (content_hash, body_json, created_at)
        VALUES (?, ?, ?)
        ON CONFLICT(content_hash) DO NOTHING
        """,
        (digest, text, _now()),
    )
    return digest


def _folder_of(conn: sqlite3.Connection, object_id: str) -> str:
    row = conn.execute(
        "SELECT folder_path FROM inventory_item_folders WHERE object_id = ?",
        (object_id,),
    ).fetchone()
    if row is None:
        return SKELETON_PATH
    return str(row["folder_path"] or SKELETON_PATH)


def create_typed_item(
    conn: sqlite3.Connection,
    identity_id: str,
    *,
    folder_path: str,
    plugin_id: str,
    definition_id: str,
    definition_type: str,
    name: str,
    template: Any = None,
    content_hash: str | None = None,
    new_object_id: str,
    ensure_assets: Callable[[sqlite3.Row], None],
) -> dict[str, Any]:
    """Stamp one entry from a type template. The body is stored by hash, not on the entry."""
    plugin = str(plugin_id or "").strip()
    definition = str(definition_id or "").strip()
    kind = str(definition_type or "").strip()
    label = str(name or "").strip()
    if not plugin or not definition or not kind or not label:
        raise InventoryFolderError("type_missing")
    if "/" in plugin or "/" in definition or "/" in kind:
        raise InventoryFolderError("type_missing")
    target = _require_known_folder(conn, identity_id, folder_path)
    if type(template) is dict:
        digest = store_content(conn, template)
        supplied = str(content_hash or "").strip()
        if supplied and supplied != digest:
            raise InventoryFolderError("content_mismatch")
    else:
        ensure_content_table(conn)
        digest = str(content_hash or "").strip()
        if not digest:
            raise InventoryFolderError("template_missing")
        stored = conn.execute(
            "SELECT 1 FROM inventory_content WHERE content_hash = ?",
            (digest,),
        ).fetchone()
        if stored is None:
            raise InventoryFolderError("template_missing")
    metadata = {
        "artifact_kind": kind,
        "content_hash": digest,
        "copyable": True,
        "definition_id": definition,
        "definition_type": kind,
        "plugin_id": plugin,
    }
    created_at = _now()
    conn.execute(
        """
        INSERT INTO objects (
            object_id, room_id, owner_identity_id, object_kind, display_name,
            state_json, metadata_json, created_at, updated_at
        ) VALUES (?, NULL, ?, 'artifact', ?, '{}', ?, ?, ?)
        """,
        (
            new_object_id,
            identity_id,
            label,
            json.dumps(metadata, sort_keys=True),
            created_at,
            created_at,
        ),
    )
    created = conn.execute(
        """
        SELECT object_id, room_id, owner_identity_id, object_kind, display_name,
               state_json, metadata_json, created_at, updated_at
        FROM objects
        WHERE object_id = ?
        """,
        (new_object_id,),
    ).fetchone()
    if created is None:
        raise InventoryFolderError("artifact_not_inventory")
    ensure_assets(created)
    _set_folder(conn, identity_id, new_object_id, target)
    return _item_from_row(created, target)


def edit_typed_item(
    conn: sqlite3.Connection,
    identity_id: str,
    *,
    object_id: str,
    body: Any,
) -> dict[str, Any]:
    """A different body forks this entry onto a new hash. The same body leaves the pointer."""
    row = _require_held(conn, identity_id, object_id)
    metadata = _loads(row["metadata_json"])
    if not _type_fields(metadata).get("plugin_id") or not _type_fields(metadata).get("content_hash"):
        raise InventoryFolderError("type_missing")
    digest = store_content(conn, body)
    if digest != metadata.get("content_hash"):
        metadata["content_hash"] = digest
        conn.execute(
            "UPDATE objects SET metadata_json = ?, updated_at = ? WHERE object_id = ?",
            (json.dumps(metadata, sort_keys=True), _now(), str(row["object_id"])),
        )
    folder_path = _folder_of(conn, str(row["object_id"]))
    item = _item_from_row(row, folder_path)
    item["content_hash"] = digest
    return item


def read_content(conn: sqlite3.Connection, identity_id: str, content_hash: str) -> dict[str, Any]:
    """The body for a hash this identity holds. Another identity's body stays unread."""
    ensure_content_table(conn)
    digest = str(content_hash or "").strip()
    if not digest:
        raise InventoryFolderError("content_missing")
    held = False
    for row in conn.execute(
        """
        SELECT objects.metadata_json
        FROM objects
        JOIN asset_possession_records
          ON asset_possession_records.asset_class = ?
         AND asset_possession_records.asset_id = objects.object_id
         AND asset_possession_records.effective_until IS NULL
        WHERE objects.owner_identity_id = ?
          AND asset_possession_records.location_type = 'owner_inventory'
          AND asset_possession_records.location_ref = ?
        """,
        (ASSET_CLASS_OBJECT, identity_id, identity_id),
    ).fetchall():
        if _loads(row["metadata_json"]).get("content_hash") == digest:
            held = True
            break
    if not held:
        raise InventoryFolderError("content_missing")
    stored = conn.execute(
        "SELECT body_json FROM inventory_content WHERE content_hash = ?",
        (digest,),
    ).fetchone()
    if stored is None:
        raise InventoryFolderError("content_missing")
    try:
        body = json.loads(str(stored["body_json"]))
    except json.JSONDecodeError as exc:
        raise InventoryFolderError("content_missing") from exc
    if type(body) is not dict:
        raise InventoryFolderError("content_missing")
    return {"content_hash": digest, "body": body}
