"""Store one live scaffold frame after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A frame is written only after check_scaffold_frame accepts it.
This module does not copy those rules.
The check returns kind scaffold_frame, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the scaffold handoff row.
The table is live_scaffold_frame.
This is not live_scaffold_handoff.
This store does not call that store.
This store does not call the pose store.
The handoff row is not replaced.
A late, missing, or wrong neural frame presents the scaffold.
A shown neural frame may present the neural frame or the scaffold.
presented is scaffold or neural.
When neural is not shown, presented is scaffold.
A presented neural frame for a late, missing, or wrong neural frame is
history_rewrite.
The HUD follows the frame actually shown.
hud_follows is the plain string shown.
A different hud_follows is history_rewrite.
The page composites.
composites stays on the row as true and is not the key.
A false composites is history_rewrite.
A missing composites still records as true.
Painting a rejected step stays on the row as false.
Drawing stays on the row as false.
A true one of those is history_rewrite.
A missing one still records as false.
composites, paints_rejected, and draws are not the key.
A different one of those for the same five is history_rewrite.
Uniqueness is node_id, viewer_id, neural, presented, and hud_follows.
The same five do not write again.
neural is shown, late, missing, or wrong.
presented is scaffold or neural.
A missing kind still records as scaffold_frame.
A kind that is not that plain string is history_rewrite.
A string subclass of that kind is history_rewrite.
A stored bit whose type is not bool returns the result without a write.
stored true is history_rewrite.
A false closed flag still records the row and stays off it.
A non-bool joins that the check accepts still records, and joins stays false
on the return.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not join.
It does not draw.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_scaffold_frame import ObservationError, check_scaffold_frame

_TABLE = "live_scaffold_frame"
_KIND = "scaffold_frame"
_NEURAL = frozenset({"shown", "late", "missing", "wrong"})
_PRESENTED = frozenset({"scaffold", "neural"})
_FIXED = (
    "paints_rejected",
    "draws",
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
CREATE TABLE IF NOT EXISTS live_scaffold_frame (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    viewer_id TEXT NOT NULL,
    neural TEXT NOT NULL,
    presented TEXT NOT NULL,
    hud_follows TEXT NOT NULL,
    composites INTEGER NOT NULL,
    paints_rejected INTEGER NOT NULL,
    draws INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_scaffold_frame (
    kind,
    node_id,
    viewer_id,
    neural,
    presented,
    hud_follows,
    composites,
    paints_rejected,
    draws,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    viewer_id,
    neural,
    presented,
    hud_follows,
    composites,
    paints_rejected,
    draws,
    accepted,
    readable
FROM live_scaffold_frame
WHERE node_id = ?
  AND viewer_id = ?
  AND neural = ?
  AND presented = ?
  AND hud_follows = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_scaffold_frame table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_scaffold_frame_no_update",
        """
        CREATE TRIGGER live_scaffold_frame_no_update
        BEFORE UPDATE ON live_scaffold_frame
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_scaffold_frame_no_delete",
        """
        CREATE TRIGGER live_scaffold_frame_no_delete
        BEFORE DELETE ON live_scaffold_frame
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


def _member(accepted: dict[str, object], field: str, allowed: frozenset[str]) -> str:
    value = _plain(accepted, field)
    if value not in allowed:
        raise ObservationError("history_rewrite")
    return value


def _hud(accepted: dict[str, object]) -> str:
    value = _plain(accepted, "hud_follows")
    if value != "shown":
        raise ObservationError("history_rewrite")
    return "shown"


def _frame_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    viewer_id = _plain(accepted, "viewer_id")
    neural = _member(accepted, "neural", _NEURAL)
    presented = _member(accepted, "presented", _PRESENTED)
    if neural != "shown" and presented != "scaffold":
        raise ObservationError("history_rewrite")
    hud_follows = _hud(accepted)
    composites = _bit(accepted, "composites")
    fixed = tuple(_false_bit(accepted, field) for field in _FIXED)
    return (
        kind,
        node_id,
        viewer_id,
        neural,
        presented,
        hud_follows,
        composites,
        *fixed,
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


def store_scaffold_frame(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    viewer_id: object,
    neural: object,
    presented: object,
    hud_follows: object,
    composites: object,
    paints_rejected: object = False,
    draws: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted frame. The same five do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_scaffold_frame(
        node_id=node_id,
        viewer_id=viewer_id,
        neural=neural,
        presented=presented,
        hud_follows=hud_follows,
        composites=composites,
        paints_rejected=paints_rejected,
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
    key = _frame_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
