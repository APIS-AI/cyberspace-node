"""Store one live benchmark cache after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A cache is written only after check_benchmark_cache accepts it.
This module does not copy those rules.
The row records the kind, the shard hash, the private bit, the shared bit, and
that the row is readable.
The check returns the shard hash, the private bit, and the shared bit, so
those stay on the row.
The private bit is true.
The cache is private.
The shared bit is false.
The cache is not shared.
A hardware fingerprint stays off the row.
A hash-changed bit stays off the row.
A hardware-changed bit stays off the row.
A rebenchmark bit stays off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the shard hash.
The same hash does not write again.
A different fingerprint does not write again.
A hash change does not write again.
A hardware change does not write again.
A rebenchmark does not write again.
A false change bit does not change the row.
Those values are not the row.
A hash of only spaces is stored as given.
An empty hash is not a row.
A different hash is another row.
A different private bit for that hash is history_rewrite and leaves the row.
A different shared bit for that hash is history_rewrite and leaves the row.
A different readable bit for that hash is history_rewrite and leaves the row.
A kind that is not a benchmark cache returns without a write.
A hash that is missing, not a string, or empty is history_rewrite.
A string subclass is not a string.
A private bit that is missing, not a bool, or not true is history_rewrite.
A shared bit that is missing, not a bool, or not false is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names a fingerprint, a hash change, a hardware change, a
rebenchmark, a balance, or a SOL hold is history_rewrite when that value is
not false.
A missing fingerprint still records the row.
A missing hash change still records the row.
A missing hardware change still records the row.
A missing rebenchmark still records the row.
A bad hash, a bad fingerprint, a shared cache, a stale cache, a needless
benchmark, and a dishonest flag stay off the row.
A string subclass hash passes the check and is history_rewrite.
It is not a row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not share a measurement.
It does not read another client's cache.
It does not run an inference.
It does not store a fingerprint.
It does not store a hash change.
It does not store a hardware change.
It does not store a rebenchmark.
It does not store a private key.
The claim is readable.
The cache is private.
The cache is not shared.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_benchmark_cache import (
    ObservationError,
    check_benchmark_cache,
)

_TABLE = "live_benchmark_cache"
_KIND = "benchmark_cache"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "hardware_fingerprint",
    "hash_changed",
    "hardware_changed",
    "rebenchmark",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_benchmark_cache (
    kind TEXT NOT NULL,
    shard_hash TEXT NOT NULL,
    private INTEGER NOT NULL,
    shared INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, shard_hash)
)
"""

_INSERT = """
INSERT INTO live_benchmark_cache (
    kind, shard_hash, private, shared, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, shard_hash, private, shared, readable
FROM live_benchmark_cache
WHERE kind = ? AND shard_hash = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_benchmark_cache table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_benchmark_cache_no_update",
        """
        CREATE TRIGGER live_benchmark_cache_no_update
        BEFORE UPDATE ON live_benchmark_cache
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_benchmark_cache_no_delete",
        """
        CREATE TRIGGER live_benchmark_cache_no_delete
        BEFORE DELETE ON live_benchmark_cache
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


def _false_bit(accepted: dict[str, object], name: str) -> bool:
    value = _bool_bit(accepted, name)
    if value is not False:
        raise ObservationError("history_rewrite")
    return value


def _text(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _cache_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    shard_hash = _text(accepted.get("shard_hash"))
    _true_bit(accepted, "private")
    _false_bit(accepted, "shared")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        shard_hash,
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


def store_benchmark_cache(
    conn: sqlite3.Connection,
    *,
    shard_hash: object,
    hardware_fingerprint: object,
    private: object = True,
    shared: object = False,
    hash_changed: object = False,
    hardware_changed: object = False,
    rebenchmark: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one benchmark cache. The same hash does not write again."""
    accepted = check_benchmark_cache(
        shard_hash=shard_hash,
        hardware_fingerprint=hardware_fingerprint,
        private=private,
        shared=shared,
        hash_changed=hash_changed,
        hardware_changed=hardware_changed,
        rebenchmark=rebenchmark,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _cache_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
