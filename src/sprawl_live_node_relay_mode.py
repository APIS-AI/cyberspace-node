"""Store one live node relay mode after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A mode is written only after check_node_relay_mode accepts it.
This module does not copy those rules.
The row records the mode, whether a direct connection is accepted,
whether a relayed connection is accepted, and whether a relay is
preferred.
The node id, the ingress, and the forwarding metadata stay off the row.
direct_allowed, relay_preferred, and relay_only each keep a row.
The same mode does not write again.
A different mode keeps its own row.
A different direct bit, relayed bit, prefer bit, or readable bit on
that row is history_rewrite and leaves the row.
A mode outside those three is history_rewrite and leaves the row.
A direct bit that does not match the mode is history_rewrite.
A relayed bit that is not true is history_rewrite.
A prefer bit that does not match the mode is history_rewrite.
A readable bit that is not true is history_rewrite.
A bad mode, a missing node id, a dishonest flag, a direct connection
on relay_only, relayed ingress without forwarding metadata, and a hold
of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not accept a connection.
"""

from __future__ import annotations

import sqlite3

from sprawl_node_relay_mode import ObservationError, check_node_relay_mode

_TABLE = "live_node_relay_mode"
_POLICY = {
    "direct_allowed": (True, True, False),
    "relay_preferred": (True, True, True),
    "relay_only": (False, True, True),
}
_QUIET = (
    "stored",
    "readable",
    "accepts_direct",
    "accepts_relayed",
    "prefer_relay",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_node_relay_mode (
    mode TEXT NOT NULL,
    accepts_direct INTEGER NOT NULL,
    accepts_relayed INTEGER NOT NULL,
    prefer_relay INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (mode)
)
"""

_INSERT = """
INSERT INTO live_node_relay_mode (
    mode, accepts_direct, accepts_relayed, prefer_relay, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT mode, accepts_direct, accepts_relayed, prefer_relay, readable
FROM live_node_relay_mode
WHERE mode = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_node_relay_mode table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_node_relay_mode_no_update",
        """
        CREATE TRIGGER live_node_relay_mode_no_update
        BEFORE UPDATE ON live_node_relay_mode
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_node_relay_mode_no_delete",
        """
        CREATE TRIGGER live_node_relay_mode_no_delete
        BEFORE DELETE ON live_node_relay_mode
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


def _mode_key(accepted: dict[str, object]) -> tuple[object, ...]:
    mode = _text(accepted, "mode")
    expected = _POLICY.get(mode)
    if expected is None:
        raise ObservationError("history_rewrite")
    expected_direct, expected_relayed, expected_prefer = expected
    direct = _bool_bit(accepted, "accepts_direct")
    relayed = _bool_bit(accepted, "accepts_relayed")
    prefer = _bool_bit(accepted, "prefer_relay")
    readable = _bool_bit(accepted, "readable")
    if direct is not expected_direct:
        raise ObservationError("history_rewrite")
    if relayed is not True or relayed is not expected_relayed:
        raise ObservationError("history_rewrite")
    if prefer is not expected_prefer:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        mode,
        1 if direct else 0,
        1,
        1 if prefer else 0,
        1,
    )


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


def store_node_relay_mode(
    conn: sqlite3.Connection,
    *,
    mode: object,
    node_id: object,
    ingress: object = None,
    forwarding_metadata: object = None,
    accepts_direct: object = None,
    accepts_relayed: object = None,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one mode. The same mode does not write again."""
    accepted = check_node_relay_mode(
        mode=mode,
        node_id=node_id,
        ingress=ingress,
        forwarding_metadata=forwarding_metadata,
        accepts_direct=accepts_direct,
        accepts_relayed=accepts_relayed,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "node_relay_mode" or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _mode_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
