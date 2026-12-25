"""Store one live vault delivery after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A delivery is written only after check_vault_delivery accepts it.
This module does not copy those rules.
The row records the kind, the item, the mode, that the delivery does not
settle SOL, and that the row is readable.
The check returns the item, the mode, and the settles bit, so those stay
on the row.
The settles bit is false. A delivery does not settle SOL.
The mode is payload_delivered or payload_streamed.
A buyer vault, temporary custody, migrating bytes, and an entitlement
stay off the row.
Merchant forever stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the item and the mode.
The same item and mode do not write again.
A false flag does not change the row.
A buyer vault and temporary custody of the same item and mode do not
write again.
Migrating bytes on a delivered item does not change the row.
An entitlement on a streamed item does not change the row.
A whitespace item is its own row.
A different item is another row.
A different mode is another row.
A different settles bit for that item and mode is history_rewrite and
leaves the row.
A different readable bit for that item and mode is history_rewrite and
leaves the row.
A kind that is not vault delivery returns without a write.
An item that is missing, not a string, or empty is history_rewrite.
A mode that is missing, not a string, empty, or not cataloged is
history_rewrite.
A settles bit that is missing, not a bool, or not false is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names merchant forever, a buyer vault, temporary custody,
migrating bytes, an entitlement, or a SOL hold is history_rewrite.
A bad item, a bad mode, and a dishonest flag stay off the row.
Merchant forever, a delivery with no destination, streamed bytes, a SOL
hold, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not settle SOL.
It does not keep a merchant class forever.
It does not store a buyer vault, temporary custody, migrating bytes, or
an entitlement.
It does not read, write, or generate a private key.
The claim is readable.
The settles bit stays false.
A delivery does not settle SOL.
The catalog is payload_delivered and payload_streamed.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_vault_delivery import (
    ObservationError,
    check_vault_delivery,
)

_TABLE = "live_vault_delivery"
_KIND = "vault_delivery"
_MODES = ("payload_delivered", "payload_streamed")
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "merchant_forever",
    "buyer_vault",
    "temporary_custody",
    "bytes_migrate",
    "entitlement",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_vault_delivery (
    kind TEXT NOT NULL,
    item_id TEXT NOT NULL,
    mode TEXT NOT NULL,
    settles_sol INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, item_id, mode)
)
"""

_INSERT = """
INSERT INTO live_vault_delivery (
    kind, item_id, mode, settles_sol, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, item_id, mode, settles_sol, readable
FROM live_vault_delivery
WHERE kind = ? AND item_id = ? AND mode = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_vault_delivery table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_vault_delivery_no_update",
        """
        CREATE TRIGGER live_vault_delivery_no_update
        BEFORE UPDATE ON live_vault_delivery
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_vault_delivery_no_delete",
        """
        CREATE TRIGGER live_vault_delivery_no_delete
        BEFORE DELETE ON live_vault_delivery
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


def _delivery_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    item_id = accepted.get("item_id")
    if type(item_id) is not str or item_id == "":
        raise ObservationError("history_rewrite")
    mode = accepted.get("mode")
    if type(mode) is not str or mode not in _MODES:
        raise ObservationError("history_rewrite")
    settles_sol = _bool_bit(accepted, "settles_sol")
    if settles_sol is not False:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        item_id,
        mode,
        0,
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


def store_vault_delivery(
    conn: sqlite3.Connection,
    *,
    item_id: object,
    mode: object,
    buyer_vault: object = False,
    temporary_custody: object = False,
    bytes_migrate: object = False,
    entitlement: object = False,
    merchant_forever: object = False,
    settles_sol: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one delivery. The same item and mode do not write again."""
    accepted = check_vault_delivery(
        item_id=item_id,
        mode=mode,
        buyer_vault=buyer_vault,
        temporary_custody=temporary_custody,
        bytes_migrate=bytes_migrate,
        entitlement=entitlement,
        merchant_forever=merchant_forever,
        settles_sol=settles_sol,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _delivery_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
