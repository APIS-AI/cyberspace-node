"""Store one live key rotation after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A rotation is written only after check_key_rotation accepts it.
This module does not copy those rules.
The row records the identity, the current key, that the identity was
not replaced, and that no ceremony is required.
The prior key, the prior status, and a private upload stay off the row.
The same identity and current key do not write again.
A different current key keeps its own row.
A different identity keeps its own row.
A different replaced bit, ceremony bit, or readable bit on that row is
history_rewrite and leaves the row.
A replaced bit that is not false is history_rewrite.
A ceremony bit that is not false is history_rewrite.
A readable bit that is not true is history_rewrite.
An identity id that is empty is history_rewrite.
A current key id that is empty is history_rewrite.
A missing field, an identity that was replaced, the same key, a prior
key that is still current, a current key that does not match, a private
upload, a dishonest flag, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not rotate a key.
It does not read, write, or generate a key.
"""

from __future__ import annotations

import sqlite3

from sprawl_key_rotation import ObservationError, check_key_rotation

_TABLE = "live_key_rotation"
_QUIET = (
    "stored",
    "readable",
    "identity_replaced",
    "ceremony_required",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_key_rotation (
    identity_id TEXT NOT NULL,
    current_key_id TEXT NOT NULL,
    identity_replaced INTEGER NOT NULL,
    ceremony_required INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (identity_id, current_key_id)
)
"""

_INSERT = """
INSERT INTO live_key_rotation (
    identity_id, current_key_id, identity_replaced, ceremony_required, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT identity_id, current_key_id, identity_replaced, ceremony_required,
       readable
FROM live_key_rotation
WHERE identity_id = ? AND current_key_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_key_rotation table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_key_rotation_no_update",
        """
        CREATE TRIGGER live_key_rotation_no_update
        BEFORE UPDATE ON live_key_rotation
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_key_rotation_no_delete",
        """
        CREATE TRIGGER live_key_rotation_no_delete
        BEFORE DELETE ON live_key_rotation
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


def _rotation_key(accepted: dict[str, object]) -> tuple[object, ...]:
    identity_id = _text(accepted, "identity_id")
    current_key_id = _text(accepted, "current_key_id")
    identity_replaced = _bool_bit(accepted, "identity_replaced")
    ceremony_required = _bool_bit(accepted, "ceremony_required")
    readable = _bool_bit(accepted, "readable")
    if identity_replaced is not False:
        raise ObservationError("history_rewrite")
    if ceremony_required is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (identity_id, current_key_id, 0, 0, 1)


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


def store_key_rotation(
    conn: sqlite3.Connection,
    *,
    identity_id: object,
    new_identity_id: object,
    prior_key_id: object,
    new_key_id: object,
    prior_status: object,
    current_key_id: object,
    private_uploaded: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one rotation. The same identity and current key do not write again."""
    accepted = check_key_rotation(
        identity_id=identity_id,
        new_identity_id=new_identity_id,
        prior_key_id=prior_key_id,
        new_key_id=new_key_id,
        prior_status=prior_status,
        current_key_id=current_key_id,
        private_uploaded=private_uploaded,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "key_rotation" or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _rotation_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
