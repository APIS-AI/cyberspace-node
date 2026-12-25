"""Store one live attachment binding after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A binding is written only after check_binding accepts it.
This module does not copy those rules.
The row records the binding class, the transfer behavior, and the lock
authority. The same observation does not write again.
A different class, transfer, or lock is history_rewrite and leaves the row.
A later action on that same binding updates the observation.
Detach does not delete the good. This module does not touch that table.
A consumed binding stays readable. A delete is refused.
A royalty is not a debit of a server balance.
No lamport, balance, or fee column.
This module does not call Solana.
"""

from __future__ import annotations

import sqlite3

from sprawl_attachment_binding import AttachmentBindingError, check_binding

_TABLE = "live_attachment_binding"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_attachment_binding (
    attachment_id TEXT PRIMARY KEY,
    binding_class TEXT NOT NULL,
    transfer_behavior TEXT NOT NULL,
    lock_authority TEXT NOT NULL,
    terms_accepted INTEGER NOT NULL,
    custody_active INTEGER NOT NULL,
    action TEXT NOT NULL,
    execute_before INTEGER NOT NULL,
    execute_after INTEGER NOT NULL,
    consumed INTEGER NOT NULL,
    attachment_remains INTEGER NOT NULL,
    rights_move INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_attachment_binding (
    attachment_id, binding_class, transfer_behavior, lock_authority,
    terms_accepted, custody_active, action, execute_before, execute_after,
    consumed, attachment_remains, rights_move, readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_UPDATE = """
UPDATE live_attachment_binding
SET terms_accepted = ?,
    custody_active = ?,
    action = ?,
    execute_before = ?,
    execute_after = ?,
    consumed = ?,
    attachment_remains = ?,
    rights_move = ?,
    readable = ?
WHERE attachment_id = ?
  AND binding_class = ?
  AND transfer_behavior = ?
  AND lock_authority = ?
"""

_READ = """
SELECT attachment_id, binding_class, transfer_behavior, lock_authority,
       terms_accepted, custody_active, action, execute_before, execute_after,
       consumed, attachment_remains, rights_move, readable
FROM live_attachment_binding
WHERE attachment_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_attachment_binding table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_attachment_binding_no_identity_update",
        """
        CREATE TRIGGER live_attachment_binding_no_identity_update
        BEFORE UPDATE ON live_attachment_binding
        WHEN NEW.binding_class != OLD.binding_class
          OR NEW.transfer_behavior != OLD.transfer_behavior
          OR NEW.lock_authority != OLD.lock_authority
          OR NEW.attachment_id != OLD.attachment_id
        BEGIN
            SELECT RAISE(ABORT, 'history_rewrite');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_attachment_binding_no_delete",
        """
        CREATE TRIGGER live_attachment_binding_no_delete
        BEFORE DELETE ON live_attachment_binding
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


def _fetch(conn: sqlite3.Connection, attachment_id: object) -> tuple[object, ...] | None:
    if type(attachment_id) is not str or attachment_id == "":
        return None
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (attachment_id,)).fetchone()


def _same_identity(row: tuple[object, ...], accepted: dict[str, object]) -> bool:
    return (
        row[1] == accepted["binding_class"]
        and row[2] == accepted["transfer_behavior"]
        and row[3] == accepted["lock_authority"]
    )


def _same_observation(row: tuple[object, ...], accepted: dict[str, object]) -> bool:
    return (
        row[4] == int(accepted["terms_accepted"])
        and row[5] == int(accepted["custody_active"])
        and row[6] == accepted["action"]
        and row[7] == int(accepted["execute_before"])
        and row[8] == int(accepted["execute_after"])
        and row[9] == int(accepted["consumed"])
        and row[10] == int(accepted["attachment_remains"])
        and row[11] == int(accepted["rights_move"])
        and row[12] == int(accepted["readable"])
    )


def _observation(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        int(accepted["terms_accepted"]),
        int(accepted["custody_active"]),
        accepted["action"],
        int(accepted["execute_before"]),
        int(accepted["execute_after"]),
        int(accepted["consumed"]),
        int(accepted["attachment_remains"]),
        int(accepted["rights_move"]),
        int(accepted["readable"]),
    )


def store_attachment_binding(
    conn: sqlite3.Connection,
    *,
    attachment_id: str,
    binding_class: str,
    transfer_behavior: str,
    lock_authority: str,
    terms_accepted: bool,
    custody_active: bool,
    action: str,
    execute_before: bool,
    holds_sol: bool = False,
    writes_balance: bool = False,
) -> dict[str, object]:
    """Store one binding. The same observation does not write again."""
    accepted = check_binding(
        attachment_id=attachment_id,
        binding_class=binding_class,
        transfer_behavior=transfer_behavior,
        lock_authority=lock_authority,
        terms_accepted=terms_accepted,
        custody_active=custody_active,
        action=action,
        execute_before=execute_before,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
    )
    stored = _fetch(conn, accepted["attachment_id"])
    if stored is not None:
        if not _same_identity(stored, accepted):
            raise AttachmentBindingError("history_rewrite")
        if _same_observation(stored, accepted):
            return accepted
        conn.execute(
            _UPDATE,
            _observation(accepted)
            + (
                accepted["attachment_id"],
                accepted["binding_class"],
                accepted["transfer_behavior"],
                accepted["lock_authority"],
            ),
        )
        return accepted
    ensure_schema(conn)
    conn.execute(
        _INSERT,
        (
            accepted["attachment_id"],
            accepted["binding_class"],
            accepted["transfer_behavior"],
            accepted["lock_authority"],
            *_observation(accepted),
        ),
    )
    return accepted
