"""Store one live key class after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A class is written only after check_key_class accepts it.
This module does not copy those rules.
The row records the class, that it stays separate, and that a commerce
key is not a balance.
The service kind, the identity use, and the mix stay off the row.
identity, authority, and service each keep a row.
The same class does not write again.
A different class keeps its own row.
A different separate bit, commerce bit, or readable bit on that row is
history_rewrite and leaves the row.
A class outside those three is history_rewrite and leaves the row.
A separate bit that is not true is history_rewrite.
A commerce bit that is not false is history_rewrite.
A readable bit that is not true is history_rewrite.
A bad class, a mix into identity, an authority used as identity, a bad
service kind, a dishonest flag, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
commerce_is_balance is the observation bit and is not a balance.
This module does not call Solana.
It does not import the node runtime.
It does not read, write, or generate a key.
"""

from __future__ import annotations

import sqlite3

from sprawl_key_class import ObservationError, check_key_class

_TABLE = "live_key_class"
_CLASSES = frozenset({"identity", "authority", "service"})
_QUIET = (
    "stored",
    "readable",
    "separate",
    "commerce_is_balance",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_key_class (
    key_class TEXT NOT NULL,
    separate INTEGER NOT NULL,
    commerce_is_balance INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (key_class)
)
"""

_INSERT = """
INSERT INTO live_key_class (
    key_class, separate, commerce_is_balance, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT key_class, separate, commerce_is_balance, readable
FROM live_key_class
WHERE key_class = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_key_class table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_key_class_no_update",
        """
        CREATE TRIGGER live_key_class_no_update
        BEFORE UPDATE ON live_key_class
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_key_class_no_delete",
        """
        CREATE TRIGGER live_key_class_no_delete
        BEFORE DELETE ON live_key_class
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


def _class_key(accepted: dict[str, object]) -> tuple[object, ...]:
    key_class = _text(accepted, "key_class")
    if key_class not in _CLASSES:
        raise ObservationError("history_rewrite")
    separate = _bool_bit(accepted, "separate")
    commerce_is_balance = _bool_bit(accepted, "commerce_is_balance")
    readable = _bool_bit(accepted, "readable")
    if separate is not True:
        raise ObservationError("history_rewrite")
    if commerce_is_balance is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (key_class, 1, 0, 1)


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


def store_key_class(
    conn: sqlite3.Connection,
    *,
    key_class: object,
    service_kind: object = None,
    used_as_identity: object = False,
    mixed_into_identity: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one class. The same class does not write again."""
    accepted = check_key_class(
        key_class=key_class,
        service_kind=service_kind,
        used_as_identity=used_as_identity,
        mixed_into_identity=mixed_into_identity,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "key_class" or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _class_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
