"""Store one live runtime ghost claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_runtime_ghost accepts it.
This module does not copy those rules.
The check returns the accepted bit, the invalidated bit, and active 1.
It does not return stored.
A missing stored bit still records the row.
active 1 still records the row and stays off it.
The row does not have an active column.
The row does not have a stored column.
The check does not return a kind, a readable bit, same_identity,
same_room, or shared_heartbeat_required.
Those stay off the row.
The row records the kind, the invalidated bit, the accepted bit, and
that the row is readable.
The kind is runtime_ghost.
The accepted bit is true.
Section 3 Ghost Replacement is the runtime ghost claim.
invalidated is true only when same_identity is true and same_room is true.
The other three exact pairs are invalidated false.
shared_heartbeat_required true is heartbeat_not_required.
It is not a row.
A count whose type is not int is bad_count.
A bool is not an int.
An int subclass is not an int.
A count other than 1 is membership_not_unique.
It is not a row.
A bool that is not exactly True and not exactly False is dishonest_claim.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the invalidated bit.
Those two bits are two rows.
The same bit does not write again.
A different same_identity and same_room pair that yields the same
invalidated bit is the same row.
A different accepted bit for that invalidated bit is history_rewrite and
leaves the row.
A different readable bit for that invalidated bit is history_rewrite and
leaves the row.
The order is dishonest_claim for same_identity, then dishonest_claim for
same_room, then dishonest_claim for shared_heartbeat_required, then
bad_count, then heartbeat_not_required, then membership_not_unique.
A bad same_identity is dishonest_claim even when the count is bad and
even when the heartbeat is required.
A bad count is bad_count even when the heartbeat is required.
A count other than 1 with the heartbeat required is heartbeat_not_required,
not membership_not_unique.
The check returns the computed invalidated bit and the literal active 1.
A returned invalidated bit that is missing, not a bool, or a bool
subclass is history_rewrite.
A returned active that is missing still records the row.
A returned active that is not an int returns without a write.
A returned active that is an int other than 1 is history_rewrite.
A returned active of 1 still records the row and stays off it.
A kind that is not runtime ghost returns without a write.
A missing kind still records the row.
A kind that is not a string and is not runtime ghost returns without a write.
A kind that is a string subclass of another word returns without a write.
A kind that is a string subclass of runtime ghost is history_rewrite.
A plain kind of runtime ghost on the result is the same row.
An accepted bit that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is false still records the row.
A stored bit that is not a bool returns without a write.
A result that names a balance, a SOL hold, a written balance, a routed
balance, an internal economy, plugin object semantics, or a fee is
history_rewrite when that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a closed flag on the result is history_rewrite.
same_identity, same_room, and shared_heartbeat_required on the result
stay off the row.
A dishonest claim, a bad count, a required heartbeat, and a count that
is not 1 write nothing.
A hold of SOL, a written balance, and a routed balance write nothing
when the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not replace a membership.
It does not store a private key.
The claim is readable.
The bit is one section 3 ghost outcome.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_runtime_ghost import (
    ObservationError,
    check_runtime_ghost,
)

_TABLE = "live_runtime_ghost"
_KIND = "runtime_ghost"
_CLOSED = (
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_runtime_ghost (
    kind TEXT NOT NULL,
    invalidated INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, invalidated)
)
"""

_INSERT = """
INSERT INTO live_runtime_ghost (
    kind, invalidated, accepted, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, invalidated, accepted, readable
FROM live_runtime_ghost
WHERE kind = ? AND invalidated = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_runtime_ghost table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_runtime_ghost_no_update",
        """
        CREATE TRIGGER live_runtime_ghost_no_update
        BEFORE UPDATE ON live_runtime_ghost
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_runtime_ghost_no_delete",
        """
        CREATE TRIGGER live_runtime_ghost_no_delete
        BEFORE DELETE ON live_runtime_ghost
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
    for name in _CLOSED:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _ghost_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    invalidated = accepted.get("invalidated")
    if type(invalidated) is not bool:
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        1 if invalidated else 0,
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


def store_runtime_ghost(
    conn: sqlite3.Connection,
    *,
    same_identity: object,
    same_room: object,
    active_memberships: object,
    shared_heartbeat_required: object,
) -> dict[str, object]:
    """Store one accepted ghost outcome. The same bit does not write again."""
    accepted = check_runtime_ghost(
        same_identity=same_identity,
        same_room=same_room,
        active_memberships=active_memberships,
        shared_heartbeat_required=shared_heartbeat_required,
    )
    if "kind" in accepted and accepted["kind"] != _KIND:
        return accepted
    if "kind" in accepted and type(accepted["kind"]) is not str:
        raise ObservationError("history_rewrite")
    for name in ("stored", "readable"):
        if name in accepted and type(accepted[name]) is not bool:
            return accepted
    if "active" in accepted and type(accepted["active"]) is not int:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    if "readable" in accepted and accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    if "active" in accepted and accepted["active"] != 1:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _ghost_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
