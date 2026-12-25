"""Store one live outer relay envelope after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An outer envelope is written only after check_relay_outer accepts it.
This module does not copy those rules.
The row records the session id, the destination node id, that the
envelope was not forwarded, and that the inner payload stays opaque.
The ttl, the nonce, the byte count, the identity, the room, the direct
target, and the plaintext stay off the row.
The same session and destination do not write again.
A different session keeps its own row.
A different destination keeps its own row.
A different forwarded bit, opaque bit, or readable bit on that row is
history_rewrite and leaves the row.
A forwarded bit that is not false is history_rewrite.
An opaque bit that is not true is history_rewrite.
A readable bit that is not true is history_rewrite.
A missing field, a bad count, a size over the cap, an expired packet,
a replay, a malformed packet, decrypting before the reject, a visible
inner field, a payload that is not opaque, and a hold of SOL stay off
the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not forward the envelope and it does not decrypt it.
"""

from __future__ import annotations

import sqlite3

from sprawl_relay_outer import ObservationError, check_relay_outer

_TABLE = "live_relay_outer"
_QUIET = (
    "stored",
    "readable",
    "forwarded",
    "inner_opaque",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_relay_outer (
    relay_session_id TEXT NOT NULL,
    destination_node_id TEXT NOT NULL,
    forwarded INTEGER NOT NULL,
    inner_opaque INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (relay_session_id, destination_node_id)
)
"""

_INSERT = """
INSERT INTO live_relay_outer (
    relay_session_id, destination_node_id, forwarded, inner_opaque, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT relay_session_id, destination_node_id, forwarded, inner_opaque, readable
FROM live_relay_outer
WHERE relay_session_id = ? AND destination_node_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_relay_outer table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_relay_outer_no_update",
        """
        CREATE TRIGGER live_relay_outer_no_update
        BEFORE UPDATE ON live_relay_outer
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_relay_outer_no_delete",
        """
        CREATE TRIGGER live_relay_outer_no_delete
        BEFORE DELETE ON live_relay_outer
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


def _outer_key(accepted: dict[str, object]) -> tuple[object, ...]:
    session_id = _text(accepted, "relay_session_id")
    destination = _text(accepted, "destination_node_id")
    forwarded = _bool_bit(accepted, "forwarded")
    opaque = _bool_bit(accepted, "inner_opaque")
    readable = _bool_bit(accepted, "readable")
    if forwarded is not False:
        raise ObservationError("history_rewrite")
    if opaque is not True:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (session_id, destination, 0, 1, 1)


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


def store_relay_outer(
    conn: sqlite3.Connection,
    *,
    relay_session_id: object,
    destination_node_id: object,
    ttl: object,
    nonce: object,
    byte_count: object,
    expired: object = False,
    replayed: object = False,
    malformed: object = False,
    decrypt_required: object = False,
    identity_id: object = None,
    room_id: object = None,
    dm_target: object = None,
    plaintext: object = None,
    inner_opaque: object = True,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one outer envelope. The same session and destination do not write again."""
    accepted = check_relay_outer(
        relay_session_id=relay_session_id,
        destination_node_id=destination_node_id,
        ttl=ttl,
        nonce=nonce,
        byte_count=byte_count,
        expired=expired,
        replayed=replayed,
        malformed=malformed,
        decrypt_required=decrypt_required,
        identity_id=identity_id,
        room_id=room_id,
        dm_target=dm_target,
        plaintext=plaintext,
        inner_opaque=inner_opaque,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "relay_outer" or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _outer_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
