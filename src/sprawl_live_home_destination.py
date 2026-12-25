"""Store one live home destination after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A destination is written only after check_home_destination accepts it.
This module does not copy those rules.
The row records the kind, the user, the destination, the trigger, that the
home is not admin only, and that the row is readable.
The check returns the user, the destination, the trigger, and the admin-only
bit, so those stay on the row.
The admin-only bit is false. A home is not admin only.
Go home stays off the row.
Anytime goes home.
A kick, a ban, an eject, a node failure, and out of bounds go home.
Outside a room does not eject.
Allowed stays off the row. The home is allowed.
This check does not teleport anyone.
It is not a home layout and not an inventory home.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the user, the destination, and the trigger.
The same user, destination, and trigger do not write again.
A false flag does not change the row.
Going home does not change the row.
Staying out of a room does not change the row.
Those bits are not the row.
A whitespace user is its own row.
A whitespace destination is its own row.
A different user is another row.
A different destination is another row.
A different trigger is another row.
A different admin-only bit for that user, destination, and trigger is
history_rewrite and leaves the row.
A different readable bit for that user, destination, and trigger is
history_rewrite and leaves the row.
A kind that is not home destination returns without a write.
A user that is missing, not a string, or empty is history_rewrite.
A destination that is missing, not a string, or empty is history_rewrite.
A trigger that is missing, not a string, or not a member is history_rewrite.
An admin-only bit that is missing, not a bool, or not false is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names allowed, go home, or a SOL hold is history_rewrite.
A bad user, a bad destination, a forbidden home, a bad trigger, an admin-only
home, a claim that is not home, a stay outside, an outside-room eject, and a
dishonest flag stay off the row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not teleport anyone.
It does not store go home or allowed.
It does not store a private key.
The claim is readable.
A home is not admin only.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_home_destination import (
    ObservationError,
    check_home_destination,
)

_TABLE = "live_home_destination"
_KIND = "home_destination"
_TRIGGERS = (
    "anytime",
    "kicked",
    "banned",
    "ejected",
    "node_failure",
    "out_of_bounds",
    "outside_room",
)
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "allowed",
    "go_home",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_home_destination (
    kind TEXT NOT NULL,
    user_id TEXT NOT NULL,
    destination_id TEXT NOT NULL,
    trigger TEXT NOT NULL,
    admin_only INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, user_id, destination_id, trigger)
)
"""

_INSERT = """
INSERT INTO live_home_destination (
    kind, user_id, destination_id, trigger, admin_only, readable
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, user_id, destination_id, trigger, admin_only, readable
FROM live_home_destination
WHERE kind = ? AND user_id = ? AND destination_id = ? AND trigger = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_home_destination table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_home_destination_no_update",
        """
        CREATE TRIGGER live_home_destination_no_update
        BEFORE UPDATE ON live_home_destination
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_home_destination_no_delete",
        """
        CREATE TRIGGER live_home_destination_no_delete
        BEFORE DELETE ON live_home_destination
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


def _destination_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    user_id = accepted.get("user_id")
    if type(user_id) is not str or user_id == "":
        raise ObservationError("history_rewrite")
    destination_id = accepted.get("destination_id")
    if type(destination_id) is not str or destination_id == "":
        raise ObservationError("history_rewrite")
    trigger = accepted.get("trigger")
    if type(trigger) is not str or trigger not in _TRIGGERS:
        raise ObservationError("history_rewrite")
    admin_only = _bool_bit(accepted, "admin_only")
    if admin_only is not False:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        user_id,
        destination_id,
        trigger,
        0,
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


def store_home_destination(
    conn: sqlite3.Connection,
    *,
    user_id: object,
    destination_id: object,
    trigger: object,
    allowed: object = False,
    go_home: object = False,
    admin_only: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one destination. The same user, destination, and trigger do not write again."""
    accepted = check_home_destination(
        user_id=user_id,
        destination_id=destination_id,
        trigger=trigger,
        allowed=allowed,
        go_home=go_home,
        admin_only=admin_only,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _destination_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
