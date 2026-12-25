"""Store one live runtime commerce claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_runtime_commerce accepts it.
This module does not copy those rules.
The check returns the accepted bit and current false.
It does not return the method.
It does not return stored.
A missing method on the result still records the row.
The method on the row is none.
A missing stored bit still records the row.
The row does not have a stored column.
The check does not return a kind or a readable bit.
Those stay off the returned dict.
The row records the kind, the method, the current bit, the accepted bit,
and that the row is readable.
The kind on the row is runtime_commerce.
The method column is method.
The current column is current.
The accepted bit is true.
The current bit on the row is false.
Section 3 Commerce Primitives and section 4 are the runtime commerce claim.
ensure_commerce_account, credit_account, transfer_between_accounts,
create_escrow, release_escrow, list_accounts, list_transfers, and
list_escrows are the retired server ledger.
They are not current.
A listed SOL price does not wait in create_escrow.
The runtime does not record a balance that stands in for SOL.
There is no internal economy.
The only accepted method is none.
That method is one row.
Uniqueness is the method.
The same method does not write again.
current stays false on the row.
An empty method or a method that is not a string is method_missing.
That is checked first.
The check uses isinstance on the method.
A string subclass is a string for the check.
A string subclass of an empty method is method_missing.
A string subclass of none passes the check.
The check does not return the method, so the result does not carry that
subclass.
The store does not add a stricter input rule.
The row is the plain none row.
A string subclass of a retired name is retired_ledger.
A string subclass of another word, including create_room, is
method_unknown.
none is accepted and not current.
A retired ledger name is retired_ledger.
Any other name, including create_room, is method_unknown.
Those are not rows.
The order is method_missing, then the accepted none row, then
retired_ledger, then method_unknown.
A retired name is retired_ledger, not method_unknown.
The check returns accepted true and current false.
A returned method that is missing still records the row as none.
A returned method that is the plain string none is the same row.
A returned method that is not a string, empty, a string subclass, or not
none is history_rewrite.
Changing the result method to another word, including runtime_commerce,
is history_rewrite.
It does not return without a write.
A returned current bit that is missing, not a bool, a bool subclass, or
not false is history_rewrite.
A kind that is not runtime commerce returns without a write.
A missing kind still records the row.
A kind that is not a string and is not runtime commerce returns without
a write.
A kind that is a string subclass of another word returns without a write.
A kind that is a string subclass of runtime commerce is history_rewrite.
A plain kind of runtime commerce on the result is the same row.
An accepted bit that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is false still records the row.
A stored bit that is not a bool returns without a write.
A different accepted bit for that method is history_rewrite and leaves
the row.
A different readable bit for that method is history_rewrite and leaves
the row.
A different current bit for that method is history_rewrite and leaves
the row.
A result that names a balance, a SOL hold, a written balance, a routed
balance, an internal economy, plugin object semantics, or a fee is
history_rewrite when that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a closed flag on the result is history_rewrite.
The returned current bit is on the row as false.
The returned stored bit stays off the row.
A missing method, a retired ledger name, and an unknown method write
nothing.
A hold of SOL, a written balance, and a routed balance write nothing
when the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not credit an account, does not open an escrow, and does not
delete code.
It does not store a private key.
The claim is readable.
The method is none.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_runtime_commerce import ObservationError, check_runtime_commerce

_TABLE = "live_runtime_commerce"
_KIND = "runtime_commerce"
_METHOD = "none"
_CLOSED = (
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_runtime_commerce (
    kind TEXT NOT NULL,
    method TEXT NOT NULL,
    current INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, method)
)
"""

_INSERT = """
INSERT INTO live_runtime_commerce (
    kind, method, current, accepted, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, method, current, accepted, readable
FROM live_runtime_commerce
WHERE kind = ? AND method = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_runtime_commerce table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_runtime_commerce_no_update",
        """
        CREATE TRIGGER live_runtime_commerce_no_update
        BEFORE UPDATE ON live_runtime_commerce
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_runtime_commerce_no_delete",
        """
        CREATE TRIGGER live_runtime_commerce_no_delete
        BEFORE DELETE ON live_runtime_commerce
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


def _no_balance(accepted: dict[str, object]) -> None:
    for name in _CLOSED:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _commerce_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    if "method" in accepted:
        method = accepted["method"]
        if type(method) is not str or method != _METHOD:
            raise ObservationError("history_rewrite")
    else:
        method = _METHOD
    if "current" not in accepted:
        raise ObservationError("history_rewrite")
    current = accepted["current"]
    if type(current) is not bool or current is not False:
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (kind, method, 0, 1, 1)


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


def store_runtime_commerce(
    conn: sqlite3.Connection,
    *,
    method: object,
) -> dict[str, object]:
    """Store the accepted none method. The same method does not write again."""
    accepted = check_runtime_commerce(method=method)
    if "kind" in accepted and accepted["kind"] != _KIND:
        return accepted
    if "kind" in accepted and type(accepted["kind"]) is not str:
        raise ObservationError("history_rewrite")
    for name in ("stored", "readable"):
        if name in accepted and type(accepted[name]) is not bool:
            return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    if "readable" in accepted and accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _commerce_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
