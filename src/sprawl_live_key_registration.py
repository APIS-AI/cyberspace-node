"""Store one live key registration after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A registration is written only after check_key_registration accepts it.
This module does not copy those rules.
The row records that the private key is kept and that it is not registered.
The public key, the key type, and the identity request stay off the row.
The same registration does not write again.
A different private bit, registered bit, or readable bit on that row is
history_rewrite and leaves the row.
A private bit that is not true is history_rewrite.
A registered bit that is not false is history_rewrite.
A readable bit that is not true is history_rewrite.
A key that was not generated locally, a submitted private key, a registry
that stores the private key, a missing public key, a missing key type, a
missing request, a dishonest flag, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not read, write, or generate a key.
"""

from __future__ import annotations

import sqlite3

from sprawl_key_registration import ObservationError, check_key_registration

_TABLE = "live_key_registration"
_QUIET = (
    "stored",
    "readable",
    "registered",
    "private_kept",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_key_registration (
    private_kept INTEGER NOT NULL,
    registered INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (private_kept)
)
"""

_INSERT = """
INSERT INTO live_key_registration (
    private_kept, registered, readable
) VALUES (?, ?, ?)
"""

_READ = """
SELECT private_kept, registered, readable
FROM live_key_registration
WHERE private_kept = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_key_registration table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_key_registration_no_update",
        """
        CREATE TRIGGER live_key_registration_no_update
        BEFORE UPDATE ON live_key_registration
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_key_registration_no_delete",
        """
        CREATE TRIGGER live_key_registration_no_delete
        BEFORE DELETE ON live_key_registration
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


def _registration_key(accepted: dict[str, object]) -> tuple[object, ...]:
    private_kept = _bool_bit(accepted, "private_kept")
    registered = _bool_bit(accepted, "registered")
    readable = _bool_bit(accepted, "readable")
    if private_kept is not True:
        raise ObservationError("history_rewrite")
    if registered is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (1, 0, 1)


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[0],)).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_key_registration(
    conn: sqlite3.Connection,
    *,
    generated_locally: object,
    private_kept_locally: object,
    public_key: object,
    key_type: object,
    identity_request: object,
    registry_stores_private: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one registration. The same registration does not write again."""
    accepted = check_key_registration(
        generated_locally=generated_locally,
        private_kept_locally=private_kept_locally,
        public_key=public_key,
        key_type=key_type,
        identity_request=identity_request,
        registry_stores_private=registry_stores_private,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "key_registration" or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _registration_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
