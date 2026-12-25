"""Store one live attached good after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A good is written only after check_attached_good accepts it.
This module does not copy those rules.
An attached good is its own asset. It is stored with no attachment.
The same good does not write again.
A different record for that id is history_rewrite and leaves the row.
A consumed good stays readable. The table is append-only.
A royalty is not a debit of a server balance.
No lamport, balance, or fee column.
This module does not call Solana.
"""

from __future__ import annotations

import sqlite3

from sprawl_attached_good import AttachedGoodError, check_attached_good

_TABLE = "live_attached_good"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_attached_good (
    attached_good_id TEXT PRIMARY KEY,
    attached_good_type TEXT NOT NULL,
    issuer_subject_id TEXT NOT NULL,
    payload_ref TEXT NOT NULL,
    good_state TEXT NOT NULL
)
"""

_INSERT = """
INSERT INTO live_attached_good (
    attached_good_id, attached_good_type, issuer_subject_id,
    payload_ref, good_state
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT attached_good_id, attached_good_type, issuer_subject_id,
       payload_ref, good_state
FROM live_attached_good
WHERE attached_good_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_attached_good table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_attached_good_no_update",
        """
        CREATE TRIGGER live_attached_good_no_update
        BEFORE UPDATE ON live_attached_good
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_attached_good_no_delete",
        """
        CREATE TRIGGER live_attached_good_no_delete
        BEFORE DELETE ON live_attached_good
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


def _fetch(conn: sqlite3.Connection, attached_good_id: object) -> tuple[object, ...] | None:
    if type(attached_good_id) is not str or attached_good_id == "":
        return None
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (attached_good_id,)).fetchone()


def _same(row: tuple[object, ...], accepted: dict[str, object]) -> bool:
    return (
        row[0] == accepted["attached_good_id"]
        and row[1] == accepted["attached_good_type"]
        and row[2] == accepted["issuer_subject_id"]
        and row[3] == accepted["payload_ref"]
        and row[4] == accepted["good_state"]
    )


def store_attached_good(
    conn: sqlite3.Connection,
    *,
    attached_good_id: str,
    attached_good_type: str,
    issuer_subject_id: str,
    payload_ref: str,
    good_state: str,
    is_item_instance: bool = False,
    visible_only_when_attached: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
) -> dict[str, object]:
    """Store one good. The same good does not write again."""
    accepted = check_attached_good(
        attached_good_id=attached_good_id,
        attached_good_type=attached_good_type,
        issuer_subject_id=issuer_subject_id,
        payload_ref=payload_ref,
        good_state=good_state,
        is_item_instance=is_item_instance,
        visible_only_when_attached=visible_only_when_attached,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
    )
    stored_id = accepted["attached_good_id"]
    stored = _fetch(conn, stored_id)
    if stored is not None:
        if _same(stored, accepted):
            return accepted
        raise AttachedGoodError("history_rewrite")
    ensure_schema(conn)
    conn.execute(
        _INSERT,
        (
            accepted["attached_good_id"],
            accepted["attached_good_type"],
            accepted["issuer_subject_id"],
            accepted["payload_ref"],
            accepted["good_state"],
        ),
    )
    return accepted
