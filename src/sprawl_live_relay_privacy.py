"""Store one live relay privacy claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A relay privacy claim is written only after check_relay_privacy accepts it.
This module does not copy those rules.
The row records the mode, whether there is privacy from the node,
and that there is no anonymity from the relay.
Direct has no relay privacy.
A single hop is privacy from the node, not anonymity from the relay.
A blind single hop is its own mode and is still not anonymity from the relay.
The claim bits stay off the row.
The same mode does not write again.
A different mode keeps its own row.
A different privacy bit, anonymity bit, or readable bit on that row
is history_rewrite and leaves the row.
A mode outside direct, single hop, and blind single hop is history_rewrite
and leaves the row.
A privacy bit that does not match the mode is history_rewrite.
An anonymity bit is history_rewrite.
A bad mode, a deferred mode, plaintext, a token in the hot path,
a dishonest claim, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not print a claim.
"""

from __future__ import annotations

import sqlite3

from sprawl_relay_privacy import ObservationError, check_relay_privacy

_TABLE = "live_relay_privacy"
_MODES = frozenset({"direct", "single_hop", "blind_single_hop"})
_QUIET = (
    "stored",
    "readable",
)
_BALANCE = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_relay_privacy (
    mode TEXT NOT NULL,
    privacy_from_node INTEGER NOT NULL,
    anonymity_from_relay INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (mode)
)
"""

_INSERT = """
INSERT INTO live_relay_privacy (
    mode, privacy_from_node, anonymity_from_relay, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT mode, privacy_from_node, anonymity_from_relay, readable
FROM live_relay_privacy
WHERE mode = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_relay_privacy table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_relay_privacy_no_update",
        """
        CREATE TRIGGER live_relay_privacy_no_update
        BEFORE UPDATE ON live_relay_privacy
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_relay_privacy_no_delete",
        """
        CREATE TRIGGER live_relay_privacy_no_delete
        BEFORE DELETE ON live_relay_privacy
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
    for name in _BALANCE:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _mode(accepted: dict[str, object]) -> str:
    mode = accepted.get("mode")
    if type(mode) is not str or mode not in _MODES:
        raise ObservationError("history_rewrite")
    return mode


def _bool_bit(accepted: dict[str, object], name: str) -> bool:
    value = accepted.get(name)
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return value


def _privacy_key(accepted: dict[str, object]) -> tuple[object, ...]:
    mode = _mode(accepted)
    privacy = _bool_bit(accepted, "privacy_from_node")
    anonymity = _bool_bit(accepted, "anonymity_from_relay")
    readable = _bool_bit(accepted, "readable")
    if privacy is not (mode != "direct"):
        raise ObservationError("history_rewrite")
    if anonymity is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (mode, 1 if privacy else 0, 0, 1)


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


def store_relay_privacy(
    conn: sqlite3.Connection,
    *,
    node_sees_client_ip: object,
    node_sees_relay_ip: object,
    relay_sees_client_ip: object,
    relay_sees_destination: object,
    relay_sees_plaintext: object,
    relay_sees_identity_id: object,
    claims_anonymity_from_relay: object,
    mode: object = None,
    relay_sees_session_id: object = None,
    token_in_hot_path: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one relay privacy claim. The same mode does not write again."""
    accepted = check_relay_privacy(
        node_sees_client_ip=node_sees_client_ip,
        node_sees_relay_ip=node_sees_relay_ip,
        relay_sees_client_ip=relay_sees_client_ip,
        relay_sees_destination=relay_sees_destination,
        relay_sees_plaintext=relay_sees_plaintext,
        relay_sees_identity_id=relay_sees_identity_id,
        claims_anonymity_from_relay=claims_anonymity_from_relay,
        mode=mode,
        relay_sees_session_id=relay_sees_session_id,
        token_in_hot_path=token_in_hot_path,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "relay_privacy" or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _privacy_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
