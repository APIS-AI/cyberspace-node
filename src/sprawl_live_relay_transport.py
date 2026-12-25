"""Store one live relay hop after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A hop is written only after check_relay_transport accepts it.
This module does not copy those rules.
The row records the hop, that the relay can forward, and that it
cannot interpret the payload.
The client-to-relay hop and the relay-to-node hop each keep a row.
A relay-to-relay hop stays off the row.
The same hop does not write again.
A different hop keeps its own row.
A different forward bit, interpret bit, or readable bit on that row is
history_rewrite and leaves the row.
A hop outside those two is history_rewrite and leaves the row.
A forward bit that is not true is history_rewrite.
An interpret bit that is not false is history_rewrite.
A readable bit that is not true is history_rewrite.
An open hop, an open inner payload, a relay that cannot forward,
a relay that can interpret, plaintext on the relay, and a hold of SOL
stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not encrypt and it does not open a socket.
"""

from __future__ import annotations

import sqlite3

from sprawl_relay_transport import ObservationError, check_relay_transport

_TABLE = "live_relay_transport"
_HOPS = frozenset({"client_relay", "relay_node"})
_QUIET = (
    "stored",
    "readable",
    "can_forward",
    "can_interpret",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "plaintext_on_relay",
    "relay_can_decrypt",
    "relay_can_interpret",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_relay_transport (
    hop TEXT NOT NULL,
    can_forward INTEGER NOT NULL,
    can_interpret INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (hop)
)
"""

_INSERT = """
INSERT INTO live_relay_transport (
    hop, can_forward, can_interpret, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT hop, can_forward, can_interpret, readable
FROM live_relay_transport
WHERE hop = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_relay_transport table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_relay_transport_no_update",
        """
        CREATE TRIGGER live_relay_transport_no_update
        BEFORE UPDATE ON live_relay_transport
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_relay_transport_no_delete",
        """
        CREATE TRIGGER live_relay_transport_no_delete
        BEFORE DELETE ON live_relay_transport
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


def _transport_key(accepted: dict[str, object]) -> tuple[object, ...]:
    hop = _text(accepted, "hop")
    if hop not in _HOPS:
        raise ObservationError("history_rewrite")
    forward = _bool_bit(accepted, "can_forward")
    interpret = _bool_bit(accepted, "can_interpret")
    readable = _bool_bit(accepted, "readable")
    if forward is not True:
        raise ObservationError("history_rewrite")
    if interpret is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (hop, 1, 0, 1)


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


def store_relay_transport(
    conn: sqlite3.Connection,
    *,
    hop: object,
    hop_secured: object,
    inner_encrypted: object,
    relay_can_forward: object,
    relay_can_decrypt: object,
    relay_can_interpret: object,
    plaintext_on_relay: object,
    holds_sol: object,
    writes_balance: object,
    routes_sol: object,
) -> dict[str, object]:
    """Store one hop. The same hop does not write again."""
    accepted = check_relay_transport(
        hop=hop,
        hop_secured=hop_secured,
        inner_encrypted=inner_encrypted,
        relay_can_forward=relay_can_forward,
        relay_can_decrypt=relay_can_decrypt,
        relay_can_interpret=relay_can_interpret,
        plaintext_on_relay=plaintext_on_relay,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "relay_transport" or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _transport_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
