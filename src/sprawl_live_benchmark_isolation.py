"""Store one live benchmark isolation after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An isolation is written only after check_benchmark_isolation accepts it.
This module does not copy those rules.
The row records the kind, the shard hash, the sandboxed bit, the shared
bit, and that the row is readable.
The check returns the shard hash, the sandboxed bit, and the shared bit,
so those stay on the row.
The sandboxed bit is true.
A benchmark runs in the sandbox.
The shared bit is false.
A benchmark is not shared.
A renders-shards bit stays off the row.
An untrusted bit stays off the row.
A shares-results bit stays off the row.
A signed-share bit stays off the row.
A measurement-required bit stays off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the shard hash.
The same hash does not write again.
A different renders-shards bit does not write again.
A different measurement-required bit does not write again.
Those values are not the row.
A shard hash of only spaces is stored as given.
An empty shard hash is not a row.
A different shard hash is another row.
A case-different shard hash is another row.
A different sandboxed bit for that hash is history_rewrite and leaves the
row.
A different shared bit for that hash is history_rewrite and leaves the row.
A different readable bit for that hash is history_rewrite and leaves the row.
A kind that is not a benchmark isolation returns without a write.
A shard hash that is missing, not a string, or empty is history_rewrite.
A string subclass is not a string.
A sandboxed bit that is missing, not a bool, or not true is history_rewrite.
A shared bit that is missing, not a bool, or not false is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names a renders-shards bit, an untrusted bit, a
shares-results bit, a signed-share bit, a measurement-required bit, a
balance, or a SOL hold is history_rewrite when that value is not false.
A missing renders-shards bit still records the row.
A missing untrusted bit still records the row.
A missing shares-results bit still records the row.
A missing signed-share bit still records the row.
A missing measurement-required bit still records the row.
A bad hash, an unsandboxed benchmark, a trusted executable, a shared
benchmark, signing enabled, a skipped measurement, a text client that
measures, and a dishonest flag stay off the row.
A string subclass shard hash passes the check and is history_rewrite.
It is not a row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not run a shard.
It does not share a benchmark.
It does not sign a benchmark.
It does not store a renders-shards bit.
It does not store a measurement-required bit.
It does not store a private key.
The claim is readable.
A benchmark runs in the sandbox.
A benchmark is not shared.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_benchmark_isolation import (
    ObservationError,
    check_benchmark_isolation,
)

_TABLE = "live_benchmark_isolation"
_KIND = "benchmark_isolation"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "renders_shards",
    "untrusted",
    "shares_results",
    "signed_share",
    "measurement_required",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_benchmark_isolation (
    kind TEXT NOT NULL,
    shard_hash TEXT NOT NULL,
    sandboxed INTEGER NOT NULL,
    shared INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, shard_hash)
)
"""

_INSERT = """
INSERT INTO live_benchmark_isolation (
    kind, shard_hash, sandboxed, shared, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, shard_hash, sandboxed, shared, readable
FROM live_benchmark_isolation
WHERE kind = ? AND shard_hash = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_benchmark_isolation table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_benchmark_isolation_no_update",
        """
        CREATE TRIGGER live_benchmark_isolation_no_update
        BEFORE UPDATE ON live_benchmark_isolation
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_benchmark_isolation_no_delete",
        """
        CREATE TRIGGER live_benchmark_isolation_no_delete
        BEFORE DELETE ON live_benchmark_isolation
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


def _isolation_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    shard_hash = _text(accepted.get("shard_hash"))
    _true_bit(accepted, "sandboxed")
    shared = _bool_bit(accepted, "shared")
    if shared is not False:
        raise ObservationError("history_rewrite")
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


def store_benchmark_isolation(
    conn: sqlite3.Connection,
    *,
    shard_hash: object,
    renders_shards: object,
    sandboxed: object = True,
    untrusted: object = True,
    shares_results: object = False,
    signed_share: object = False,
    measurement_required: object = True,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one benchmark isolation. The same hash does not write again."""
    accepted = check_benchmark_isolation(
        shard_hash=shard_hash,
        renders_shards=renders_shards,
        sandboxed=sandboxed,
        untrusted=untrusted,
        shares_results=shares_results,
        signed_share=signed_share,
        measurement_required=measurement_required,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _isolation_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
