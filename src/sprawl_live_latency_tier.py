"""Store one live latency tier after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A tier is written only after check_latency_tier accepts it.
This module does not copy those rules.
The row records the tier and whether ghosting is assumed.
The same tier and ghosting bit do not write again.
A different ghosting bit on that tier keeps its own row.
A different readable bit on that row is history_rewrite and leaves the row.
A latency market stays off the row.
The check refuses it and does not return it.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not price a tier.
"""

from __future__ import annotations

import sqlite3

from sprawl_ghost_boundary import ObservationError, check_latency_tier

_TABLE = "live_latency_tier"
_QUIET = (
    "stored",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "readable",
    "ghosting_assumed",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_latency_tier (
    tier TEXT NOT NULL,
    ghosting_assumed INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (tier, ghosting_assumed)
)
"""

_INSERT = """
INSERT INTO live_latency_tier (
    tier, ghosting_assumed, readable
) VALUES (?, ?, ?)
"""

_READ = """
SELECT tier, ghosting_assumed, readable
FROM live_latency_tier
WHERE tier = ? AND ghosting_assumed = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_latency_tier table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_latency_tier_no_update",
        """
        CREATE TRIGGER live_latency_tier_no_update
        BEFORE UPDATE ON live_latency_tier
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_latency_tier_no_delete",
        """
        CREATE TRIGGER live_latency_tier_no_delete
        BEFORE DELETE ON live_latency_tier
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


def _tier_key(accepted: dict[str, object]) -> tuple[object, ...] | None:
    tier = accepted.get("tier")
    ghosting_assumed = accepted.get("ghosting_assumed")
    readable = accepted.get("readable")
    if type(tier) is not str or tier == "":
        return None
    if type(ghosting_assumed) is not bool or type(readable) is not bool:
        return None
    return (
        tier,
        1 if ghosting_assumed else 0,
        1 if readable else 0,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[0], key[1])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_latency_tier(
    conn: sqlite3.Connection,
    *,
    tier: object,
    ghosting_assumed: object,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
    latency_market: object = False,
) -> dict[str, object]:
    """Store one tier. The same tier and ghosting bit do not write again."""
    accepted = check_latency_tier(
        tier=tier,
        ghosting_assumed=ghosting_assumed,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
        latency_market=latency_market,
    )
    if accepted.get("kind") != "latency_tier" or not _quiet(accepted):
        return accepted
    key = _tier_key(accepted)
    if key is None:
        return accepted
    if (
        accepted["stored"] is not False
        or accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
        or accepted["readable"] is not True
    ):
        raise ObservationError("history_rewrite")
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
