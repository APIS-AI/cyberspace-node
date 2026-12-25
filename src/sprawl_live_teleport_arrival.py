"""Store one live teleport arrival card after the checks accept it.

The node runtime reaches this store through sprawl_live_records.
A card is written only after check_teleport_card_edit and
check_teleport_card accept it. This module does not copy those rules.
The row records the scope, the scope id, the revision, the text, the
media type, and the graphic bytes.
The permission list stays off the row.
The same text, media type, and graphic do not write again.
A later edit appends the next revision.
The latest revision is the card a teleport reads.
A simple fetch leaves both toggles off, does not read the row, and returns
no text and no image URL. A teleport result gives an image URL, not the bytes.
The table is append-only.
No lamport, balance, or fee column.
This module does not call Solana and does not move a landing point.
"""

from __future__ import annotations

import sqlite3

from sprawl_teleport_arrival import (
    ArrivalError,
    check_teleport_card,
    check_teleport_card_edit,
    check_teleport_fetch,
)

_TABLE = "live_teleport_card"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_teleport_card (
    scope TEXT NOT NULL,
    scope_id TEXT NOT NULL,
    revision INTEGER NOT NULL,
    arrival_text TEXT NOT NULL,
    media_type TEXT NOT NULL,
    graphic BLOB NOT NULL,
    graphic_size INTEGER NOT NULL,
    PRIMARY KEY (scope, scope_id, revision)
)
"""

_INSERT = """
INSERT INTO live_teleport_card (
    scope, scope_id, revision, arrival_text, media_type, graphic, graphic_size
) VALUES (?, ?, ?, ?, ?, ?, ?)
"""

_LATEST = """
SELECT revision, arrival_text, media_type, graphic, graphic_size
FROM live_teleport_card
WHERE scope = ? AND scope_id = ?
ORDER BY revision DESC
LIMIT 1
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_teleport_card table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_teleport_card_no_update",
        """
        CREATE TRIGGER live_teleport_card_no_update
        BEFORE UPDATE ON live_teleport_card
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_teleport_card_no_delete",
        """
        CREATE TRIGGER live_teleport_card_no_delete
        BEFORE DELETE ON live_teleport_card
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )


def _ensure_trigger(conn: sqlite3.Connection, name: str, sql: str) -> None:
    found = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'trigger' AND name = ?",
        (name,),
    ).fetchone()
    if found is None:
        conn.execute(sql)


def _table_exists(conn: sqlite3.Connection) -> bool:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = ?
        """,
        (_TABLE,),
    ).fetchone()
    return found is not None


def _latest(
    conn: sqlite3.Connection,
    scope: str,
    scope_id: str,
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_LATEST, (scope, scope_id)).fetchone()


def _blank_text(value: object) -> str:
    if type(value) is str:
        return value
    return ""


def _blank_media(value: object) -> str:
    if type(value) is str:
        return value
    return ""


def _blob(value: object) -> bytes:
    if type(value) is bytes:
        return value
    return b""


def store_teleport_card(
    conn: sqlite3.Connection,
    *,
    scope: object,
    scope_id: object,
    arrival_text: object = None,
    graphic: object = None,
    media_type: object = None,
    role_keys: object = None,
    permissions: object = None,
    direct_user_grant: object = False,
    actor_is_owner: object = False,
    actor_is_group_owner: object = False,
    actor_is_node_owner: object = False,
    has_room_edit: object = False,
    has_group_admin: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
    moves_landing: object = False,
) -> dict[str, object]:
    """Store one card. The same text and graphic do not write again."""
    check_teleport_card_edit(
        scope=scope,
        scope_id=scope_id,
        role_keys=role_keys,
        permissions=permissions,
        direct_user_grant=direct_user_grant,
        actor_is_owner=actor_is_owner,
        actor_is_group_owner=actor_is_group_owner,
        actor_is_node_owner=actor_is_node_owner,
        has_room_edit=has_room_edit,
        has_group_admin=has_group_admin,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
        moves_landing=moves_landing,
    )
    accepted = check_teleport_card(
        scope=scope,
        scope_id=scope_id,
        arrival_text=arrival_text,
        graphic=graphic,
        media_type=media_type,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
        moves_landing=moves_landing,
    )
    found_scope = accepted["scope"]
    found_id = accepted["scope_id"]
    if type(found_scope) is not str or type(found_id) is not str:
        raise ArrivalError("bad_scope")
    text = _blank_text(accepted["arrival_text"])
    media = _blank_media(accepted["media_type"])
    blob = _blob(accepted["graphic"])
    size = accepted["graphic_size"]
    if type(size) is not int or size != len(blob):
        raise ArrivalError("graphic_too_large")
    if accepted["core_renders_graphic"] is not False or accepted["moves_landing"] is not False:
        raise ArrivalError("history_rewrite")
    stored = _latest(conn, found_scope, found_id)
    if stored is not None:
        if (
            stored[1] == text
            and stored[2] == media
            and stored[3] == blob
            and stored[4] == size
        ):
            return accepted
    revision = 1 if stored is None else int(stored[0]) + 1
    ensure_schema(conn)
    conn.execute(
        _INSERT,
        (found_scope, found_id, revision, text, media, blob, size),
    )
    return accepted


def fetch_teleport_card(
    conn: sqlite3.Connection,
    *,
    scope: object,
    scope_id: object,
    kind: object,
    phase: object,
    audience: object,
    fetch_text: object = False,
    fetch_graphic: object = False,
    approaching: object = False,
    portal_id: object = None,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
    moves_landing: object = False,
) -> dict[str, object]:
    """Read the latest card through the fetch toggles. This writes nothing."""
    text: object = None
    media: object = None
    blob: object = None
    if (
        (fetch_text is True or fetch_graphic is True)
        and type(scope) is str
        and type(scope_id) is str
    ):
        stored = _latest(conn, scope, scope_id)
        if stored is not None:
            text = stored[1] if stored[1] != "" else None
            media = stored[2] if stored[2] != "" else None
            blob = stored[3] if stored[3] != b"" else None
    return check_teleport_fetch(
        scope=scope,
        scope_id=scope_id,
        kind=kind,
        phase=phase,
        audience=audience,
        arrival_text=text,
        graphic=blob,
        media_type=media,
        fetch_text=fetch_text,
        fetch_graphic=fetch_graphic,
        approaching=approaching,
        portal_id=portal_id,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
        moves_landing=moves_landing,
    )
