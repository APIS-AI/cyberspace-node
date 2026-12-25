"""Store one live private key rule after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A rule is written only after check_private_key_rule accepts it.
This module does not copy those rules.
The row records that the key stays local and that the registry does
not hold the private key.
The holder and the upload destination stay off the row.
The same rule does not write again.
A different local bit, registry bit, or readable bit on that row is
history_rewrite and leaves the row.
A local bit that is not true is history_rewrite.
A registry bit that is not false is history_rewrite.
A readable bit that is not true is history_rewrite.
A holder that is not the local client, an upload, a dishonest flag,
and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not read, write, or generate a key.
"""

from __future__ import annotations

import sqlite3

from sprawl_private_key_rule import ObservationError, check_private_key_rule

_TABLE = "live_private_key_rule"
_QUIET = (
    "stored",
    "readable",
    "local_only",
    "registry_has_private",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_private_key_rule (
    local_only INTEGER NOT NULL,
    registry_has_private INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (local_only)
)
"""

_INSERT = """
INSERT INTO live_private_key_rule (
    local_only, registry_has_private, readable
) VALUES (?, ?, ?)
"""

_READ = """
SELECT local_only, registry_has_private, readable
FROM live_private_key_rule
WHERE local_only = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_private_key_rule table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_private_key_rule_no_update",
        """
        CREATE TRIGGER live_private_key_rule_no_update
        BEFORE UPDATE ON live_private_key_rule
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_private_key_rule_no_delete",
        """
        CREATE TRIGGER live_private_key_rule_no_delete
        BEFORE DELETE ON live_private_key_rule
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


def _rule_key(accepted: dict[str, object]) -> tuple[object, ...]:
    local_only = _bool_bit(accepted, "local_only")
    registry_has_private = _bool_bit(accepted, "registry_has_private")
    readable = _bool_bit(accepted, "readable")
    if local_only is not True:
        raise ObservationError("history_rewrite")
    if registry_has_private is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (1, 0, 1)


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


def store_private_key_rule(
    conn: sqlite3.Connection,
    *,
    holder: object,
    uploaded_to: object = None,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one rule. The same rule does not write again."""
    accepted = check_private_key_rule(
        holder=holder,
        uploaded_to=uploaded_to,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "private_key_rule" or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _rule_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
