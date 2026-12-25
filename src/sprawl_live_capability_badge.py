"""Store one live capability-badge claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_capability_badge accepts it.
This module does not copy those rules.
The row records the kind, the glyph, that the badge is worn, that it is
not a grant, that it is not a balance, that it does not call Solana, and
that the row is readable.
The check returns the glyph, the worn bit, the grants bit, the balance
bit, and the calls_solana bit, so those stay on the row.
The balance bit is false. It is not a ledger column.
The calls_solana bit is false. It is not a payment.
A wearer payment, a capability grant, an item, a coupon, an ad bid, and
an uninstall that ends the lease stay off the row.
A leased bit and an installed bit stay off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the glyph.
The same glyph does not write again.
A false flag does not change the row.
A trailing variation selector stays on the glyph the check returns.
That spelling is another row.
A whitespace glyph is its own row.
A different glyph is another row.
A bad glyph is not a row.
A reserved glyph is not a row.
A held-back glyph is not a row.
A missing lease is not a row.
A missing install is not a row.
An uninstall that ends the lease is not a row.
A wearer payment is not a row.
A capability grant is not a row.
An item is not a row.
A balance claim is not a row.
A coupon is not a row.
An ad bid is not a row.
A hold of SOL is not a row.
A written balance is not a row.
A routed balance is not a row.
A Solana call is not a row.
A different worn bit for that glyph is history_rewrite and leaves the row.
A different grants bit for that glyph is history_rewrite and leaves the
row.
A different balance bit for that glyph is history_rewrite and leaves the
row.
A different calls_solana bit for that glyph is history_rewrite and leaves
the row.
A different readable bit for that glyph is history_rewrite and leaves the
row.
A kind that is not capability badge returns without a write.
A glyph that is missing, not a string, or empty is history_rewrite.
A worn bit that is missing, not a bool, or not true is history_rewrite.
A grants bit that is missing, not a bool, or not false is history_rewrite.
A balance bit that is missing, not a bool, or not false is history_rewrite.
A calls_solana bit that is missing, not a bool, or not false is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names a wearer payment, a capability grant, an item, a
balance claim, a coupon, an ad bid, an uninstall that ends the lease, a
leased bit, an installed bit, or a SOL hold is history_rewrite.
A bad glyph, a reserved glyph, a held-back glyph, a missing lease, a
missing install, and a dishonest flag stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not lease a glyph.
It does not take a payment.
It does not grant a capability.
It does not mint a balance.
It does not read, write, or generate a private key.
The claim is readable.
The badge is worn.
It is not a grant.
It is not a balance.
It does not call Solana.
Bee and crown stay reserved.
Shield and star stay held back.
Taking the plugin off takes the glyph off and does not end the lease.
The rent is SOL in a program account.
This store does not hold it.
"""

from __future__ import annotations

import sqlite3

from sprawl_capability_badge import (
    ObservationError,
    check_capability_badge,
)

_TABLE = "live_capability_badge"
_KIND = "capability_badge"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "wearer_pays",
    "grants_capability",
    "is_item",
    "is_balance",
    "coupon",
    "ad_bid",
    "ends_lease_on_uninstall",
    "leased",
    "installed",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_capability_badge (
    kind TEXT NOT NULL,
    glyph TEXT NOT NULL,
    worn INTEGER NOT NULL,
    grants INTEGER NOT NULL,
    balance INTEGER NOT NULL,
    calls_solana INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, glyph)
)
"""

_INSERT = """
INSERT INTO live_capability_badge (
    kind, glyph, worn, grants, balance, calls_solana, readable
) VALUES (?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, glyph, worn, grants, balance, calls_solana, readable
FROM live_capability_badge
WHERE kind = ? AND glyph = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_capability_badge table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_capability_badge_no_update",
        """
        CREATE TRIGGER live_capability_badge_no_update
        BEFORE UPDATE ON live_capability_badge
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_capability_badge_no_delete",
        """
        CREATE TRIGGER live_capability_badge_no_delete
        BEFORE DELETE ON live_capability_badge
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


def _badge_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    glyph = accepted.get("glyph")
    if type(glyph) is not str or glyph == "":
        raise ObservationError("history_rewrite")
    worn = _bool_bit(accepted, "worn")
    if worn is not True:
        raise ObservationError("history_rewrite")
    grants = _bool_bit(accepted, "grants")
    if grants is not False:
        raise ObservationError("history_rewrite")
    balance = _bool_bit(accepted, "balance")
    if balance is not False:
        raise ObservationError("history_rewrite")
    calls_solana = _bool_bit(accepted, "calls_solana")
    if calls_solana is not False:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        glyph,
        1,
        0,
        0,
        0,
        1,
    )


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


def store_capability_badge(
    conn: sqlite3.Connection,
    *,
    glyph: object,
    leased: object,
    installed: object,
    wearer_pays: object = False,
    grants_capability: object = False,
    is_item: object = False,
    is_balance: object = False,
    coupon: object = False,
    ad_bid: object = False,
    ends_lease_on_uninstall: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
    calls_solana: object = False,
) -> dict[str, object]:
    """Store one claim. The same glyph does not write again."""
    accepted = check_capability_badge(
        glyph=glyph,
        leased=leased,
        installed=installed,
        wearer_pays=wearer_pays,
        grants_capability=grants_capability,
        is_item=is_item,
        is_balance=is_balance,
        coupon=coupon,
        ad_bid=ad_bid,
        ends_lease_on_uninstall=ends_lease_on_uninstall,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
        calls_solana=calls_solana,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _badge_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
