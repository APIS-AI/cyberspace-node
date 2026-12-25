"""Store one live scene envelope after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An envelope is written only after check_scene_envelope accepts it.
This module does not copy those rules.
The row records the object id, the kind, the owner, and the artifact
pointer when the envelope names one.
A missing pointer and a named pointer each keep their own row.
The same envelope does not write again.
A different object, kind, owner, or pointer keeps its own row.
A different lightweight bit on that same row is history_rewrite
and leaves the row.
Position, bounds, and interaction flags stay off the row.
The check requires them and does not return them.
Plugin meaning stays off the row.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana and does not route SOL.
It does not place the object.
"""

from __future__ import annotations

import sqlite3

from sprawl_scene_envelope import ObservationError, check_scene_envelope

_TABLE = "live_scene_envelope"
_QUIET = (
    "stored",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "lightweight",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_scene_envelope (
    object_id TEXT NOT NULL,
    object_kind TEXT NOT NULL,
    owner_ref TEXT NOT NULL,
    pointer_open INTEGER NOT NULL,
    pointer_text TEXT NOT NULL,
    lightweight INTEGER NOT NULL,
    PRIMARY KEY (
        object_id, object_kind, owner_ref, pointer_open, pointer_text
    )
)
"""

_INSERT = """
INSERT INTO live_scene_envelope (
    object_id, object_kind, owner_ref, pointer_open, pointer_text, lightweight
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT object_id, object_kind, owner_ref, pointer_open, pointer_text, lightweight
FROM live_scene_envelope
WHERE object_id = ? AND object_kind = ? AND owner_ref = ?
  AND pointer_open = ? AND pointer_text = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_scene_envelope table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_scene_envelope_no_update",
        """
        CREATE TRIGGER live_scene_envelope_no_update
        BEFORE UPDATE ON live_scene_envelope
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_scene_envelope_no_delete",
        """
        CREATE TRIGGER live_scene_envelope_no_delete
        BEFORE DELETE ON live_scene_envelope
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


def _text(value: object) -> str | None:
    if type(value) is str and value != "":
        return value
    return None


def _pointer(value: object) -> tuple[int, str] | None:
    if value is None:
        return (1, "")
    if type(value) is str:
        return (0, value)
    return None


def _quiet(accepted: dict[str, object]) -> bool:
    for name in _QUIET:
        if type(accepted.get(name)) is not bool:
            return False
    return True


def _envelope_key(accepted: dict[str, object]) -> tuple[object, ...] | None:
    if accepted.get("kind") != "scene_envelope":
        return None
    identity = _text(accepted.get("object_id"))
    object_kind = _text(accepted.get("object_kind"))
    owner = _text(accepted.get("owner_ref"))
    pointer = _pointer(accepted.get("artifact_pointer"))
    lightweight = accepted.get("lightweight")
    if (
        identity is None
        or object_kind is None
        or owner is None
        or pointer is None
        or type(lightweight) is not bool
    ):
        return None
    return (
        identity,
        object_kind,
        owner,
        pointer[0],
        pointer[1],
        1 if lightweight else 0,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[:5]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_scene_envelope(
    conn: sqlite3.Connection,
    *,
    object_id: object,
    kind: object,
    owner_ref: object,
    position: object,
    bounds: object,
    interaction_flags: object,
    artifact_pointer: object = None,
    plugin_meaning: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one envelope. The same object and pointer do not write again."""
    accepted = check_scene_envelope(
        object_id=object_id,
        kind=kind,
        owner_ref=owner_ref,
        position=position,
        bounds=bounds,
        interaction_flags=interaction_flags,
        artifact_pointer=artifact_pointer,
        plugin_meaning=plugin_meaning,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    key = _envelope_key(accepted)
    if key is None or not _quiet(accepted):
        return accepted
    if (
        accepted["stored"] is not False
        or accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
        or accepted["lightweight"] is not True
    ):
        raise ObservationError("history_rewrite")
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
