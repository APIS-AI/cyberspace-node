"""Store one live portal limit after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A limit is written only after check_portal_limits accepts it.
This module does not copy those rules.
The row records the kind, the portal, the effective cooldown, the effective
capacity, and that the row is readable.
The check returns the portal, the effective cooldown, and the effective
capacity, so those stay on the row.
The longer cooldown wins. The stricter capacity wins.
The two cooldown ends stay off the row.
The two capacity ends stay off the row.
The effective cooldown is an int, so it is text.
A bool is not an int. A float is not an int.
The capacities are unlimited, single_file, and bounded_count.
bounded_count is stricter than single_file.
single_file is stricter than unlimited.
A fee is evaluated at traversal, not at visibility.
A fee on sight stays off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the portal, the effective cooldown, and the effective capacity.
The same portal, cooldown, and capacity do not write again.
Swapped cooldown ends do not write again.
Swapped capacity ends do not write again.
A false flag does not change the row.
A false fee does not change the row.
Those bits are not the row.
A portal id of only spaces is stored as given.
An empty portal is not a row.
A different portal is another row.
A different cooldown is another row.
A different capacity is another row.
A zero cooldown is its own row.
A different readable bit for that portal, cooldown, and capacity is
history_rewrite and leaves the row.
A kind that is not portal limits returns without a write.
A portal that is missing, not a string, or empty is history_rewrite.
A string subclass is not a string.
A cooldown that is missing, not an int, or negative is history_rewrite.
A capacity that is missing, not a string, or not a member is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names an end, a fee on sight, or a SOL hold is history_rewrite.
A result that names a balance is history_rewrite when that balance is not false.
A bad portal, a bad cooldown, a bad capacity, a shorter cooldown, a looser
capacity, a fee on sight, and a dishonest flag stay off the row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not collect a fee.
It does not store the two ends.
It does not store a private key.
The claim is readable.
The longer cooldown wins.
The stricter capacity wins.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_portal_limits import (
    ObservationError,
    check_portal_limits,
)

_TABLE = "live_portal_limits"
_KIND = "portal_limits"
_CAPACITIES = (
    "unlimited",
    "single_file",
    "bounded_count",
)
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "cooldown_a",
    "cooldown_b",
    "capacity_a",
    "capacity_b",
    "fee_on_sight",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_portal_limits (
    kind TEXT NOT NULL,
    portal_id TEXT NOT NULL,
    effective_cooldown TEXT NOT NULL,
    effective_capacity TEXT NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, portal_id, effective_cooldown, effective_capacity)
)
"""

_INSERT = """
INSERT INTO live_portal_limits (
    kind, portal_id, effective_cooldown, effective_capacity, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, portal_id, effective_cooldown, effective_capacity, readable
FROM live_portal_limits
WHERE kind = ? AND portal_id = ? AND effective_cooldown = ?
  AND effective_capacity = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_portal_limits table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_portal_limits_no_update",
        """
        CREATE TRIGGER live_portal_limits_no_update
        BEFORE UPDATE ON live_portal_limits
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_portal_limits_no_delete",
        """
        CREATE TRIGGER live_portal_limits_no_delete
        BEFORE DELETE ON live_portal_limits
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


def _portal(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _whole(value: object) -> str:
    if type(value) is not int or value < 0:
        raise ObservationError("history_rewrite")
    return str(value)


def _capacity(value: object) -> str:
    if type(value) is not str or value not in _CAPACITIES:
        raise ObservationError("history_rewrite")
    return value


def _limits_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    portal_id = _portal(accepted.get("portal_id"))
    cooldown = _whole(accepted.get("effective_cooldown"))
    capacity = _capacity(accepted.get("effective_capacity"))
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        portal_id,
        cooldown,
        capacity,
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
        (key[0], key[1], key[2], key[3]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_portal_limits(
    conn: sqlite3.Connection,
    *,
    portal_id: object,
    cooldown_a: object,
    cooldown_b: object,
    capacity_a: object,
    capacity_b: object,
    effective_cooldown: object,
    effective_capacity: object,
    fee_on_sight: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one limit. The same portal, cooldown, and capacity do not write again."""
    accepted = check_portal_limits(
        portal_id=portal_id,
        cooldown_a=cooldown_a,
        cooldown_b=cooldown_b,
        capacity_a=capacity_a,
        capacity_b=capacity_b,
        effective_cooldown=effective_cooldown,
        effective_capacity=effective_capacity,
        fee_on_sight=fee_on_sight,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _limits_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
