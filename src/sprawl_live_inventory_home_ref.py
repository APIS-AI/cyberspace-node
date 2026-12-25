"""Store one live inventory home ref after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A ref is written only after check_inventory_home_ref accepts it.
This module does not copy those rules.
The row records the kind, the subject, the ref, the shape, that identity
stays stable, and that the row is readable.
The check returns the subject, the ref, the shape, and the identity bit,
so those stay on the row.
The identity bit is true. Identity stays stable.
The shape is abstract, uri, provider, vault_set, or alias.
Payload bytes and an identity rewrite stay off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the subject, the ref, and the shape.
The same subject, ref, and shape do not write again.
A false flag does not change the row.
A whitespace subject is its own row.
A whitespace ref is its own row.
A different subject is another row.
A different ref is another row.
A different shape is another row.
A different identity bit for that subject, ref, and shape is
history_rewrite and leaves the row.
A different readable bit for that subject, ref, and shape is
history_rewrite and leaves the row.
A kind that is not inventory home ref returns without a write.
A subject that is missing, not a string, or empty is history_rewrite.
A ref that is missing, not a string, or empty is history_rewrite.
A shape that is missing, not a string, empty, or not cataloged is
history_rewrite.
An identity bit that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names payload bytes, an identity rewrite, or a SOL hold
is history_rewrite.
A bad subject, a bad ref, a bad shape, and a dishonest flag stay off
the row.
Payload bytes, an identity rewrite, a SOL hold, a written balance, and
a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not store payload bytes.
It does not rewrite identity.
It does not read, write, or generate a private key.
The claim is readable.
The identity bit stays true.
Identity stays stable.
A ref is not the payload.
The catalog is abstract, uri, provider, vault_set, and alias.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_inventory_home_ref import (
    ObservationError,
    check_inventory_home_ref,
)

_TABLE = "live_inventory_home_ref"
_KIND = "inventory_home_ref"
_SHAPES = ("abstract", "uri", "provider", "vault_set", "alias")
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "stores_payload_bytes",
    "rewrites_identity",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_inventory_home_ref (
    kind TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    ref TEXT NOT NULL,
    shape TEXT NOT NULL,
    identity_stable INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, subject_id, ref, shape)
)
"""

_INSERT = """
INSERT INTO live_inventory_home_ref (
    kind, subject_id, ref, shape, identity_stable, readable
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, subject_id, ref, shape, identity_stable, readable
FROM live_inventory_home_ref
WHERE kind = ? AND subject_id = ? AND ref = ? AND shape = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_inventory_home_ref table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_inventory_home_ref_no_update",
        """
        CREATE TRIGGER live_inventory_home_ref_no_update
        BEFORE UPDATE ON live_inventory_home_ref
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_inventory_home_ref_no_delete",
        """
        CREATE TRIGGER live_inventory_home_ref_no_delete
        BEFORE DELETE ON live_inventory_home_ref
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


def _ref_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    subject_id = accepted.get("subject_id")
    if type(subject_id) is not str or subject_id == "":
        raise ObservationError("history_rewrite")
    ref = accepted.get("ref")
    if type(ref) is not str or ref == "":
        raise ObservationError("history_rewrite")
    shape = accepted.get("shape")
    if type(shape) is not str or shape not in _SHAPES:
        raise ObservationError("history_rewrite")
    identity_stable = _bool_bit(accepted, "identity_stable")
    if identity_stable is not True:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        subject_id,
        ref,
        shape,
        1,
        1,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[0], key[1], key[2], key[3])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_inventory_home_ref(
    conn: sqlite3.Connection,
    *,
    subject_id: object,
    ref: object,
    shape: object = "abstract",
    stores_payload_bytes: object = False,
    rewrites_identity: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one ref. The same subject, ref, and shape do not write again."""
    accepted = check_inventory_home_ref(
        subject_id=subject_id,
        ref=ref,
        shape=shape,
        stores_payload_bytes=stores_payload_bytes,
        rewrites_identity=rewrites_identity,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _ref_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
