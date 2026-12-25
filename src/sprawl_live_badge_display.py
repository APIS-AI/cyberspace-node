"""Store one live badge-display claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_badge_display accepts it.
This module does not copy those rules.
The row records the kind, the folded key, the display, the authoritative
name, that the name is not proof, that the row is readable, and that
continuity is unchanged.
The check returns the display, the key, the authoritative name, and the
continuity bit, so those stay on the row.
The separate badge and overlay stay off the row.
The login-uses-badge flag stays off the row.
The rewrites-display flag stays off the row.
The refreshed flag stays off the row.
Uniqueness is the canonical name.
Case variants share one key.
The first display and the first authoritative name for that key stay.
The same claim does not write again.
A different display for that key is history_rewrite and leaves the row.
A different authoritative name for that key is history_rewrite and
leaves the row.
A later badge, a dropped badge, or a different overlay is a different
authoritative name.
A key that is not that display in lower case is history_rewrite.
An authoritative name that is not that display, that display followed
by one word, a badge before that display, or a badge before that
display followed by one word, is history_rewrite.
A continuity bit that is not true is history_rewrite.
A different continuity bit, name-is-proof bit, or readable bit on that
row is history_rewrite and leaves the row.
A kind that is not a badge display returns without a write.
A display that is missing, empty, or not a string is history_rewrite.
A display that is not two ASCII letter words is history_rewrite.
A key that is missing, empty, or not a string is history_rewrite.
An authoritative name that is missing, empty, or not a string is
history_rewrite.
A name-is-proof bit that is missing, not a bool, or not false is
history_rewrite.
A readable bit that is not true is history_rewrite.
A continuity bit that is missing or not a bool is history_rewrite.
A result that uses the badge to log in is history_rewrite.
A result that rewrites the display is history_rewrite.
A result that is not refreshed is history_rewrite.
A bad canonical, a bad overlay, a bad badge, a login badge, a rewritten
display, a stale display, a dishonest flag, and a hold of SOL stay off
the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not register a name.
It does not read, write, or generate a private key.
A badge does not change continuity.
"""

from __future__ import annotations

import sqlite3

from sprawl_badge_display import (
    ObservationError,
    check_badge_display,
)

_TABLE = "live_badge_display"
_KIND = "badge_display"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "login_uses_badge",
    "rewrites_display",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_badge_display (
    kind TEXT NOT NULL,
    canonical_name_key TEXT NOT NULL,
    canonical_name_display TEXT NOT NULL,
    authoritative_display_name TEXT NOT NULL,
    name_is_proof INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    continuity_unchanged INTEGER NOT NULL,
    PRIMARY KEY (kind, canonical_name_key)
)
"""

_INSERT = """
INSERT INTO live_badge_display (
    kind, canonical_name_key, canonical_name_display,
    authoritative_display_name, name_is_proof, readable,
    continuity_unchanged
) VALUES (?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, canonical_name_key, canonical_name_display,
    authoritative_display_name, name_is_proof, readable,
    continuity_unchanged
FROM live_badge_display
WHERE kind = ? AND canonical_name_key = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_badge_display table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_badge_display_no_update",
        """
        CREATE TRIGGER live_badge_display_no_update
        BEFORE UPDATE ON live_badge_display
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_badge_display_no_delete",
        """
        CREATE TRIGGER live_badge_display_no_delete
        BEFORE DELETE ON live_badge_display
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
    if "refreshed" in accepted and accepted["refreshed"] is not True:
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


def _one_word(value: str) -> bool:
    return (
        value != ""
        and " " not in value
        and value.isascii()
        and value.isalpha()
    )


def _authoritative(display: str, shown: str) -> None:
    if shown == display:
        return
    marker = " " + display + " "
    last = shown.rfind(marker)
    if last > 0 and _one_word(shown[last + len(marker):]):
        return
    tail = " " + display
    if shown.endswith(tail) and shown[: -len(tail)] != "":
        return
    head = display + " "
    if shown.startswith(head) and _one_word(shown[len(head):]):
        return
    raise ObservationError("history_rewrite")


def _claim_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    display = _text(accepted, "canonical_name_display")
    folded = _text(accepted, "canonical_name_key")
    shown = _text(accepted, "authoritative_display_name")
    name_is_proof = _bool_bit(accepted, "name_is_proof")
    readable = _bool_bit(accepted, "readable")
    continuity = _bool_bit(accepted, "continuity_unchanged")
    _two_words(display)
    if folded != display.lower():
        raise ObservationError("history_rewrite")
    _authoritative(display, shown)
    if name_is_proof is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    if continuity is not True:
        raise ObservationError("history_rewrite")
    return (kind, folded, display, shown, 0, 1, 1)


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


def store_badge_display(
    conn: sqlite3.Connection,
    *,
    canonical_display: object,
    overlay: object = None,
    badge: object = None,
    login_uses_badge: object = False,
    rewrites_display: object = False,
    refreshed: object = True,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same claim does not write again."""
    accepted = check_badge_display(
        canonical_display=canonical_display,
        overlay=overlay,
        badge=badge,
        login_uses_badge=login_uses_badge,
        rewrites_display=rewrites_display,
        refreshed=refreshed,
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
