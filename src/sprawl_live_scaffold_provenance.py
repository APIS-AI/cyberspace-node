"""Store one live scaffold provenance after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A provenance is written only after check_scaffold_provenance accepts it.
This module does not copy those rules.
The check returns kind scaffold_provenance, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the scaffold ghost row.
The table is live_scaffold_provenance.
This is not live_scaffold_ghost.
This store does not call that store.
This store does not call the overlay store.
The ghost row is not replaced.
The pointer the object already carries is the provenance.
artifact_pointer stays on the row.
It may be null.
A missing artifact_pointer is history_rewrite.
An empty pointer is history_rewrite.
A string subclass of that pointer is history_rewrite.
A mint, a wrap, and a bridge credit stay off this row as a claim.
names_mint, opens_wrap, and bridge_credit stay on the row as false and are not the key.
A true one of those is history_rewrite.
A missing one still records as false.
fetches stays on the row as false and is not the key.
A true fetches is history_rewrite.
A missing fetches still records as false.
completes_wrap stays on the row as false and is not the key.
A true completes_wrap is history_rewrite.
A missing completes_wrap still records as false.
Those five are not the key.
A different one of those for the same three is history_rewrite.
Uniqueness is node_id, object_id, and artifact_pointer.
The same three do not write again.
The check does not fetch the shard.
This store does not fetch the shard.
The check does not complete a wrap.
This store does not complete a wrap.
A missing kind still records as scaffold_provenance.
A kind that is not that plain string is history_rewrite.
A string subclass of that kind is history_rewrite.
A stored bit whose type is not bool returns the result without a write.
stored true is history_rewrite.
A false closed flag still records the row and stays off it.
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

from sprawl_scaffold_provenance import ObservationError, check_scaffold_provenance

_TABLE = "live_scaffold_provenance"
_KIND = "scaffold_provenance"
_FALSE = (
    "names_mint",
    "opens_wrap",
    "bridge_credit",
    "fetches",
    "completes_wrap",
)
_OFF = (
    "joins",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "stored",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
    "closed",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_scaffold_provenance (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    object_id TEXT NOT NULL,
    artifact_pointer TEXT,
    names_mint INTEGER NOT NULL,
    opens_wrap INTEGER NOT NULL,
    bridge_credit INTEGER NOT NULL,
    fetches INTEGER NOT NULL,
    completes_wrap INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_scaffold_provenance (
    kind,
    node_id,
    object_id,
    artifact_pointer,
    names_mint,
    opens_wrap,
    bridge_credit,
    fetches,
    completes_wrap,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    object_id,
    artifact_pointer,
    names_mint,
    opens_wrap,
    bridge_credit,
    fetches,
    completes_wrap,
    accepted,
    readable
FROM live_scaffold_provenance
WHERE node_id = ?
  AND object_id = ?
  AND artifact_pointer IS ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_scaffold_provenance table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_scaffold_provenance_no_update",
        """
        CREATE TRIGGER live_scaffold_provenance_no_update
        BEFORE UPDATE ON live_scaffold_provenance
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_scaffold_provenance_no_delete",
        """
        CREATE TRIGGER live_scaffold_provenance_no_delete
        BEFORE DELETE ON live_scaffold_provenance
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


def _pointer(accepted: dict[str, object]) -> str | None:
    if "artifact_pointer" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["artifact_pointer"]
    if value is None:
        return None
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _provenance_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    object_id = _plain(accepted, "object_id")
    pointer = _pointer(accepted)
    flags = tuple(_false_bit(accepted, field) for field in _FALSE)
    return (
        kind,
        node_id,
        object_id,
        pointer,
        flags[0],
        flags[1],
        flags[2],
        flags[3],
        flags[4],
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:4]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_scaffold_provenance(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    object_id: object,
    artifact_pointer: object = None,
    names_mint: object = False,
    opens_wrap: object = False,
    bridge_credit: object = False,
    fetches: object = False,
    completes_wrap: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted pointer. The same three do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_scaffold_provenance(
        node_id=node_id,
        object_id=object_id,
        artifact_pointer=artifact_pointer,
        names_mint=names_mint,
        opens_wrap=opens_wrap,
        bridge_credit=bridge_credit,
        fetches=fetches,
        completes_wrap=completes_wrap,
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
    key = _provenance_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
