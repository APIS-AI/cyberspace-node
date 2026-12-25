"""Store one live affordance after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A socket is written only after check_affordance accepts it.
This module does not copy those rules.
The row records the object, the affordance, the channel, and the subscribe mode.
The same four do not write again.
A different object, affordance, channel, or subscribe mode keeps its own row.
A different readable bit or raw media bit on that row
is history_rewrite and leaves the row.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not place the object and does not define a renderer.
"""

from __future__ import annotations

import sqlite3

from sprawl_telemetry_affordance import ObservationError, check_affordance

_TABLE = "live_affordance"
_QUIET = (
    "stored",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "readable",
    "raw_media",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_affordance (
    object_id TEXT NOT NULL,
    affordance TEXT NOT NULL,
    channel TEXT NOT NULL,
    subscribes TEXT NOT NULL,
    readable INTEGER NOT NULL,
    raw_media INTEGER NOT NULL,
    PRIMARY KEY (object_id, affordance, channel, subscribes)
)
"""

_INSERT = """
INSERT INTO live_affordance (
    object_id, affordance, channel, subscribes, readable, raw_media
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT object_id, affordance, channel, subscribes, readable, raw_media
FROM live_affordance
WHERE object_id = ? AND affordance = ? AND channel = ? AND subscribes = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_affordance table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_affordance_no_update",
        """
        CREATE TRIGGER live_affordance_no_update
        BEFORE UPDATE ON live_affordance
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_affordance_no_delete",
        """
        CREATE TRIGGER live_affordance_no_delete
        BEFORE DELETE ON live_affordance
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


def _quiet(accepted: dict[str, object]) -> bool:
    for name in _QUIET:
        if type(accepted.get(name)) is not bool:
            return False
    return True


def _text(value: object) -> str | None:
    if type(value) is not str or value == "":
        return None
    return value


def _affordance_key(accepted: dict[str, object]) -> tuple[object, ...] | None:
    object_id = _text(accepted.get("object_id"))
    affordance = _text(accepted.get("affordance"))
    channel = _text(accepted.get("channel"))
    subscribes = _text(accepted.get("subscribes"))
    readable = accepted.get("readable")
    raw_media = accepted.get("raw_media")
    if object_id is None or affordance is None or channel is None:
        return None
    if subscribes is None:
        return None
    if type(readable) is not bool or type(raw_media) is not bool:
        return None
    return (
        object_id,
        affordance,
        channel,
        subscribes,
        1 if readable else 0,
        1 if raw_media else 0,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    row = conn.execute(_READ, key[:4]).fetchone()
    if row is None:
        return None
    return tuple(row)


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_affordance(
    conn: sqlite3.Connection,
    *,
    object_id: object,
    affordance: object,
    channel: object,
    subscribes: object,
    raw_video: object = False,
    full_stream: object = False,
    renderer_defined: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one socket. The same four do not write again."""
    accepted = check_affordance(
        object_id=object_id,
        affordance=affordance,
        channel=channel,
        subscribes=subscribes,
        raw_video=raw_video,
        full_stream=full_stream,
        renderer_defined=renderer_defined,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "affordance" or not _quiet(accepted):
        return accepted
    key = _affordance_key(accepted)
    if key is None:
        return accepted
    if (
        accepted["stored"] is not False
        or accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
        or accepted["readable"] is not True
        or accepted["raw_media"] is not False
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
