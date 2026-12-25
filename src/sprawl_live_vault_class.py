"""Store one live vault class after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A class is written only after check_vault_class accepts it.
This module does not copy those rules.
The row records the kind, the vault, the class, that hosting is not
ownership, and that the row is readable.
The check returns the vault, the class, and the owner bit, so those stay
on the row.
The owner bit is false. Hosting is not ownership.
The class is private, merchant, public_commercial, or partner.
Forever after a sale and becoming the owner stay off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the vault and the class.
The same vault and class do not write again.
A false flag does not change the row.
A whitespace vault is its own row.
A different vault is another row.
A different class is another row.
A different owner bit for that vault and class is history_rewrite and
leaves the row.
A different readable bit for that vault and class is history_rewrite and
leaves the row.
A kind that is not vault class returns without a write.
A vault that is missing, not a string, or empty is history_rewrite.
A class that is missing, not a string, empty, or not cataloged is
history_rewrite.
An owner bit that is missing, not a bool, or not false is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names forever after a sale, becoming the owner, or a SOL
hold is history_rewrite.
A bad vault, a bad class, and a dishonest flag stay off the row.
Forever after a sale, becoming the owner, a SOL hold, a written balance,
and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not make the host the owner.
It does not keep a class forever because of a sale.
It does not read, write, or generate a private key.
The claim is readable.
The owner bit stays false.
Hosting is not ownership.
A sale does not freeze the class.
The catalog is private, merchant, public_commercial, and partner.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_vault_class import (
    ObservationError,
    check_vault_class,
)

_TABLE = "live_vault_class"
_KIND = "vault_class"
_CLASSES = ("private", "merchant", "public_commercial", "partner")
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "forever_after_sale",
    "becomes_owner",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_vault_class (
    kind TEXT NOT NULL,
    vault_id TEXT NOT NULL,
    vault_class TEXT NOT NULL,
    owner INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, vault_id, vault_class)
)
"""

_INSERT = """
INSERT INTO live_vault_class (
    kind, vault_id, vault_class, owner, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, vault_id, vault_class, owner, readable
FROM live_vault_class
WHERE kind = ? AND vault_id = ? AND vault_class = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_vault_class table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_vault_class_no_update",
        """
        CREATE TRIGGER live_vault_class_no_update
        BEFORE UPDATE ON live_vault_class
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_vault_class_no_delete",
        """
        CREATE TRIGGER live_vault_class_no_delete
        BEFORE DELETE ON live_vault_class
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


def _class_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    vault_id = accepted.get("vault_id")
    if type(vault_id) is not str or vault_id == "":
        raise ObservationError("history_rewrite")
    vault_class = accepted.get("vault_class")
    if type(vault_class) is not str or vault_class not in _CLASSES:
        raise ObservationError("history_rewrite")
    owner = _bool_bit(accepted, "owner")
    if owner is not False:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        vault_id,
        vault_class,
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


def store_vault_class(
    conn: sqlite3.Connection,
    *,
    vault_id: object,
    vault_class: object,
    forever_after_sale: object = False,
    becomes_owner: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one class. The same vault and class do not write again."""
    accepted = check_vault_class(
        vault_id=vault_id,
        vault_class=vault_class,
        forever_after_sale=forever_after_sale,
        becomes_owner=becomes_owner,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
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
