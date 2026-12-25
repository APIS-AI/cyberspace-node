"""Store one live benchmark after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
The check already occupies sprawl_live_benchmark.py, so this store is
sprawl_live_live_benchmark.py.
A benchmark is written only after check_live_benchmark accepts it.
This module does not copy those rules.
The row records the kind, the shard hash, the shared bit, and that the row is
readable.
The check returns the shard hash and the shared bit, so those stay on the row.
The shared bit is false.
The benchmark is not shared.
A hardware fingerprint stays off the row.
A sample count stays off the row.
A median stays off the row.
A p95 stays off the row.
A peak memory stays off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the shard hash.
The same hash does not write again.
A different fingerprint does not write again.
A different sample count does not write again.
A different median does not write again.
A different p95 does not write again.
A different peak memory does not write again.
A false shared bit does not change the row.
Those values are not the row.
A hash of only spaces is stored as given.
An empty hash is not a row.
A different hash is another row.
A different shared bit for that hash is history_rewrite and leaves the row.
A different readable bit for that hash is history_rewrite and leaves the row.
A kind that is not a live benchmark returns without a write.
A hash that is missing, not a string, or empty is history_rewrite.
A string subclass is not a string.
A shared bit that is missing, not a bool, or not false is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names a fingerprint, a sample count, a median, a p95, a peak
memory, a balance, or a SOL hold is history_rewrite when that value is not
false.
A missing fingerprint still records the row.
A missing sample count still records the row.
A missing median still records the row.
A missing p95 still records the row.
A missing peak memory still records the row.
A bad hash, a bad fingerprint, a bad sample count, a bad median, a bad p95, a
bad peak memory, a shared run, and a dishonest flag stay off the row.
A string subclass hash passes the check and is history_rewrite.
It is not a row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not load a shard.
It does not run an inference.
It does not store a fingerprint.
It does not store a sample count.
It does not store a median.
It does not store a p95.
It does not store a peak memory.
It does not store a private key.
The claim is readable.
The benchmark is not shared.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_live_benchmark import (
    ObservationError,
    check_live_benchmark,
)

_TABLE = "live_live_benchmark"
_KIND = "live_benchmark"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "hardware_fingerprint",
    "sample_count",
    "median_ms",
    "p95_ms",
    "peak_vram_mb",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_live_benchmark (
    kind TEXT NOT NULL,
    shard_hash TEXT NOT NULL,
    shared INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, shard_hash)
)
"""

_INSERT = """
INSERT INTO live_live_benchmark (
    kind, shard_hash, shared, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, shard_hash, shared, readable
FROM live_live_benchmark
WHERE kind = ? AND shard_hash = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_live_benchmark table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_live_benchmark_no_update",
        """
        CREATE TRIGGER live_live_benchmark_no_update
        BEFORE UPDATE ON live_live_benchmark
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_live_benchmark_no_delete",
        """
        CREATE TRIGGER live_live_benchmark_no_delete
        BEFORE DELETE ON live_live_benchmark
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


def _false_bit(accepted: dict[str, object], name: str) -> bool:
    value = _bool_bit(accepted, name)
    if value is not False:
        raise ObservationError("history_rewrite")
    return value


def _text(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _benchmark_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    shard_hash = _text(accepted.get("shard_hash"))
    _false_bit(accepted, "shared")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        shard_hash,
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


def store_live_benchmark(
    conn: sqlite3.Connection,
    *,
    shard_hash: object,
    hardware_fingerprint: object,
    sample_count: object,
    median_ms: object,
    p95_ms: object,
    peak_vram_mb: object,
    shared: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one live benchmark. The same hash does not write again."""
    accepted = check_live_benchmark(
        shard_hash=shard_hash,
        hardware_fingerprint=hardware_fingerprint,
        sample_count=sample_count,
        median_ms=median_ms,
        p95_ms=p95_ms,
        peak_vram_mb=peak_vram_mb,
        shared=shared,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _benchmark_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
