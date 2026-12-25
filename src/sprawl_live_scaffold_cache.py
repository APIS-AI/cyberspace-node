"""Store one live scaffold cache after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A cache is written only after check_scaffold_cache accepts it.
This module does not copy those rules.
The check returns kind scaffold_cache, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the scaffold bind row.
The table is live_scaffold_cache.
This is not live_scaffold_bind.
This store does not call that store.
This store does not call the aperture store.
The bind row is not replaced.
A shard file may sit in the client cache.
The node does not store the weight.
artifact_pointer stays on the row and is the key.
It is a plain non-empty string.
It is not null.
A missing artifact_pointer is history_rewrite.
An empty pointer is history_rewrite.
A string subclass of that pointer is history_rewrite.
The pointer stays when the file is gone.
cached, dropped, and presented stay on the row and are the key.
cached and dropped are bools.
A missing one of those is history_rewrite.
A non-bool one of those is history_rewrite.
A planted pair that is both cached and dropped is history_rewrite.
presented is scaffold or neural.
A missing presented is history_rewrite.
A presented whose type is not str is history_rewrite.
A string subclass of that presented is history_rewrite.
A presented that is neither scaffold nor neural is history_rewrite.
A dropped file presents the scaffold.
A file that is not cached presents the scaffold.
A planted neural presentation on either of those is history_rewrite.
on_node and fetches stay on the row as false and are not the key.
A true one of those is history_rewrite.
A missing one still records as false.
Those two are not the key.
A different one of those for the same seven is history_rewrite.
Uniqueness is node_id, viewer_id, object_id, artifact_pointer, cached, dropped, and presented.
The same seven do not write again.
The check does not fetch.
This store does not fetch.
A missing kind still records as scaffold_cache.
A kind that is not that plain string is history_rewrite.
A string subclass of that kind is history_rewrite.
A stored bit whose type is not bool returns the result without a write.
stored true is history_rewrite.
A false closed flag still records the row and stays off it.
A true stores flag is history_rewrite.
A false stores flag still records the row and stays off it.
A non-bool joins that the check accepts still records, and joins stays false on the return.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not join.
It does not fetch.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_scaffold_cache import ObservationError, check_scaffold_cache

_TABLE = "live_scaffold_cache"
_KIND = "scaffold_cache"
_FLAGS = (
    "cached",
    "dropped",
)
_PRESENTED = (
    "scaffold",
    "neural",
)
_FALSE = (
    "on_node",
    "fetches",
)
_OFF = (
    "joins",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "stored",
    "stores",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
    "closed",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_scaffold_cache (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    viewer_id TEXT NOT NULL,
    object_id TEXT NOT NULL,
    artifact_pointer TEXT NOT NULL,
    cached INTEGER NOT NULL,
    dropped INTEGER NOT NULL,
    presented TEXT NOT NULL,
    on_node INTEGER NOT NULL,
    fetches INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_scaffold_cache (
    kind,
    node_id,
    viewer_id,
    object_id,
    artifact_pointer,
    cached,
    dropped,
    presented,
    on_node,
    fetches,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    viewer_id,
    object_id,
    artifact_pointer,
    cached,
    dropped,
    presented,
    on_node,
    fetches,
    accepted,
    readable
FROM live_scaffold_cache
WHERE node_id = ?
  AND viewer_id = ?
  AND object_id = ?
  AND artifact_pointer = ?
  AND cached = ?
  AND dropped = ?
  AND presented = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_scaffold_cache table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_scaffold_cache_no_update",
        """
        CREATE TRIGGER live_scaffold_cache_no_update
        BEFORE UPDATE ON live_scaffold_cache
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_scaffold_cache_no_delete",
        """
        CREATE TRIGGER live_scaffold_cache_no_delete
        BEFORE DELETE ON live_scaffold_cache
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


def _no_balance(accepted: dict[str, object]) -> None:
    for name in _OFF:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _row_kind(accepted: dict[str, object]) -> str:
    if "kind" not in accepted:
        return _KIND
    value = accepted["kind"]
    if type(value) is not str or value != _KIND:
        raise ObservationError("history_rewrite")
    return _KIND


def _bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 1
    value = accepted[field]
    if type(value) is not bool or value is not True:
        raise ObservationError("history_rewrite")
    return 1


def _false_bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 0
    value = accepted[field]
    if type(value) is not bool or value is not False:
        raise ObservationError("history_rewrite")
    return 0


def _plain(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _flag(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return 1 if value else 0


def _presented(accepted: dict[str, object]) -> str:
    if "presented" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["presented"]
    if type(value) is not str or value not in _PRESENTED:
        raise ObservationError("history_rewrite")
    return value


def _cache_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    viewer_id = _plain(accepted, "viewer_id")
    object_id = _plain(accepted, "object_id")
    pointer = _plain(accepted, "artifact_pointer")
    cached = _flag(accepted, "cached")
    dropped = _flag(accepted, "dropped")
    presented = _presented(accepted)
    if dropped and cached:
        raise ObservationError("history_rewrite")
    if (dropped or not cached) and presented != "scaffold":
        raise ObservationError("history_rewrite")
    flags = tuple(_false_bit(accepted, field) for field in _FALSE)
    return (
        kind,
        node_id,
        viewer_id,
        object_id,
        pointer,
        cached,
        dropped,
        presented,
        *flags,
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:8]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_scaffold_cache(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    viewer_id: object,
    object_id: object,
    artifact_pointer: object,
    cached: object,
    dropped: object,
    presented: object,
    on_node: object = False,
    fetches: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted cache. The same seven do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_scaffold_cache(
        node_id=node_id,
        viewer_id=viewer_id,
        object_id=object_id,
        artifact_pointer=artifact_pointer,
        cached=cached,
        dropped=dropped,
        presented=presented,
        on_node=on_node,
        fetches=fetches,
        joins=joins,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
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
