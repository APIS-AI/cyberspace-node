"""Store one live static inspection after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A static inspection is written only after check_static_inspection accepts it.
This module does not copy those rules.
The row records the kind, the shard hash, the from-weights bit, and that the
row is readable.
The check returns the shard hash and the from-weights bit, so those stay on
the row.
The from-weights bit is true.
The count comes from the weights.
A parameter count stays off the row.
A file size stays off the row.
A quantization stays off the row.
A fingerprint stays off the row.
A skeleton source stays off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the shard hash.
The same hash does not write again.
A different count does not write again.
A different size does not write again.
A different quantization does not write again.
A different fingerprint does not write again.
A false skeleton bit does not change the row.
Those values are not the row.
A hash of only spaces is stored as given.
An empty hash is not a row.
A different hash is another row.
A different from-weights bit for that hash is history_rewrite and leaves the
row.
A different readable bit for that hash is history_rewrite and leaves the row.
A kind that is not a static inspection returns without a write.
A hash that is missing, not a string, or empty is history_rewrite.
A string subclass is not a string.
A from-weights bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names a count, a size, a quantization, a fingerprint, a skeleton
source, a balance, or a SOL hold is history_rewrite when that value is not
false.
A missing count still records the row.
A missing size still records the row.
A missing quantization still records the row.
A missing fingerprint still records the row.
A missing skeleton bit still records the row.
A bad hash, a bad fingerprint, a bad count, a bad size, a bad quantization, a
count that is not from the weights, a skeleton source, and a dishonest flag
stay off the row.
A string subclass hash passes the check and is history_rewrite.
It is not a row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not open a weights file.
It does not store a count.
It does not store a file size.
It does not store a quantization.
It does not store a fingerprint.
It does not store a private key.
The claim is readable.
The count comes from the weights.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_static_inspection import (
    ObservationError,
    check_static_inspection,
)

_TABLE = "live_static_inspection"
_KIND = "static_inspection"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "parameter_count",
    "file_bytes",
    "quantization",
    "architecture_fingerprint",
    "from_skeleton",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_static_inspection (
    kind TEXT NOT NULL,
    shard_hash TEXT NOT NULL,
    from_weights INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, shard_hash)
)
"""

_INSERT = """
INSERT INTO live_static_inspection (
    kind, shard_hash, from_weights, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, shard_hash, from_weights, readable
FROM live_static_inspection
WHERE kind = ? AND shard_hash = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_static_inspection table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_static_inspection_no_update",
        """
        CREATE TRIGGER live_static_inspection_no_update
        BEFORE UPDATE ON live_static_inspection
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_static_inspection_no_delete",
        """
        CREATE TRIGGER live_static_inspection_no_delete
        BEFORE DELETE ON live_static_inspection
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


def _true_bit(accepted: dict[str, object], name: str) -> bool:
    value = _bool_bit(accepted, name)
    if value is not True:
        raise ObservationError("history_rewrite")
    return value


def _text(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _inspection_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    shard_hash = _text(accepted.get("shard_hash"))
    _true_bit(accepted, "from_weights")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        shard_hash,
        1,
        1,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(
        _READ,
        (key[0], key[1]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_static_inspection(
    conn: sqlite3.Connection,
    *,
    shard_hash: object,
    parameter_count: object,
    file_bytes: object,
    quantization: object,
    architecture_fingerprint: object,
    from_weights: object = True,
    from_skeleton: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one static inspection. The same hash does not write again."""
    accepted = check_static_inspection(
        shard_hash=shard_hash,
        parameter_count=parameter_count,
        file_bytes=file_bytes,
        quantization=quantization,
        architecture_fingerprint=architecture_fingerprint,
        from_weights=from_weights,
        from_skeleton=from_skeleton,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _inspection_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
