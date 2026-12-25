"""Store one live inventory home after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A home is written only after check_inventory_home accepts it.
This module does not copy those rules.
The row records the kind, the subject, the home, that the home is
canonical, that the home is durable, and that the row is readable.
The check returns the subject, the home, the canonical bit, and the
durable bit, so those stay on the row.
The canonical bit is true. The home is the canonical inventory home.
The durable bit is true. The home stays.
A world default and collapsed roles stay off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the subject and the home.
The same subject and home do not write again.
A false flag does not change the row.
A whitespace subject is its own row.
A whitespace home is its own row.
A different subject is another row.
A different home is another row.
A different canonical bit for that subject and home is history_rewrite
and leaves the row.
A different durable bit for that subject and home is history_rewrite
and leaves the row.
A different readable bit for that subject and home is history_rewrite
and leaves the row.
A kind that is not inventory home returns without a write.
A subject that is missing, not a string, or empty is history_rewrite.
A home that is missing, not a string, or empty is history_rewrite.
A canonical bit that is missing, not a bool, or not true is
history_rewrite.
A durable bit that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names a world default, collapsed roles, or a SOL hold is
history_rewrite.
A bad subject, a bad home, and a dishonest flag stay off the row.
A world default, collapsed roles, a SOL hold, a written balance, and a
routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not make a world node the inventory home.
It does not collapse vault roles.
It does not read, write, or generate a private key.
The claim is readable.
The home is canonical.
The home is durable.
A world node is not the canonical inventory home.
Hosting is not ownership.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_inventory_home import (
    ObservationError,
    check_inventory_home,
)

_TABLE = "live_inventory_home"
_KIND = "inventory_home"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "world_default",
    "collapses_roles",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_inventory_home (
    kind TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    home_id TEXT NOT NULL,
    canonical INTEGER NOT NULL,
    durable INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, subject_id, home_id)
)
"""

_INSERT = """
INSERT INTO live_inventory_home (
    kind, subject_id, home_id, canonical, durable, readable
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, subject_id, home_id, canonical, durable, readable
FROM live_inventory_home
WHERE kind = ? AND subject_id = ? AND home_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_inventory_home table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_inventory_home_no_update",
        """
        CREATE TRIGGER live_inventory_home_no_update
        BEFORE UPDATE ON live_inventory_home
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_inventory_home_no_delete",
        """
        CREATE TRIGGER live_inventory_home_no_delete
        BEFORE DELETE ON live_inventory_home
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


def _home_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    subject_id = accepted.get("subject_id")
    if type(subject_id) is not str or subject_id == "":
        raise ObservationError("history_rewrite")
    home_id = accepted.get("home_id")
    if type(home_id) is not str or home_id == "":
        raise ObservationError("history_rewrite")
    canonical = _bool_bit(accepted, "canonical")
    if canonical is not True:
        raise ObservationError("history_rewrite")
    durable = _bool_bit(accepted, "durable")
    if durable is not True:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        subject_id,
        home_id,
        1,
        1,
        1,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[0], key[1], key[2])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_inventory_home(
    conn: sqlite3.Connection,
    *,
    subject_id: object,
    home_id: object,
    world_default: object = False,
    collapses_roles: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one home. The same subject and home do not write again."""
    accepted = check_inventory_home(
        subject_id=subject_id,
        home_id=home_id,
        world_default=world_default,
        collapses_roles=collapses_roles,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _home_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
