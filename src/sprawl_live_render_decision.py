"""Store one live render decision after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A decision is written only after check_render_decision accepts it.
This module does not copy those rules.
The row records the kind, the shard id, the live bit, the ghost floor, and
that the row is readable.
The check returns the shard id, the live bit, and the ghost floor, so those
stay on the row.
The ghost floor is true.
The ghost floor stays available.
The live bit is the decision.
A fit stays off the row.
A user override stays off the row.
A ghost bit stays off the row.
A ghost-available bit stays off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the shard id.
The same shard does not write again.
A fit that keeps the same live bit does not write again.
A user override that keeps the same live bit does not write again.
A ghost bit that keeps the same live bit does not write again.
A false ghost bit does not change the row.
Those values are not the row.
A shard id of only spaces is stored as given.
An empty shard id is not a row.
A different shard id is another row.
A case-different shard id is another row.
A different live bit for that shard is history_rewrite and leaves the row.
A different ghost floor for that shard is history_rewrite and leaves the row.
A different readable bit for that shard is history_rewrite and leaves the row.
A kind that is not a render decision returns without a write.
A shard id that is missing, not a string, or empty is history_rewrite.
A string subclass is not a string.
A live bit that is missing or not a bool is history_rewrite.
A ghost floor that is missing, not a bool, or not true is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names a fit, a user override, a ghost bit, a ghost-available
bit, a balance, or a SOL hold is history_rewrite when that value is not
false.
A missing fit still records the row.
A missing user override still records the row.
A missing ghost bit still records the row.
A missing ghost-available bit still records the row.
A bad shard, no floor, both modes, no mode, a must-render miss, an over
budget, a render-anyway miss, and a dishonest flag stay off the row.
A string subclass shard id passes the check and is history_rewrite.
It is not a row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not render a shard.
It does not apply a policy.
It does not store a fit.
It does not store a user override.
It does not store a ghost bit.
It does not store a ghost-available bit.
It does not store a private key.
The claim is readable.
The ghost floor stays available.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_render_decision import (
    ObservationError,
    check_render_decision,
)

_TABLE = "live_render_decision"
_KIND = "render_decision"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "fits_policy",
    "user_override",
    "ghost",
    "ghost_available",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_render_decision (
    kind TEXT NOT NULL,
    shard_id TEXT NOT NULL,
    live INTEGER NOT NULL,
    ghost_floor INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, shard_id)
)
"""

_INSERT = """
INSERT INTO live_render_decision (
    kind, shard_id, live, ghost_floor, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, shard_id, live, ghost_floor, readable
FROM live_render_decision
WHERE kind = ? AND shard_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_render_decision table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_render_decision_no_update",
        """
        CREATE TRIGGER live_render_decision_no_update
        BEFORE UPDATE ON live_render_decision
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_render_decision_no_delete",
        """
        CREATE TRIGGER live_render_decision_no_delete
        BEFORE DELETE ON live_render_decision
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


def _decision_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    shard_id = _text(accepted.get("shard_id"))
    live = _bool_bit(accepted, "live")
    _true_bit(accepted, "ghost_floor")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        shard_id,
        1 if live else 0,
        1,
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


def store_render_decision(
    conn: sqlite3.Connection,
    *,
    shard_id: object,
    fits_policy: object,
    user_override: object = False,
    live: object = False,
    ghost: object = False,
    ghost_available: object = True,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one render decision. The same shard does not write again."""
    accepted = check_render_decision(
        shard_id=shard_id,
        fits_policy=fits_policy,
        user_override=user_override,
        live=live,
        ghost=ghost,
        ghost_available=ghost_available,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _decision_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
