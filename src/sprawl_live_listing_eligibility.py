"""Store one live listing-eligibility claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_listing_eligibility accepts it.
This module does not copy those rules.
The row records the kind, whether the node is listed, whether teleport is
closed, that the node stays registered, that the claim settles no hold,
and that the row is readable.
The caller's node id, target kind, target id, coordinates, validation
flags, and cache ttl stay off the row.
The check does not return them.
A listed claim and a closed claim are different rows.
The same listed bit does not write again.
Teleport closed is the opposite of listed.
A different teleport bit, registered bit, settles-hold bit, or readable
bit on that row is history_rewrite and leaves the row.
A kind that is not listing eligibility returns without a write.
A listed bit or a teleport bit that is missing or not a bool is
history_rewrite.
A pair that is not opposites is history_rewrite.
A registered bit that is not true is history_rewrite.
A settles-hold bit that is not false is history_rewrite.
A readable bit that is not true is history_rewrite.
A bad node, a bad target, a bad position, an internal claim, a bad ttl,
a dishonest flag, and a hold of SOL stay off the row.
The check refuses them and does not return them.
A false validation flag is a closed claim.
It is stored.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not list a node, open a socket, perform a handshake, or settle
a rent hold.
It does not read, write, or generate a key.
"""

from __future__ import annotations

import sqlite3

from sprawl_listing_eligibility import (
    ObservationError,
    check_listing_eligibility,
)

_TABLE = "live_listing_eligibility"
_KIND = "listing_eligibility"
_QUIET = (
    "stored",
    "readable",
    "registered",
    "settles_hold",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_listing_eligibility (
    kind TEXT NOT NULL,
    listed INTEGER NOT NULL,
    teleport_closed INTEGER NOT NULL,
    registered INTEGER NOT NULL,
    settles_hold INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, listed)
)
"""

_INSERT = """
INSERT INTO live_listing_eligibility (
    kind, listed, teleport_closed, registered, settles_hold, readable
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, listed, teleport_closed, registered, settles_hold, readable
FROM live_listing_eligibility
WHERE kind = ? AND listed = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_listing_eligibility table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_listing_eligibility_no_update",
        """
        CREATE TRIGGER live_listing_eligibility_no_update
        BEFORE UPDATE ON live_listing_eligibility
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_listing_eligibility_no_delete",
        """
        CREATE TRIGGER live_listing_eligibility_no_delete
        BEFORE DELETE ON live_listing_eligibility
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


def _eligibility_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    listed = _bool_bit(accepted, "listed")
    teleport_closed = _bool_bit(accepted, "teleport_closed")
    registered = _bool_bit(accepted, "registered")
    settles_hold = _bool_bit(accepted, "settles_hold")
    readable = _bool_bit(accepted, "readable")
    if teleport_closed is not (not listed):
        raise ObservationError("history_rewrite")
    if registered is not True:
        raise ObservationError("history_rewrite")
    if settles_hold is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        1 if listed else 0,
        0 if listed else 1,
        1,
        0,
        1,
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


def store_listing_eligibility(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    target_kind: object,
    target_id: object,
    x: object,
    y: object,
    z: object,
    public: object,
    accepts_directory_arrivals: object,
    target_exists: object,
    place_exists: object,
    inside_traversable: object,
    allows_external_arrivals: object,
    handshake_ok: object,
    cache_ttl_seconds: object = None,
    trusts_internal_claim: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same listed bit does not write again."""
    accepted = check_listing_eligibility(
        node_id=node_id,
        target_kind=target_kind,
        target_id=target_id,
        x=x,
        y=y,
        z=z,
        public=public,
        accepts_directory_arrivals=accepts_directory_arrivals,
        target_exists=target_exists,
        place_exists=place_exists,
        inside_traversable=inside_traversable,
        allows_external_arrivals=allows_external_arrivals,
        handshake_ok=handshake_ok,
        cache_ttl_seconds=cache_ttl_seconds,
        trusts_internal_claim=trusts_internal_claim,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    if accepted["registered"] is not True:
        raise ObservationError("history_rewrite")
    if accepted["settles_hold"] is not False:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _eligibility_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
