"""Store one live scene card after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A card is written only after check_scene_card accepts it.
This module does not copy those rules.
The row records the card, the count, and how many items changed.
A world card, a room, the people, the portals, the objects, and
movement state each keep their own row.
A different count or a different changed count keeps its own row.
The same card, count, and changed count do not write again.
A different compact bit on that same row is history_rewrite
and leaves the row.
The summary and the changed items stay off the row.
The check requires them and does not return them.
A raw dump and a heartbeat flood stay off the row.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana and does not route SOL.
It does not inspect the world.
"""

from __future__ import annotations

import sqlite3

from sprawl_scene_card import ObservationError, check_scene_card

_TABLE = "live_scene_card"
_QUIET = (
    "stored",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "compact",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_scene_card (
    card TEXT NOT NULL,
    count INTEGER NOT NULL,
    changed_count INTEGER NOT NULL,
    compact INTEGER NOT NULL,
    PRIMARY KEY (card, count, changed_count)
)
"""

_INSERT = """
INSERT INTO live_scene_card (
    card, count, changed_count, compact
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT card, count, changed_count, compact
FROM live_scene_card
WHERE card = ? AND count = ? AND changed_count = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_scene_card table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_scene_card_no_update",
        """
        CREATE TRIGGER live_scene_card_no_update
        BEFORE UPDATE ON live_scene_card
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_scene_card_no_delete",
        """
        CREATE TRIGGER live_scene_card_no_delete
        BEFORE DELETE ON live_scene_card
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


def _card_key(accepted: dict[str, object]) -> tuple[object, ...] | None:
    card = accepted.get("card")
    count = accepted.get("count")
    changed_count = accepted.get("changed_count")
    compact = accepted.get("compact")
    if type(card) is not str or card == "":
        return None
    if type(count) is not int or type(changed_count) is not int:
        return None
    if type(compact) is not bool:
        return None
    return (card, count, changed_count, 1 if compact else 0)


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[:3]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_scene_card(
    conn: sqlite3.Connection,
    *,
    card: object,
    count: object,
    summary: object,
    changed: object,
    raw_dump: object = False,
    heartbeat_flood: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one scene card. The same card and counts do not write again."""
    accepted = check_scene_card(
        card=card,
        count=count,
        summary=summary,
        changed=changed,
        raw_dump=raw_dump,
        heartbeat_flood=heartbeat_flood,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "scene_card" or not _quiet(accepted):
        return accepted
    key = _card_key(accepted)
    if key is None:
        return accepted
    if (
        accepted["stored"] is not False
        or accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
        or accepted["compact"] is not True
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
