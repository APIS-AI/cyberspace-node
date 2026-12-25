"""Store one live authority bootstrap after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A bootstrap is written only after check_authority_bootstrap accepts it.
This module does not copy those rules.
The row records the authority identity, the surname APIS, that handling
is stricter than a participant key, and that the row is readable.
An ordinary participant flag stays off the row.
The same identity does not write again.
A different identity keeps its own row.
A different surname, stricter bit, or readable bit on that row is
history_rewrite and leaves the row.
A stricter bit that is not true is history_rewrite.
A readable bit that is not true is history_rewrite.
An identity that is empty is history_rewrite.
A surname that is not APIS is history_rewrite.
An identity that is not an authority, a bad surname, an ordinary
participant key, a dishonest flag, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not grant authority.
It does not generate a key.
"""

from __future__ import annotations

import sqlite3

from sprawl_authority_bootstrap import ObservationError, check_authority_bootstrap

_TABLE = "live_authority_bootstrap"
_QUIET = (
    "stored",
    "readable",
    "stricter_than_participant",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_authority_bootstrap (
    authority_identity TEXT NOT NULL,
    surname TEXT NOT NULL,
    stricter_than_participant INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (authority_identity)
)
"""

_INSERT = """
INSERT INTO live_authority_bootstrap (
    authority_identity, surname, stricter_than_participant, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT authority_identity, surname, stricter_than_participant, readable
FROM live_authority_bootstrap
WHERE authority_identity = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_authority_bootstrap table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_authority_bootstrap_no_update",
        """
        CREATE TRIGGER live_authority_bootstrap_no_update
        BEFORE UPDATE ON live_authority_bootstrap
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_authority_bootstrap_no_delete",
        """
        CREATE TRIGGER live_authority_bootstrap_no_delete
        BEFORE DELETE ON live_authority_bootstrap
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


def _text(accepted: dict[str, object], name: str) -> str:
    value = accepted.get(name)
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _bool_bit(accepted: dict[str, object], name: str) -> bool:
    value = accepted.get(name)
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return value


def _bootstrap_key(accepted: dict[str, object]) -> tuple[object, ...]:
    authority_identity = _text(accepted, "authority_identity")
    surname = _text(accepted, "surname")
    stricter = _bool_bit(accepted, "stricter_than_participant")
    readable = _bool_bit(accepted, "readable")
    if surname != "APIS":
        raise ObservationError("history_rewrite")
    if stricter is not True:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (authority_identity, surname, 1, 1)


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[0],)).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_authority_bootstrap(
    conn: sqlite3.Connection,
    *,
    authority_identity: object,
    surname: object = "APIS",
    ordinary_participant: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one bootstrap. The same identity does not write again."""
    accepted = check_authority_bootstrap(
        authority_identity=authority_identity,
        surname=surname,
        ordinary_participant=ordinary_participant,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "authority_bootstrap" or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _bootstrap_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
