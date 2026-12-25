"""Store one live relay-access claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_relay_access accepts it.
This module does not copy those rules.
The row records the kind, the mode, that direct is the default, and that
the row is readable.
The check returns the mode and the direct-default bit, so those stay on
the row.
The direct-warned flag, the protocol-billing flag, the plugin-relay flag,
the universal-pipe flag, and the redesign flag stay off the row.
Uniqueness is the mode.
The same mode does not write again.
A direct claim and a relay claim are different rows.
A warned relay and an unwarned relay are the same row.
A different direct-default bit or readable bit for that mode is
history_rewrite and leaves the row.
A kind that is not a relay access returns without a write.
A mode that is missing, not a string, or not direct or relay is
history_rewrite.
A direct-default bit that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is not true is history_rewrite.
A result that names a direct warning, protocol billing, a required plugin
relay, a universal pipe, or a client redesign is history_rewrite.
A bad mode, an unwarned direct claim, protocol billing, a required plugin
relay, a universal pipe, a client redesign, a dishonest flag, and a hold
of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not open a relay and it does not warn a direct session.
It does not store a private key.
It does not read, write, or generate a private key.
Direct is the default. A relay is a choice.
"""

from __future__ import annotations

import sqlite3

from sprawl_relay_access import (
    ObservationError,
    check_relay_access,
)

_TABLE = "live_relay_access"
_KIND = "relay_access"
_MODES = ("direct", "relay")
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "direct_warned",
    "protocol_billing",
    "plugin_relay_required",
    "universal_pipe",
    "redesigns_client",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_relay_access (
    kind TEXT NOT NULL,
    mode TEXT NOT NULL,
    direct_default INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, mode)
)
"""

_INSERT = """
INSERT INTO live_relay_access (
    kind, mode, direct_default, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, mode, direct_default, readable
FROM live_relay_access
WHERE kind = ? AND mode = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_relay_access table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_relay_access_no_update",
        """
        CREATE TRIGGER live_relay_access_no_update
        BEFORE UPDATE ON live_relay_access
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_relay_access_no_delete",
        """
        CREATE TRIGGER live_relay_access_no_delete
        BEFORE DELETE ON live_relay_access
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


def _access_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    mode = accepted.get("mode")
    if type(mode) is not str or mode not in _MODES:
        raise ObservationError("history_rewrite")
    direct_default = _bool_bit(accepted, "direct_default")
    readable = _bool_bit(accepted, "readable")
    if direct_default is not True:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (kind, mode, 1, 1)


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


def store_relay_access(
    conn: sqlite3.Connection,
    *,
    mode: object,
    direct_warned: object = False,
    protocol_billing: object = False,
    plugin_relay_required: object = False,
    universal_pipe: object = False,
    redesigns_client: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same mode does not write again."""
    accepted = check_relay_access(
        mode=mode,
        direct_warned=direct_warned,
        protocol_billing=protocol_billing,
        plugin_relay_required=plugin_relay_required,
        universal_pipe=universal_pipe,
        redesigns_client=redesigns_client,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _access_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
