"""Store one live scaffold bind after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A bind is written only after check_scaffold_bind accepts it.
This module does not copy those rules.
The check returns kind scaffold_bind, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the scaffold aperture row.
The table is live_scaffold_bind.
This is not live_scaffold_aperture.
This store does not call that store.
This store does not call the object store.
The aperture row is not replaced.
The pointer names that object and no other.
other_object_id stays on the row and is the key.
It differs from object_id.
A planted other that is the same object is history_rewrite.
bound_object_id stays on the row and is the key.
It stays equal to object_id.
A different bound id is history_rewrite.
artifact_pointer is a plain non-empty string.
It is the key.
It is not null.
A missing artifact_pointer is history_rewrite.
An empty pointer is history_rewrite.
A string subclass of that pointer is history_rewrite.
bleeds, emote_kv, loads_on_node, fetches, and stalls stay on the row as false and are not the key.
A true one of those is history_rewrite.
A missing one still records as false.
A checkpoint stays off the row.
A byte size and a swap time stay off the row.
A planted one of those is history_rewrite.
Those five flags are not the key.
A different one of those for the same five is history_rewrite.
Uniqueness is node_id, object_id, other_object_id, bound_object_id, and artifact_pointer.
The same five do not write again.
The check does not fetch.
This store does not fetch.
The check does not stall.
This store does not stall.
A missing kind still records as scaffold_bind.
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
It does not stall.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_scaffold_bind import ObservationError, check_scaffold_bind

_TABLE = "live_scaffold_bind"
_KIND = "scaffold_bind"
_FALSE = (
    "bleeds",
    "emote_kv",
    "loads_on_node",
    "fetches",
    "stalls",
)
_OFF_CARD = (
    "checkpoint",
    "size",
    "swap_ms",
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
CREATE TABLE IF NOT EXISTS live_scaffold_bind (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    object_id TEXT NOT NULL,
    other_object_id TEXT NOT NULL,
    bound_object_id TEXT NOT NULL,
    artifact_pointer TEXT NOT NULL,
    bleeds INTEGER NOT NULL,
    emote_kv INTEGER NOT NULL,
    loads_on_node INTEGER NOT NULL,
    fetches INTEGER NOT NULL,
    stalls INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_scaffold_bind (
    kind,
    node_id,
    object_id,
    other_object_id,
    bound_object_id,
    artifact_pointer,
    bleeds,
    emote_kv,
    loads_on_node,
    fetches,
    stalls,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    object_id,
    other_object_id,
    bound_object_id,
    artifact_pointer,
    bleeds,
    emote_kv,
    loads_on_node,
    fetches,
    stalls,
    accepted,
    readable
FROM live_scaffold_bind
WHERE node_id = ?
  AND object_id = ?
  AND other_object_id = ?
  AND bound_object_id = ?
  AND artifact_pointer = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_scaffold_bind table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_scaffold_bind_no_update",
        """
        CREATE TRIGGER live_scaffold_bind_no_update
        BEFORE UPDATE ON live_scaffold_bind
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_scaffold_bind_no_delete",
        """
        CREATE TRIGGER live_scaffold_bind_no_delete
        BEFORE DELETE ON live_scaffold_bind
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


def _off_card(accepted: dict[str, object]) -> None:
    for name in _OFF_CARD:
        if name in accepted and accepted[name] is not None:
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


def _bind_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    object_id = _plain(accepted, "object_id")
    other = _plain(accepted, "other_object_id")
    bound = _plain(accepted, "bound_object_id")
    pointer = _plain(accepted, "artifact_pointer")
    if other == object_id:
        raise ObservationError("history_rewrite")
    if bound != object_id:
        raise ObservationError("history_rewrite")
    _off_card(accepted)
    flags = tuple(_false_bit(accepted, field) for field in _FALSE)
    return (
        kind,
        node_id,
        object_id,
        other,
        bound,
        pointer,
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
    return conn.execute(_READ, key[1:6]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_scaffold_bind(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    object_id: object,
    other_object_id: object,
    artifact_pointer: object,
    bound_object_id: object,
    bleeds: object = False,
    emote_kv: object = False,
    checkpoint: object = None,
    loads_on_node: object = False,
    size: object = None,
    swap_ms: object = None,
    fetches: object = False,
    stalls: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted bind. The same five do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_scaffold_bind(
        node_id=node_id,
        object_id=object_id,
        other_object_id=other_object_id,
        artifact_pointer=artifact_pointer,
        bound_object_id=bound_object_id,
        bleeds=bleeds,
        emote_kv=emote_kv,
        checkpoint=checkpoint,
        loads_on_node=loads_on_node,
        size=size,
        swap_ms=swap_ms,
        fetches=fetches,
        stalls=stalls,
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
    key = _bind_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
