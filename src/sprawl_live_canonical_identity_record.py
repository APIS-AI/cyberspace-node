"""Store one live canonical-identity claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_canonical_identity_record accepts it.
This module does not copy those rules.
The row records the kind, the identity id, that the name is not proof,
that the row is readable, that the name is not registered, and that
continuity is unchanged.
The check returns the identity id and the continuity bit, so those stay
on the row.
The canonical name, the folded key, the identity kind, the status, the
key id, the anonymity mode, the trust origin, the overlay, the public
display, the authoritative display, and the badge stay off the row.
Uniqueness is the identity.
The same claim does not write again.
A later status, anonymity, name, overlay, badge, or key id for that
identity does not write again.
A different continuity bit, name-is-proof bit, readable bit, or
registered bit on that row is history_rewrite and leaves the row.
A kind that is not a canonical identity record returns without a write.
An identity id that is missing, empty, or not a string is
history_rewrite.
A continuity bit that is missing, not a bool, or not true is
history_rewrite.
A name-is-proof bit that is missing, not a bool, or not false is
history_rewrite.
A readable bit that is not true is history_rewrite.
A registered bit that is missing, not a bool, or not false is
history_rewrite.
A result that includes a private key is history_rewrite.
A bad identity, a bad kind, a bad key, a bad trust, a bad name, a bad
key name, a bad status, a bad anonymity, a bad overlay, a bad public
display, a bad authoritative display, a bad badge, a private key, a
name used as proof, a dishonest flag, and a hold of SOL stay off the
row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not register a name.
It does not read, write, or generate a private key.
A record does not change continuity.
"""

from __future__ import annotations

import sqlite3

from sprawl_canonical_identity_record import (
    ObservationError,
    check_canonical_identity_record,
)

_TABLE = "live_canonical_identity_record"
_KIND = "canonical_identity_record"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "includes_private_key",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_canonical_identity_record (
    kind TEXT NOT NULL,
    identity_id TEXT NOT NULL,
    name_is_proof INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    registered INTEGER NOT NULL,
    continuity_unchanged INTEGER NOT NULL,
    PRIMARY KEY (kind, identity_id)
)
"""

_INSERT = """
INSERT INTO live_canonical_identity_record (
    kind, identity_id, name_is_proof, readable, registered,
    continuity_unchanged
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, identity_id, name_is_proof, readable, registered,
    continuity_unchanged
FROM live_canonical_identity_record
WHERE kind = ? AND identity_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_canonical_identity_record table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_canonical_identity_record_no_update",
        """
        CREATE TRIGGER live_canonical_identity_record_no_update
        BEFORE UPDATE ON live_canonical_identity_record
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_canonical_identity_record_no_delete",
        """
        CREATE TRIGGER live_canonical_identity_record_no_delete
        BEFORE DELETE ON live_canonical_identity_record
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


def _claim_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    identity_id = accepted.get("identity_id")
    if type(identity_id) is not str or identity_id == "":
        raise ObservationError("history_rewrite")
    name_is_proof = _bool_bit(accepted, "name_is_proof")
    readable = _bool_bit(accepted, "readable")
    registered = _bool_bit(accepted, "registered")
    continuity = _bool_bit(accepted, "continuity_unchanged")
    if name_is_proof is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    if registered is not False:
        raise ObservationError("history_rewrite")
    if continuity is not True:
        raise ObservationError("history_rewrite")
    return (kind, identity_id, 0, 1, 0, 1)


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


def store_canonical_identity_record(
    conn: sqlite3.Connection,
    *,
    identity_id: object,
    identity_kind: object,
    canonical_name_display: object,
    canonical_name_key: object,
    status: object,
    current_key_id: object,
    anonymity_mode: object,
    trust_origin: object,
    canonical_surname_overlay: object = None,
    public_display_name: object = None,
    authoritative_display_name: object = None,
    display_badge_glyph: object = None,
    includes_private_key: object = False,
    name_is_proof: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same claim does not write again."""
    accepted = check_canonical_identity_record(
        identity_id=identity_id,
        identity_kind=identity_kind,
        canonical_name_display=canonical_name_display,
        canonical_name_key=canonical_name_key,
        status=status,
        current_key_id=current_key_id,
        anonymity_mode=anonymity_mode,
        trust_origin=trust_origin,
        canonical_surname_overlay=canonical_surname_overlay,
        public_display_name=public_display_name,
        authoritative_display_name=authoritative_display_name,
        display_badge_glyph=display_badge_glyph,
        includes_private_key=includes_private_key,
        name_is_proof=name_is_proof,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _claim_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
