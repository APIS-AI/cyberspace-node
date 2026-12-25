"""Store one live scaffold stage after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A stage is written only after check_scaffold_stage accepts it.
This module does not copy those rules.
The check returns kind scaffold_stage, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the scaffold cache row.
The table is live_scaffold_stage.
This is not live_scaffold_cache.
This store does not call that store.
This store does not call the bind store.
The cache row is not replaced.
The node end is state.
The scaffold and the neural viewport stay on the client.
step stays on the row and is the key.
It is node, scaffold, viewport, or page.
A missing step is history_rewrite.
A step whose type is not str is history_rewrite.
A string subclass of that step is history_rewrite.
A step outside those four is history_rewrite.
viewer_id stays on the row and is the key.
composites stays on the row.
It is true only when step is page, and false for the other three.
A missing composites is history_rewrite.
A non-bool composites is history_rewrite.
A planted true composites on a step that is not page is history_rewrite.
A planted false composites on page is history_rewrite.
composites is not its own key apart from step.
returns_frame, returns_mask, writes_position, measured, and runs stay on the row as false and are not the key.
A true one of those is history_rewrite.
A missing one still records as false.
A claimed delta size stays off the row.
A planted delta_bytes is history_rewrite.
Those five flags are not the key.
A different one of those for the same three is history_rewrite.
Uniqueness is node_id, viewer_id, and step.
The same three do not write again.
The check does not run the pipeline.
This store does not run the pipeline.
A missing kind still records as scaffold_stage.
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
It does not run the pipeline.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_scaffold_stage import ObservationError, check_scaffold_stage

_TABLE = "live_scaffold_stage"
_KIND = "scaffold_stage"
_STEPS = (
    "node",
    "scaffold",
    "viewport",
    "page",
)
_FALSE = (
    "returns_frame",
    "returns_mask",
    "writes_position",
    "measured",
    "runs",
)
_OFF_CARD = (
    "delta_bytes",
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
CREATE TABLE IF NOT EXISTS live_scaffold_stage (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    viewer_id TEXT NOT NULL,
    step TEXT NOT NULL,
    composites INTEGER NOT NULL,
    returns_frame INTEGER NOT NULL,
    returns_mask INTEGER NOT NULL,
    writes_position INTEGER NOT NULL,
    measured INTEGER NOT NULL,
    runs INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_scaffold_stage (
    kind,
    node_id,
    viewer_id,
    step,
    composites,
    returns_frame,
    returns_mask,
    writes_position,
    measured,
    runs,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    viewer_id,
    step,
    composites,
    returns_frame,
    returns_mask,
    writes_position,
    measured,
    runs,
    accepted,
    readable
FROM live_scaffold_stage
WHERE node_id = ?
  AND viewer_id = ?
  AND step = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_scaffold_stage table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_scaffold_stage_no_update",
        """
        CREATE TRIGGER live_scaffold_stage_no_update
        BEFORE UPDATE ON live_scaffold_stage
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_scaffold_stage_no_delete",
        """
        CREATE TRIGGER live_scaffold_stage_no_delete
        BEFORE DELETE ON live_scaffold_stage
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


def _step(accepted: dict[str, object]) -> str:
    if "step" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["step"]
    if type(value) is not str or value not in _STEPS:
        raise ObservationError("history_rewrite")
    return value


def _composites(accepted: dict[str, object], step: str) -> int:
    if "composites" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["composites"]
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    if step == "page":
        if value is not True:
            raise ObservationError("history_rewrite")
        return 1
    if value is True:
        raise ObservationError("history_rewrite")
    return 0


def _stage_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    viewer_id = _plain(accepted, "viewer_id")
    step = _step(accepted)
    composites = _composites(accepted, step)
    _off_card(accepted)
    flags = tuple(_false_bit(accepted, field) for field in _FALSE)
    return (
        kind,
        node_id,
        viewer_id,
        step,
        composites,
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
    return conn.execute(_READ, key[1:4]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_scaffold_stage(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    viewer_id: object,
    step: object,
    returns_frame: object = False,
    returns_mask: object = False,
    writes_position: object = False,
    composites: object = False,
    delta_bytes: object = None,
    runs: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted stage. The same three do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_scaffold_stage(
        node_id=node_id,
        viewer_id=viewer_id,
        step=step,
        returns_frame=returns_frame,
        returns_mask=returns_mask,
        writes_position=writes_position,
        composites=composites,
        delta_bytes=delta_bytes,
        runs=runs,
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
    key = _stage_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
