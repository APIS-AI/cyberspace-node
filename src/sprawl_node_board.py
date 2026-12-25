"""The node board. A connected post is stored here, and another profile can search it.

The authenticated identity is the poster. A display name is a label. A row that
names no ad account is that notice. A row that names an ad account counts only
when one stored bid matches. This module does not sell node names, does not
rank a bid, and does not call Solana.
"""
from __future__ import annotations

import importlib
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

import sprawl_ad_count as ad_count


MAX_BOARD = 2000
MAX_PER_POSTER = 20


class BoardError(ValueError):
    def __init__(self, code: str, hint: str) -> None:
        super().__init__(code)
        self.code = code
        self.hint = hint


def _places() -> Any:
    root = Path(__file__).resolve().parents[2] / "client"
    client = str(root / "src" if (root / "src").is_dir() else root)
    inserted = client not in sys.path
    if inserted:
        sys.path.insert(0, client)
    try:
        places = importlib.import_module("sprawl_places")
        importlib.import_module("sprawl_search_catalog")
    finally:
        if inserted and sys.path and sys.path[0] == client:
            sys.path.pop(0)
    return places


def ensure(conn: sqlite3.Connection) -> None:
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS classified_ads (
            ad_id TEXT PRIMARY KEY,
            category TEXT NOT NULL,
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            attachments_json TEXT NOT NULL,
            poster_identity_id TEXT NOT NULL,
            poster_display_name TEXT,
            created_at TEXT NOT NULL,
            withdrawn INTEGER NOT NULL DEFAULT 0
        )
        """
    )


def _identity(value: str) -> str:
    identity_id = " ".join(str(value or "").split())
    if not identity_id or len(identity_id) > 80:
        raise BoardError("ad_poster_required", "An ad names the person who posted it.")
    return identity_id


def _counting(conn: sqlite3.Connection, *, poster_id: str | None = None) -> list[sqlite3.Row]:
    """Rows that count. A free notice counts. A paid row counts after its bid."""
    present = {str(row[1]) for row in conn.execute("PRAGMA table_info(classified_ads)")}
    extra = ad_count.sql_columns(present)
    where = "withdrawn = 0"
    params: tuple[Any, ...] = ()
    if poster_id is not None:
        where += " AND poster_identity_id = ?"
        params = (poster_id,)
    rows = conn.execute(
        f"""
        SELECT ad_id, category, title, body, attachments_json,
               poster_identity_id, poster_display_name, created_at, {extra}
        FROM classified_ads
        WHERE {where}
        ORDER BY created_at DESC, ad_id DESC
        """,
        params,
    ).fetchall()
    return [row for row in rows if ad_count.phase(conn, row) in ("notice", "open")]


def post_ad(conn: sqlite3.Connection, *, identity_id: str, ad: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(ad, dict):
        raise BoardError("ad_required", "An ad is a title, a category, and optional attachments.")
    poster_id = _identity(identity_id)
    places = _places()
    claimed_id = " ".join(str(ad.get("ad_id") or "").split())
    if len(claimed_id) > 80:
        raise BoardError("ad_id_invalid", "That ad id is too long.")
    try:
        cleaned = places.build_ad(
            title=ad.get("title"),
            category=str(ad.get("category") or ""),
            body=ad.get("body"),
            attachments=ad.get("attachments"),
            poster_identity_id=poster_id,
            poster_display_name=str(ad.get("poster_display_name") or ""),
            ad_id=claimed_id or None,
        )
    except places.PlaceError as exc:
        raise BoardError(exc.code, exc.hint) from exc
    ensure(conn)
    existing = conn.execute(
        "SELECT poster_identity_id, withdrawn FROM classified_ads WHERE ad_id = ?",
        (cleaned["ad_id"],),
    ).fetchone()
    if existing is not None and str(existing["poster_identity_id"]) != poster_id:
        raise BoardError("ad_not_yours", "That ad belongs to someone else. It stays up.")
    replacing = existing is not None and int(existing["withdrawn"] or 0) == 0
    if not replacing:
        mine = len(_counting(conn, poster_id=poster_id))
        if mine >= MAX_PER_POSTER:
            raise BoardError(
                "poster_ad_limit",
                "You already have 20 ads on this board. Take one down first.",
            )
        total = len(_counting(conn))
        if total >= MAX_BOARD:
            raise BoardError("board_full", "This node's board is full.")
    conn.execute(
        """
        INSERT INTO classified_ads (
            ad_id, category, title, body, attachments_json,
            poster_identity_id, poster_display_name, created_at, withdrawn
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)
        ON CONFLICT(ad_id) DO UPDATE SET
            category = excluded.category,
            title = excluded.title,
            body = excluded.body,
            attachments_json = excluded.attachments_json,
            poster_display_name = excluded.poster_display_name,
            created_at = excluded.created_at,
            withdrawn = 0
        """,
        (
            cleaned["ad_id"],
            cleaned["category"],
            cleaned["title"],
            cleaned["body"],
            json.dumps(cleaned["attachments"], sort_keys=True),
            poster_id,
            cleaned.get("poster_display_name"),
            cleaned["created_at"],
        ),
    )
    return cleaned


def _row_to_ad(row: sqlite3.Row) -> dict[str, Any]:
    try:
        attachments = json.loads(str(row["attachments_json"] or "[]"))
    except json.JSONDecodeError:
        attachments = []
    if not isinstance(attachments, list):
        attachments = []
    return {
        "ad_id": row["ad_id"],
        "title": row["title"],
        "category": row["category"],
        "body": row["body"],
        "attachments": attachments,
        "poster_identity_id": row["poster_identity_id"],
        "poster_display_name": row["poster_display_name"],
        "created_at": row["created_at"],
    }


def search_ads(
    conn: sqlite3.Connection,
    *,
    query: str = "",
    category: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> dict[str, Any]:
    places = _places()
    ensure(conn)
    rows = _counting(conn)
    return places.search_board(
        {"ads": [_row_to_ad(row) for row in rows]},
        query=query,
        category=str(category or "").strip().lower() or None,
        limit=limit,
        offset=offset,
    )


def withdraw_ad(conn: sqlite3.Connection, *, identity_id: str, ad_id: str) -> dict[str, Any]:
    poster_id = _identity(identity_id)
    cleaned_id = " ".join(str(ad_id or "").split())
    if not cleaned_id:
        raise BoardError("ad_id_required", "Name the ad to take down.")
    ensure(conn)
    row = conn.execute(
        "SELECT poster_identity_id, withdrawn FROM classified_ads WHERE ad_id = ?",
        (cleaned_id,),
    ).fetchone()
    if row is None or (int(row["withdrawn"] or 0) == 1 and str(row["poster_identity_id"]) != poster_id):
        raise BoardError("ad_not_found", "That ad is not on this node's board.")
    if str(row["poster_identity_id"]) != poster_id:
        raise BoardError("ad_not_yours", "That ad belongs to someone else. It stays up.")
    conn.execute("UPDATE classified_ads SET withdrawn = 1 WHERE ad_id = ?", (cleaned_id,))
    return {"ad_id": cleaned_id, "withdrawn": True}
