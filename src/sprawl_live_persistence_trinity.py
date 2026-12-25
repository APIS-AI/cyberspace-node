"""Store one live persistence trinity after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A trinity is written only after check_persistence_trinity accepts it.
This module does not copy those rules.
The row records the kind, the subject, the layer, and that the row is readable.
The check returns the subject and the layer, so those stay on the row.
The registry, the vault, the world, and the settlement are the layers.
A registry does not store payload bytes and does not host a payload.
A vault does not become the owner.
A world does not hold canonical ownership and does not store payload bytes.
A settlement does not host a payload.
Those flags stay off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the subject and the layer.
The same subject and layer do not write again.
A false flag does not change the row.
An allowed true flag does not change the row.
A vault may store payload bytes and may host a payload.
A registry and a settlement may name canonical ownership.
Those bits are not the row.
A whitespace subject is its own row.
A different subject is another row.
A different layer is another row.
A different readable bit for that subject and layer is history_rewrite and
leaves the row.
A kind that is not persistence trinity returns without a write.
A subject that is missing, not a string, or empty is history_rewrite.
A layer that is missing, not a string, or not a member is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names payload bytes, a vault that becomes the owner, canonical
ownership, a hosted payload, or a SOL hold is history_rewrite.
A bad subject, a bad layer, and a dishonest flag stay off the row.
A registry that stores payload bytes, a registry that hosts a payload, a vault
that becomes the owner, a world that holds canonical ownership, a world that
stores payload bytes, a settlement that hosts a payload, a SOL hold, a written
balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not store payload bytes.
It does not make a vault the owner.
It does not give the world canonical ownership.
It does not host a payload.
It does not store a private key.
The claim is readable.
The four layers are different rows.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_persistence_trinity import (
    ObservationError,
    check_persistence_trinity,
)

_TABLE = "live_persistence_trinity"
_KIND = "persistence_trinity"
_LAYERS = (
    "registry",
    "vault",
    "world",
    "settlement",
)
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "stores_payload_bytes",
    "becomes_owner",
    "canonical_ownership",
    "hosts_payload",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_persistence_trinity (
    kind TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    layer TEXT NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, subject_id, layer)
)
"""

_INSERT = """
INSERT INTO live_persistence_trinity (
    kind, subject_id, layer, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, subject_id, layer, readable
FROM live_persistence_trinity
WHERE kind = ? AND subject_id = ? AND layer = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_persistence_trinity table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_persistence_trinity_no_update",
        """
        CREATE TRIGGER live_persistence_trinity_no_update
        BEFORE UPDATE ON live_persistence_trinity
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_persistence_trinity_no_delete",
        """
        CREATE TRIGGER live_persistence_trinity_no_delete
        BEFORE DELETE ON live_persistence_trinity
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


def _trinity_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    subject_id = accepted.get("subject_id")
    if type(subject_id) is not str or subject_id == "":
        raise ObservationError("history_rewrite")
    layer = accepted.get("layer")
    if type(layer) is not str or layer not in _LAYERS:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        subject_id,
        layer,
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


def store_persistence_trinity(
    conn: sqlite3.Connection,
    *,
    subject_id: object,
    layer: object,
    stores_payload_bytes: object = False,
    becomes_owner: object = False,
    canonical_ownership: object = False,
    hosts_payload: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one trinity. The same subject and layer do not write again."""
    accepted = check_persistence_trinity(
        subject_id=subject_id,
        layer=layer,
        stores_payload_bytes=stores_payload_bytes,
        becomes_owner=becomes_owner,
        canonical_ownership=canonical_ownership,
        hosts_payload=hosts_payload,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _trinity_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
