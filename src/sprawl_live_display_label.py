"""Store one live display-label claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_display_label accepts it.
This module does not copy those rules.
The row records the kind, the canonical display, that the name is not
proof, that the row is readable, and that the label is local.
The check returns the display and the local bit, so both stay on the row.
The check does not return a folded key, so the display stays as given.
The label, the presentation name, and the avatar name stay off the row.
The replaces-canonical flag stays off the row.
The avatar-hides-identity flag stays off the row.
One canonical display shares one row.
A different label, presentation name, or avatar for that display does
not write again.
A different display is another row.
Case variants are different displays.
The same display does not write again.
A different local bit, name-is-proof bit, or readable bit on that row is
history_rewrite and leaves the row.
A kind that is not a display label returns without a write.
A display that is missing, empty, or not a string is history_rewrite.
A display that is not two ASCII letter words is history_rewrite.
A name-is-proof bit that is missing, not a bool, or not false is
history_rewrite.
A readable bit that is not true is history_rewrite.
A local bit that is missing, not a bool, or not true is history_rewrite.
A result that replaces the canonical name is history_rewrite.
A result that hides the identity is history_rewrite.
A bad canonical, a bad label, a replacement of the canonical name, a
hidden identity, a dishonest flag, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not register a name.
It does not read, write, or generate a private key.
"""

from __future__ import annotations

import sqlite3

from sprawl_display_label import (
    ObservationError,
    check_display_label,
)

_TABLE = "live_display_label"
_KIND = "display_label"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "replaces_canonical",
    "avatar_hides_identity",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_display_label (
    kind TEXT NOT NULL,
    canonical_name_display TEXT NOT NULL,
    name_is_proof INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    local_only INTEGER NOT NULL,
    PRIMARY KEY (kind, canonical_name_display)
)
"""

_INSERT = """
INSERT INTO live_display_label (
    kind, canonical_name_display, name_is_proof, readable, local_only
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, canonical_name_display, name_is_proof, readable, local_only
FROM live_display_label
WHERE kind = ? AND canonical_name_display = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_display_label table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_display_label_no_update",
        """
        CREATE TRIGGER live_display_label_no_update
        BEFORE UPDATE ON live_display_label
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_display_label_no_delete",
        """
        CREATE TRIGGER live_display_label_no_delete
        BEFORE DELETE ON live_display_label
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


def _two_words(display: str) -> None:
    parts = display.split(" ")
    if len(parts) != 2:
        raise ObservationError("history_rewrite")
    for part in parts:
        if part == "" or not part.isascii() or not part.isalpha():
            raise ObservationError("history_rewrite")


def _claim_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    display = _text(accepted, "canonical_name_display")
    name_is_proof = _bool_bit(accepted, "name_is_proof")
    readable = _bool_bit(accepted, "readable")
    local_only = _bool_bit(accepted, "local_only")
    _two_words(display)
    if name_is_proof is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    if local_only is not True:
        raise ObservationError("history_rewrite")
    return (kind, display, 0, 1, 1)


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


def store_display_label(
    conn: sqlite3.Connection,
    *,
    canonical_display: object,
    display_label: object,
    presentation_name: object,
    avatar_name: object = None,
    replaces_canonical: object = False,
    avatar_hides_identity: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same display does not write again."""
    accepted = check_display_label(
        canonical_display=canonical_display,
        display_label=display_label,
        presentation_name=presentation_name,
        avatar_name=avatar_name,
        replaces_canonical=replaces_canonical,
        avatar_hides_identity=avatar_hides_identity,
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
