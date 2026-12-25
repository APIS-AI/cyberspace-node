"""Store one live scaffold swap after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A swap is written only after check_scaffold_swap accepts it.
This module does not copy those rules.
The check returns kind scaffold_swap, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the scaffold carrier row.
The table is live_scaffold_swap.
This is not live_scaffold_carrier.
This store does not call that store.
This store does not call the portal store.
The carrier row is not replaced.
A wireframe desk, the neural viewport, and a later model all read one scaffold.
viewport is wireframe, neural, or later.
A viewport that is not one of those is history_rewrite.
scaffold_source stays on the row as true and is not the key.
A false scaffold_source is history_rewrite.
A missing scaffold_source still records as true.
writes_node stays on the row as false and is not the key.
A true writes_node is history_rewrite.
A missing writes_node still records as false.
changes_protocol stays on the row as false and is not the key.
A true changes_protocol is history_rewrite.
A missing changes_protocol still records as false.
Those three are not the key.
A different one of those for the same three is history_rewrite.
Uniqueness is node_id, viewer_id, and viewport.
The same three do not write again.
The check does not swap.
This store does not swap.
A missing kind still records as scaffold_swap.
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
It does not swap.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_scaffold_swap import ObservationError, check_scaffold_swap

_TABLE = "live_scaffold_swap"
_KIND = "scaffold_swap"
_VIEWPORTS = frozenset({"wireframe", "neural", "later"})
_FALSE = (
    "writes_node",
    "changes_protocol",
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
    "swaps",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_scaffold_swap (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    viewer_id TEXT NOT NULL,
    viewport TEXT NOT NULL,
    scaffold_source INTEGER NOT NULL,
    writes_node INTEGER NOT NULL,
    changes_protocol INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_scaffold_swap (
    kind,
    node_id,
    viewer_id,
    viewport,
    scaffold_source,
    writes_node,
    changes_protocol,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    viewer_id,
    viewport,
    scaffold_source,
    writes_node,
    changes_protocol,
    accepted,
    readable
FROM live_scaffold_swap
WHERE node_id = ?
  AND viewer_id = ?
  AND viewport = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_scaffold_swap table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_scaffold_swap_no_update",
        """
        CREATE TRIGGER live_scaffold_swap_no_update
        BEFORE UPDATE ON live_scaffold_swap
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_scaffold_swap_no_delete",
        """
        CREATE TRIGGER live_scaffold_swap_no_delete
        BEFORE DELETE ON live_scaffold_swap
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


def _viewport(accepted: dict[str, object]) -> str:
    value = _plain(accepted, "viewport")
    if value not in _VIEWPORTS:
        raise ObservationError("history_rewrite")
    return value


def _swap_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    viewer_id = _plain(accepted, "viewer_id")
    viewport = _viewport(accepted)
    flags = tuple(_false_bit(accepted, field) for field in _FALSE)
    return (
        kind,
        node_id,
        viewer_id,
        viewport,
        _bit(accepted, "scaffold_source"),
        flags[0],
        flags[1],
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


def store_scaffold_swap(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    viewer_id: object,
    viewport: object,
    scaffold_source: object = True,
    writes_node: object = False,
    changes_protocol: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted swap. The same three do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_scaffold_swap(
        node_id=node_id,
        viewer_id=viewer_id,
        viewport=viewport,
        scaffold_source=scaffold_source,
        writes_node=writes_node,
        changes_protocol=changes_protocol,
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
    key = _swap_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
