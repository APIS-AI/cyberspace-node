"""Store one live scaffold flow after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A flow is written only after check_scaffold_flow accepts it.
This module does not copy those rules.
The check returns kind scaffold_flow, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the scaffold layout row.
The table is live_scaffold_flow.
This is not live_scaffold_layout.
This store does not call that store.
This store does not call the label store.
The layout row is not replaced.
Optical flow is a client fill.
It is not the stored position.
A fill that continues a step the node rejected is refused.
A frame rate is unmeasured.
The check does not fill and it does not draw.
viewer_id stays on the row and is the key.
A missing viewer_id is history_rewrite.
An empty viewer_id is history_rewrite.
A string subclass of that viewer_id is history_rewrite.
from_frame and to_frame stay on the row and are the key.
A missing one of those is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
The same frame on both is history_rewrite.
fills stays on the row and is the key.
It may be true or false.
A missing fills is history_rewrite.
A fills whose type is not bool is history_rewrite.
rejected stays on the row and is the key.
It may be true or false.
A missing rejected is history_rewrite.
A rejected whose type is not bool is history_rewrite.
fills true and rejected true is history_rewrite.
A fill that is not rejected is another row.
A rejected step that is not filled is another row.
replaces_position, stores_fill, measured, and draws stay on the row as false and are not the key.
A true one of those is history_rewrite.
A missing one still records as false.
Those four flags are not the key.
A different one of those for the same six is history_rewrite.
rate_from and rate_to stay off the row.
A planted one of those is history_rewrite.
A null one of those still records the row and stays off it.
Uniqueness is node_id, viewer_id, from_frame, to_frame, fills, and rejected.
The same six do not write again.
This store does not fill and it does not draw.
A missing kind still records as scaffold_flow.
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
It does not fill.
It does not draw.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_scaffold_flow import ObservationError, check_scaffold_flow

_TABLE = "live_scaffold_flow"
_KIND = "scaffold_flow"
_FALSE = (
    "replaces_position",
    "stores_fill",
    "measured",
    "draws",
)
_OFF_RATE = (
    "rate_from",
    "rate_to",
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
CREATE TABLE IF NOT EXISTS live_scaffold_flow (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    viewer_id TEXT NOT NULL,
    from_frame TEXT NOT NULL,
    to_frame TEXT NOT NULL,
    fills INTEGER NOT NULL,
    rejected INTEGER NOT NULL,
    replaces_position INTEGER NOT NULL,
    stores_fill INTEGER NOT NULL,
    measured INTEGER NOT NULL,
    draws INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_scaffold_flow (
    kind,
    node_id,
    viewer_id,
    from_frame,
    to_frame,
    fills,
    rejected,
    replaces_position,
    stores_fill,
    measured,
    draws,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    viewer_id,
    from_frame,
    to_frame,
    fills,
    rejected,
    replaces_position,
    stores_fill,
    measured,
    draws,
    accepted,
    readable
FROM live_scaffold_flow
WHERE node_id = ?
  AND viewer_id = ?
  AND from_frame = ?
  AND to_frame = ?
  AND fills = ?
  AND rejected = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_scaffold_flow table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_scaffold_flow_no_update",
        """
        CREATE TRIGGER live_scaffold_flow_no_update
        BEFORE UPDATE ON live_scaffold_flow
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_scaffold_flow_no_delete",
        """
        CREATE TRIGGER live_scaffold_flow_no_delete
        BEFORE DELETE ON live_scaffold_flow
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


def _off_rate(accepted: dict[str, object]) -> None:
    for name in _OFF_RATE:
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


def _bool_key(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    if value:
        return 1
    return 0


def _plain(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _flow_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    viewer_id = _plain(accepted, "viewer_id")
    from_frame = _plain(accepted, "from_frame")
    to_frame = _plain(accepted, "to_frame")
    if from_frame == to_frame:
        raise ObservationError("history_rewrite")
    fills = _bool_key(accepted, "fills")
    rejected = _bool_key(accepted, "rejected")
    if fills and rejected:
        raise ObservationError("history_rewrite")
    _off_rate(accepted)
    flags = tuple(_false_bit(accepted, field) for field in _FALSE)
    return (
        kind,
        node_id,
        viewer_id,
        from_frame,
        to_frame,
        fills,
        rejected,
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
    return conn.execute(_READ, key[1:7]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_scaffold_flow(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    viewer_id: object,
    from_frame: object,
    to_frame: object,
    fills: object,
    rejected: object = False,
    replaces_position: object = False,
    stores_fill: object = False,
    rate_from: object = None,
    rate_to: object = None,
    draws: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted fill. The same six do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_scaffold_flow(
        node_id=node_id,
        viewer_id=viewer_id,
        from_frame=from_frame,
        to_frame=to_frame,
        fills=fills,
        rejected=rejected,
        replaces_position=replaces_position,
        stores_fill=stores_fill,
        rate_from=rate_from,
        rate_to=rate_to,
        draws=draws,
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
    key = _flow_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
