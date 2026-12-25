"""Store one live vault migration after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A migration is written only after check_vault_migration accepts it.
This module does not copy those rules.
The row records the kind, the subject, whether the migration is blocked,
that the export stays legible, that it is not a hostage, and that the row
is readable.
The check returns the subject, the blocked bit, the legible bit, and the
hostage bit, so those stay on the row.
The legible bit is true. The export stays legible.
The hostage bit is false. A migration is not a hostage.
The blocked bit is the check's blocked bit.
A reason stays off the row.
Records that are exportable and payload refs that are exportable stay off
the row.
A history rewrite, a seamless requirement, a SOL hold, a written balance,
and a routed balance stay off the row.
Uniqueness is the subject and the blocked bit.
The same subject and blocked bit do not write again.
A false flag does not change the row.
A reason does not change the row.
An open export and a blocked export of the same subject are different rows.
A whitespace subject is its own row.
A different subject is another row.
A different blocked bit is another row.
A different legible bit for that subject and blocked bit is history_rewrite
and leaves the row.
A different hostage bit for that subject and blocked bit is history_rewrite
and leaves the row.
A different readable bit for that subject and blocked bit is history_rewrite
and leaves the row.
A kind that is not vault migration returns without a write.
A subject that is missing, not a string, or empty is history_rewrite.
A blocked bit that is missing or not a bool is history_rewrite.
A legible bit that is missing, not a bool, or not true is history_rewrite.
A hostage bit that is missing, not a bool, or not false is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names an export flag, a history rewrite, a seamless
requirement, or a SOL hold is history_rewrite.
A bad subject, a silent block, and a dishonest flag stay off the row.
A history rewrite, a hostage, a seamless requirement, a SOL hold, a written
balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not rewrite history.
It does not hold the subject hostage.
It does not require a seamless move.
It does not store a reason.
It does not read, write, or generate a private key.
The claim is readable.
The legible bit stays true.
The hostage bit stays false.
The export stays legible.
A migration is not a hostage.
A block names a reason, and that reason stays off the row.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_vault_migration import (
    ObservationError,
    check_vault_migration,
)

_TABLE = "live_vault_migration"
_KIND = "vault_migration"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "records_exportable",
    "payload_refs_exportable",
    "rewrites_history",
    "seamless_required",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_vault_migration (
    kind TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    blocked INTEGER NOT NULL,
    legible INTEGER NOT NULL,
    hostage INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, subject_id, blocked)
)
"""

_INSERT = """
INSERT INTO live_vault_migration (
    kind, subject_id, blocked, legible, hostage, readable
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, subject_id, blocked, legible, hostage, readable
FROM live_vault_migration
WHERE kind = ? AND subject_id = ? AND blocked = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_vault_migration table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_vault_migration_no_update",
        """
        CREATE TRIGGER live_vault_migration_no_update
        BEFORE UPDATE ON live_vault_migration
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_vault_migration_no_delete",
        """
        CREATE TRIGGER live_vault_migration_no_delete
        BEFORE DELETE ON live_vault_migration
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


def _no_balance(accepted: dict[str, object]) -> None:
    for name in _CLOSED:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _bool_bit(accepted: dict[str, object], name: str) -> bool:
    value = accepted.get(name)
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return value


def _migration_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    subject_id = accepted.get("subject_id")
    if type(subject_id) is not str or subject_id == "":
        raise ObservationError("history_rewrite")
    blocked = _bool_bit(accepted, "blocked")
    legible = _bool_bit(accepted, "legible")
    if legible is not True:
        raise ObservationError("history_rewrite")
    hostage = _bool_bit(accepted, "hostage")
    if hostage is not False:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        subject_id,
        1 if blocked else 0,
        1,
        0,
        1,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[0], key[1], key[2])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_vault_migration(
    conn: sqlite3.Connection,
    *,
    subject_id: object,
    records_exportable: object = True,
    payload_refs_exportable: object = True,
    rewrites_history: object = False,
    blocked: object = False,
    reason: object = "",
    hostage: object = False,
    seamless_required: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one migration. The same subject and blocked bit do not write again."""
    accepted = check_vault_migration(
        subject_id=subject_id,
        records_exportable=records_exportable,
        payload_refs_exportable=payload_refs_exportable,
        rewrites_history=rewrites_history,
        blocked=blocked,
        reason=reason,
        hostage=hostage,
        seamless_required=seamless_required,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _migration_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
