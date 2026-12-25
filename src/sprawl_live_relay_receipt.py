"""Store one live relay receipt after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A relay receipt is written only after check_relay_receipt accepts it.
This module does not copy those rules.
The row records the receipt kind, that the receipt is eligible to store,
and that it does not settle a token.
Forwarded, accepted, delivered, and session_closed are the kinds.
A forwarded, accepted, or delivered receipt is eligible only after the
destination accepts. A session close is eligible without that accept.
The receipt id, the nonce, the relay id, the session id, the destination,
the counts, the times, and the signature stay off the row.
The same kind does not write again.
A different kind keeps its own row.
A different eligible bit, settles bit, or readable bit on that row is
history_rewrite and leaves the row.
A kind outside those four is history_rewrite and leaves the row.
An eligible bit that is not true is history_rewrite.
A settles bit that is not false is history_rewrite.
A missing field, a bad kind, a bad count, a receipt the destination has
not accepted, storing the receipt, deferred economics, and a hold of SOL
stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not store the receipt text and it does not settle a token.
"""

from __future__ import annotations

import sqlite3

from sprawl_relay_receipt import ObservationError, check_relay_receipt

_TABLE = "live_relay_receipt"
_KINDS = frozenset({"forwarded", "accepted", "delivered", "session_closed"})
_QUIET = (
    "stored",
    "readable",
    "eligible_to_store",
    "settles_token",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "store",
    "token_mint",
    "staking",
    "slashing",
    "treasury_settlement",
    "reward",
    "on_chain_reputation",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_relay_receipt (
    receipt_kind TEXT NOT NULL,
    eligible_to_store INTEGER NOT NULL,
    settles_token INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (receipt_kind)
)
"""

_INSERT = """
INSERT INTO live_relay_receipt (
    receipt_kind, eligible_to_store, settles_token, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT receipt_kind, eligible_to_store, settles_token, readable
FROM live_relay_receipt
WHERE receipt_kind = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_relay_receipt table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_relay_receipt_no_update",
        """
        CREATE TRIGGER live_relay_receipt_no_update
        BEFORE UPDATE ON live_relay_receipt
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_relay_receipt_no_delete",
        """
        CREATE TRIGGER live_relay_receipt_no_delete
        BEFORE DELETE ON live_relay_receipt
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


def _receipt_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _text(accepted, "receipt_kind")
    if kind not in _KINDS:
        raise ObservationError("history_rewrite")
    eligible = _bool_bit(accepted, "eligible_to_store")
    settles = _bool_bit(accepted, "settles_token")
    readable = _bool_bit(accepted, "readable")
    if eligible is not True:
        raise ObservationError("history_rewrite")
    if settles is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (kind, 1, 0, 1)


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


def store_relay_receipt(
    conn: sqlite3.Connection,
    *,
    receipt_id: object,
    receipt_nonce: object,
    relay_id: object,
    relay_session_id: object,
    destination_node_id: object,
    receipt_kind: object,
    packet_count: object,
    byte_count: object,
    issued_at: object,
    expires_at: object,
    signature: object,
    destination_accepted: object = False,
    store: object = False,
    token_mint: object = False,
    staking: object = False,
    slashing: object = False,
    treasury_settlement: object = False,
    reward: object = False,
    on_chain_reputation: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
    metadata: object = None,
) -> dict[str, object]:
    """Store one relay receipt. The same kind does not write again."""
    accepted = check_relay_receipt(
        receipt_id=receipt_id,
        receipt_nonce=receipt_nonce,
        relay_id=relay_id,
        relay_session_id=relay_session_id,
        destination_node_id=destination_node_id,
        receipt_kind=receipt_kind,
        packet_count=packet_count,
        byte_count=byte_count,
        issued_at=issued_at,
        expires_at=expires_at,
        signature=signature,
        destination_accepted=destination_accepted,
        store=store,
        token_mint=token_mint,
        staking=staking,
        slashing=slashing,
        treasury_settlement=treasury_settlement,
        reward=reward,
        on_chain_reputation=on_chain_reputation,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
        metadata=metadata,
    )
    if accepted.get("kind") != "relay_receipt" or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _receipt_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
