"""Store one live ALH privacy claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A privacy claim is written only after check_alh_privacy accepts it.
This module does not copy those rules.
The row records the kind, the bundle, the surveillance bit, and that the row
is readable.
The check returns the bundle and the surveillance bit, so those stay on the
row.
The surveillance bit is false.
This is not surveillance.
A scoped input stays off the row.
Auditable signals stay off the row.
An identity signal stays off the row.
An identity approval stays off the row.
A signature stays off the row.
A recorded identity stays off the row.
A fallback stays off the row.
A node bypass stays off the row.
A relay bypass stays off the row.
A retention bypass stays off the row.
A client bypass stays off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the bundle.
The same bundle does not write again.
An approved identity signal does not write again.
A false flag does not change the row.
Those bits are not the row.
A bundle id of only spaces is stored as given.
An empty bundle is not a row.
A different bundle is another row.
A different surveillance bit for that bundle is history_rewrite and leaves the
row.
A different readable bit for that bundle is history_rewrite and leaves the
row.
A kind that is not an ALH privacy claim returns without a write.
A bundle that is missing, not a string, or empty is history_rewrite.
A string subclass is not a string.
A surveillance bit that is missing, not a bool, or not false is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names a scoped input, auditable signals, an identity signal, an
approval, a signature, a recorded identity, a fallback, a bypass, a balance,
or a SOL hold is history_rewrite when that value is not false.
A missing scoped input still records the row.
A missing identity signal still records the row.
A bad bundle, an unscoped input, hidden signals, an unapproved identity
signal, an unsigned claim, an unrecorded identity, a missing fallback, a
bypass, and a dishonest flag stay off the row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not surveil.
It does not store a scoped input.
It does not store auditable signals.
It does not store an identity signal.
It does not store an identity approval.
It does not store a signature.
It does not store a recorded identity.
It does not store a fallback.
It does not store a bypass.
It does not store a private key.
The claim is readable.
This is not surveillance.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_alh_privacy import (
    ObservationError,
    check_alh_privacy,
)

_TABLE = "live_alh_privacy"
_KIND = "alh_privacy"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "scoped_input",
    "signals_auditable",
    "identity_signal",
    "identity_approved",
    "signed",
    "identity_recorded",
    "fallback_present",
    "bypass_node",
    "bypass_relay",
    "bypass_retention",
    "bypass_client",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_alh_privacy (
    kind TEXT NOT NULL,
    bundle_id TEXT NOT NULL,
    surveillance INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, bundle_id)
)
"""

_INSERT = """
INSERT INTO live_alh_privacy (
    kind, bundle_id, surveillance, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, bundle_id, surveillance, readable
FROM live_alh_privacy
WHERE kind = ? AND bundle_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_alh_privacy table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_alh_privacy_no_update",
        """
        CREATE TRIGGER live_alh_privacy_no_update
        BEFORE UPDATE ON live_alh_privacy
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_alh_privacy_no_delete",
        """
        CREATE TRIGGER live_alh_privacy_no_delete
        BEFORE DELETE ON live_alh_privacy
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


def _false_bit(accepted: dict[str, object], name: str) -> bool:
    value = _bool_bit(accepted, name)
    if value is not False:
        raise ObservationError("history_rewrite")
    return value


def _bundle(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _privacy_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    bundle_id = _bundle(accepted.get("bundle_id"))
    _false_bit(accepted, "surveillance")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        bundle_id,
        0,
        1,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(
        _READ,
        (key[0], key[1]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_alh_privacy(
    conn: sqlite3.Connection,
    *,
    bundle_id: object,
    scoped_input: object = True,
    signals_auditable: object = True,
    identity_signal: object = False,
    identity_approved: object = False,
    signed: object = True,
    identity_recorded: object = True,
    fallback_present: object = True,
    bypass_node: object = False,
    bypass_relay: object = False,
    bypass_retention: object = False,
    bypass_client: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one privacy claim. The same bundle does not write again."""
    accepted = check_alh_privacy(
        bundle_id=bundle_id,
        scoped_input=scoped_input,
        signals_auditable=signals_auditable,
        identity_signal=identity_signal,
        identity_approved=identity_approved,
        signed=signed,
        identity_recorded=identity_recorded,
        fallback_present=fallback_present,
        bypass_node=bypass_node,
        bypass_relay=bypass_relay,
        bypass_retention=bypass_retention,
        bypass_client=bypass_client,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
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
