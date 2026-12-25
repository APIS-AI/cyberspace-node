"""Store one live key record after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A record is written only after check_key_record accepts it.
This module does not copy those rules.
The row records the key id, the status, that the record has no private
key, and that the identity is not the key.
The identity, the key type, the public key, the issued time, the
revoked time, the replacement, and the metadata stay off the row.
The same key and status do not write again.
A different status on that key keeps its own row.
A different key keeps its own row.
A different private bit, identity bit, or readable bit on that row is
history_rewrite and leaves the row.
A key id that is empty is history_rewrite.
A status outside active, revoked, and replaced is history_rewrite.
A private bit that is not false is history_rewrite.
An identity bit that is not false is history_rewrite.
A readable bit that is not true is history_rewrite.
A private key, a missing field, a bad status, an identity that is the
key, bad metadata, a dishonest flag, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not read, write, or generate a key.
"""

from __future__ import annotations

import sqlite3

from sprawl_key_record import ObservationError, check_key_record

_TABLE = "live_key_record"
_STATUSES = frozenset({"active", "revoked", "replaced"})
_QUIET = (
    "stored",
    "readable",
    "has_private",
    "identity_is_key",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_key_record (
    key_id TEXT NOT NULL,
    status TEXT NOT NULL,
    has_private INTEGER NOT NULL,
    identity_is_key INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (key_id, status)
)
"""

_INSERT = """
INSERT INTO live_key_record (
    key_id, status, has_private, identity_is_key, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT key_id, status, has_private, identity_is_key, readable
FROM live_key_record
WHERE key_id = ? AND status = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_key_record table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_key_record_no_update",
        """
        CREATE TRIGGER live_key_record_no_update
        BEFORE UPDATE ON live_key_record
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_key_record_no_delete",
        """
        CREATE TRIGGER live_key_record_no_delete
        BEFORE DELETE ON live_key_record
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


def _text(accepted: dict[str, object], name: str) -> str:
    value = accepted.get(name)
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _bool_bit(accepted: dict[str, object], name: str) -> bool:
    value = accepted.get(name)
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return value


def _record_key(accepted: dict[str, object]) -> tuple[object, ...]:
    key_id = _text(accepted, "key_id")
    status = _text(accepted, "status")
    if status not in _STATUSES:
        raise ObservationError("history_rewrite")
    has_private = _bool_bit(accepted, "has_private")
    identity_is_key = _bool_bit(accepted, "identity_is_key")
    readable = _bool_bit(accepted, "readable")
    if has_private is not False:
        raise ObservationError("history_rewrite")
    if identity_is_key is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (key_id, status, 0, 0, 1)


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


def store_key_record(
    conn: sqlite3.Connection,
    *,
    key_id: object,
    identity_id: object,
    key_type: object,
    public_key: object,
    status: object,
    issued_at: object,
    revoked_at: object = None,
    replaced_by_key_id: object = None,
    metadata: object = None,
    private_key: object = None,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one record. The same key and status do not write again."""
    accepted = check_key_record(
        key_id=key_id,
        identity_id=identity_id,
        key_type=key_type,
        public_key=public_key,
        status=status,
        issued_at=issued_at,
        revoked_at=revoked_at,
        replaced_by_key_id=replaced_by_key_id,
        metadata=metadata,
        private_key=private_key,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "key_record" or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _record_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
