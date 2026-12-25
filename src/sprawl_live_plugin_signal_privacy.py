"""Store one live plugin-signal-privacy claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_plugin_signal_privacy accepts it.
This module does not copy those rules.
The row records the kind, the classification, that the signal is delivered,
that the body is not stored, and that the row is readable.
The check returns the classification, the delivered bit, and the
body-stored bit, so those stay on the row.
The signal, the privacy input, the permission, the permission bit, a
private dump, and a relaxed baseline stay off the row.
Uniqueness is the classification.
The same classification does not write again.
A false flag does not change the row.
A different signal with the same classification is the same row.
A different permission with the same classification is the same row.
A different classification is another row.
A structural claim, an identity-visible claim, and a high-privilege claim
are three rows.
A bad signal is not a row.
A bad privacy is not a row.
A bad permission is not a row.
A missing permission is not a row.
A relaxed baseline is not a row.
A private dump is not a row.
A different delivered bit for that classification is history_rewrite and
leaves the row.
A different body-stored bit for that classification is history_rewrite and
leaves the row.
A different readable bit for that classification is history_rewrite and
leaves the row.
A kind that is not plugin signal privacy returns without a write.
A classification that is missing, not a string, empty, or not one of the
three classifications is history_rewrite.
A delivered bit that is missing, not a bool, or not true is history_rewrite.
A body-stored bit that is missing, not a bool, or not false is
history_rewrite.
A readable bit that is not true is history_rewrite.
A result that names a signal, a privacy input, a permission, a permission
bit, a private dump, or a relaxed baseline is history_rewrite.
A bad signal, a bad privacy, a bad permission, a denied permission, a
relaxed baseline, a private dump, a dishonest flag, and a hold of SOL stay
off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not subscribe and it does not deliver a payload.
It does not store a body.
It does not store a private key.
It does not read, write, or generate a private key.
A signal is classified.
Delivery does not store the body.
A baseline is not relaxed.
A private dump is refused.
Permission is required.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_signal_privacy import (
    ObservationError,
    check_plugin_signal_privacy,
)

_TABLE = "live_plugin_signal_privacy"
_KIND = "plugin_signal_privacy"
_CLASSES = ("structural", "identity_visible", "high_privilege")
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "signal",
    "privacy",
    "permission",
    "has_permission",
    "dumps_private",
    "relaxes_baseline",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_signal_privacy (
    kind TEXT NOT NULL,
    classification TEXT NOT NULL,
    delivered INTEGER NOT NULL,
    body_stored INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, classification)
)
"""

_INSERT = """
INSERT INTO live_plugin_signal_privacy (
    kind, classification, delivered, body_stored, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, classification, delivered, body_stored, readable
FROM live_plugin_signal_privacy
WHERE kind = ? AND classification = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_signal_privacy table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_signal_privacy_no_update",
        """
        CREATE TRIGGER live_plugin_signal_privacy_no_update
        BEFORE UPDATE ON live_plugin_signal_privacy
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_signal_privacy_no_delete",
        """
        CREATE TRIGGER live_plugin_signal_privacy_no_delete
        BEFORE DELETE ON live_plugin_signal_privacy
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


def _privacy_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    classification = accepted.get("classification")
    if type(classification) is not str or classification not in _CLASSES:
        raise ObservationError("history_rewrite")
    delivered = _bool_bit(accepted, "delivered")
    if delivered is not True:
        raise ObservationError("history_rewrite")
    body_stored = _bool_bit(accepted, "body_stored")
    if body_stored is not False:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        classification,
        1,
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


def store_plugin_signal_privacy(
    conn: sqlite3.Connection,
    *,
    signal: object,
    privacy: object,
    permission: object,
    has_permission: object,
    dumps_private: object = False,
    relaxes_baseline: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same classification does not write again."""
    accepted = check_plugin_signal_privacy(
        signal=signal,
        privacy=privacy,
        permission=permission,
        has_permission=has_permission,
        dumps_private=dumps_private,
        relaxes_baseline=relaxes_baseline,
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
