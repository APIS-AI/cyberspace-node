"""Store one live vault nonloss after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A nonloss is written only after check_vault_nonloss accepts it.
This module does not copy those rules.
The row records the kind, the subject, that the vault stays portable, that
APIS does not host every vault, and that the row is readable.
The check returns the subject, the portable bit, and the APIS host bit, so
those stay on the row.
The portable bit is true. The subject stays exportable.
The APIS host bit is false. APIS does not host every vault.
An export, a self host, a user choice, a world-only vault, a trap migration,
and a mandatory APIS host stay off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the subject.
The same subject does not write again.
A false flag does not change the row.
An allowed true flag does not change the row.
A self host and a user choice may each be true, and both may be true.
The export stays true.
Those bits are not the row.
A whitespace subject is its own row.
A different subject is another row.
A different portable bit for that subject is history_rewrite and leaves the
row.
A different APIS host bit for that subject is history_rewrite and leaves the
row.
A different readable bit for that subject is history_rewrite and leaves the
row.
A kind that is not vault nonloss returns without a write.
A subject that is missing, not a string, or empty is history_rewrite.
A portable bit that is missing, not a bool, or not true is history_rewrite.
An APIS host bit that is missing, not a bool, or not false is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
An exportable bit on the result that is not true is history_rewrite.
A result that names a self host, a user choice, a world-only vault, a trap
migration, a mandatory APIS host, or a SOL hold is history_rewrite.
A bad subject, an export that is not true, and a dishonest flag stay off the
row.
A world-only vault, a trap migration, a mandatory APIS host, a missing choice,
a SOL hold, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not trap a migration.
It does not make APIS the only host.
It does not make the world the only vault.
It does not store a private key.
The claim is readable.
The portable bit stays true.
The subject stays exportable.
APIS does not host every vault.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_vault_nonloss import (
    ObservationError,
    check_vault_nonloss,
)

_TABLE = "live_vault_nonloss"
_KIND = "vault_nonloss"
_QUIET = (
    "stored",
    "readable",
)
_REQUIRED = (
    "exportable",
)
_CLOSED = (
    "self_host",
    "user_chooses",
    "world_only",
    "trap_migration",
    "apis_mandatory",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_vault_nonloss (
    kind TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    portable INTEGER NOT NULL,
    apis_hosts_all INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, subject_id)
)
"""

_INSERT = """
INSERT INTO live_vault_nonloss (
    kind, subject_id, portable, apis_hosts_all, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, subject_id, portable, apis_hosts_all, readable
FROM live_vault_nonloss
WHERE kind = ? AND subject_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_vault_nonloss table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_vault_nonloss_no_update",
        """
        CREATE TRIGGER live_vault_nonloss_no_update
        BEFORE UPDATE ON live_vault_nonloss
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_vault_nonloss_no_delete",
        """
        CREATE TRIGGER live_vault_nonloss_no_delete
        BEFORE DELETE ON live_vault_nonloss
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
    for name in _REQUIRED:
        if name in accepted and accepted[name] is not True:
            raise ObservationError("history_rewrite")
    for name in _CLOSED:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _bool_bit(accepted: dict[str, object], name: str) -> bool:
    value = accepted.get(name)
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return value


def _nonloss_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    subject_id = accepted.get("subject_id")
    if type(subject_id) is not str or subject_id == "":
        raise ObservationError("history_rewrite")
    portable = _bool_bit(accepted, "portable")
    if portable is not True:
        raise ObservationError("history_rewrite")
    apis_hosts_all = _bool_bit(accepted, "apis_hosts_all")
    if apis_hosts_all is not False:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        subject_id,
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
    return conn.execute(_READ, (key[0], key[1])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_vault_nonloss(
    conn: sqlite3.Connection,
    *,
    subject_id: object,
    exportable: object = True,
    self_host: object = False,
    user_chooses: object = True,
    world_only: object = False,
    trap_migration: object = False,
    apis_mandatory: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one nonloss. The same subject does not write again."""
    accepted = check_vault_nonloss(
        subject_id=subject_id,
        exportable=exportable,
        self_host=self_host,
        user_chooses=user_chooses,
        world_only=world_only,
        trap_migration=trap_migration,
        apis_mandatory=apis_mandatory,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _nonloss_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
