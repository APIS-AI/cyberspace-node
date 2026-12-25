"""Store one live IP-retention claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_ip_retention accepts it.
This module does not copy those rules.
The row records the kind, the mode, that retention is short-lived, that
the hop is not anonymous from the relay, and that the row is readable.
The check returns the mode, the short-lived bit, and the anonymity bit,
so those stay on the row.
The client-IP flag, the relay-IP flag, the relay-sees-client flag, the
anonymity claim, the long-lived flag, the dossier flag, and the
blind-identity flag stay off the row.
Uniqueness is the mode.
There are two accepted rows.
The same mode does not write again.
A blind single hop is the same row as a plain single hop.
A different short-lived bit, anonymity bit, or readable bit for that mode
is history_rewrite and leaves the row.
A kind that is not IP retention returns without a write.
A mode that is missing, empty, or not direct or single hop is
history_rewrite.
A short-lived bit that is missing, not a bool, or not true is
history_rewrite.
An anonymity bit that is missing, not a bool, or not false is
history_rewrite.
A readable bit that is not true is history_rewrite.
A result that shows a client IP, a relay IP, a long-lived history, a
permanent dossier, an exposed identity, or an anonymity claim is
history_rewrite.
A client IP, a relay IP, a long-lived history, a permanent dossier, a
blind identity, an anonymity claim, a dishonest flag, and a hold of SOL
stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not keep an IP address.
It does not read, write, or generate a private key.
A direct connection shows the client IP to the node.
A single hop is privacy from the node, not anonymity from the relay.
Short-lived anti-abuse retention is not this row.
"""

from __future__ import annotations

import sqlite3

from sprawl_ip_retention import (
    ObservationError,
    check_ip_retention,
)

_TABLE = "live_ip_retention"
_KIND = "ip_retention"
_MODES = frozenset(("direct", "single_hop"))
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "node_sees_client_ip",
    "node_sees_relay_ip",
    "relay_sees_client_ip",
    "claims_anonymity_from_relay",
    "long_lived_history",
    "permanent_dossier",
    "blind_hides_identity",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_ip_retention (
    kind TEXT NOT NULL,
    mode TEXT NOT NULL,
    short_lived INTEGER NOT NULL,
    anonymity_from_relay INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, mode)
)
"""

_INSERT = """
INSERT INTO live_ip_retention (
    kind, mode, short_lived, anonymity_from_relay, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, mode, short_lived, anonymity_from_relay, readable
FROM live_ip_retention
WHERE kind = ? AND mode = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_ip_retention table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_ip_retention_no_update",
        """
        CREATE TRIGGER live_ip_retention_no_update
        BEFORE UPDATE ON live_ip_retention
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_ip_retention_no_delete",
        """
        CREATE TRIGGER live_ip_retention_no_delete
        BEFORE DELETE ON live_ip_retention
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


def _retention_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    mode = accepted.get("mode")
    if type(mode) is not str or mode not in _MODES:
        raise ObservationError("history_rewrite")
    short_lived = _bool_bit(accepted, "short_lived")
    anonymity = _bool_bit(accepted, "anonymity_from_relay")
    readable = _bool_bit(accepted, "readable")
    if short_lived is not True:
        raise ObservationError("history_rewrite")
    if anonymity is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (kind, mode, 1, 0, 1)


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


def store_ip_retention(
    conn: sqlite3.Connection,
    *,
    mode: object,
    node_sees_client_ip: object,
    node_sees_relay_ip: object,
    relay_sees_client_ip: object,
    claims_anonymity_from_relay: object,
    long_lived_history: object = False,
    permanent_dossier: object = False,
    blind_hides_identity: object = None,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same mode does not write again."""
    accepted = check_ip_retention(
        mode=mode,
        node_sees_client_ip=node_sees_client_ip,
        node_sees_relay_ip=node_sees_relay_ip,
        relay_sees_client_ip=relay_sees_client_ip,
        claims_anonymity_from_relay=claims_anonymity_from_relay,
        long_lived_history=long_lived_history,
        permanent_dossier=permanent_dossier,
        blind_hides_identity=blind_hides_identity,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _retention_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
