"""Store one live runtime message claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_runtime_message accepts it.
This module does not copy those rules.
The check returns the accepted bit, the kind, and body_stored.
The kind on the result is the message kind, room or direct.
It is not the row kind.
The row kind is runtime_message.
The store does not treat room or direct as a foreign kind.
A returned kind of runtime_message is history_rewrite.
The check does not return stored.
A missing stored bit still records the row.
The row does not have a stored column.
The check does not return a readable bit.
That stays off the returned dict.
The row records the kind, the message kind, the body_stored bit, the
accepted bit, and that the row is readable.
The message kind column is message_kind.
The accepted bit is true.
Section 3 Message Routing is the runtime message claim.
Public room messages are persisted.
Direct messages are metadata only.
A readable direct body is not persisted.
Participant-authored messages require valid auth.
Plugin channels and cross-node streams are not this check.
Uniqueness is the message kind.
Room and direct are two rows.
The same kind does not write again.
Room is a row only when body_stored is true.
Direct is a row only when body_stored is false.
body_stored is on the row.
An empty kind or a kind that is not a string is kind_missing.
That is checked first.
A string subclass of an empty kind is kind_missing.
A body bit that is not exactly True and not exactly False is
dishonest_claim.
An auth bit that is not exactly True and not exactly False is
dishonest_claim.
A kind that is not room or direct is kind_unknown.
auth_valid false is auth_required.
It is not a row.
Room with body_stored false is room_not_persisted.
It is not a row.
Direct with body_stored true is body_persisted.
It is not a row.
The order is kind_missing, then dishonest_claim for the body bit, then
dishonest_claim for auth, then kind_unknown, then auth_required, then
room_not_persisted, then body_persisted.
A bad body bit is dishonest_claim even when the kind is unknown and even
when auth is bad.
An unknown kind with auth false is kind_unknown, not auth_required.
Room with auth false is auth_required, not room_not_persisted.
Direct with auth false and a stored body is auth_required, not
body_persisted.
The check uses isinstance on the kind.
A string subclass is a string for the check.
A string subclass of room or direct passes the check, and the returned
kind is that subclass.
A returned kind that is a string subclass is history_rewrite.
It is not a row.
The store does not add a stricter input rule.
A string subclass of an unknown kind is kind_unknown.
The check returns the kind it was given and body_stored equal to the
body bit it was given.
A returned kind that is missing, not a string, empty, a string subclass,
or not room or direct is history_rewrite.
A returned body_stored that is missing, not a bool, or a bool that does
not match the kind is history_rewrite.
Room requires true.
Direct requires false.
There is no separate injected row kind on this result.
Changing the result kind to another word, including runtime_message, is
history_rewrite.
It does not return without a write.
A plain kind of room is the room row.
A plain kind of direct is the direct row.
An accepted bit that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is false still records the row.
A stored bit that is not a bool returns without a write.
A different accepted bit for that message kind is history_rewrite and
leaves the row.
A different readable bit for that message kind is history_rewrite and
leaves the row.
A different body_stored bit for that message kind is history_rewrite and
leaves the row.
A result that names a balance, a SOL hold, a written balance, a routed
balance, an internal economy, plugin object semantics, or a fee is
history_rewrite when that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a closed flag on the result is history_rewrite.
auth_valid and the input body bit on the result stay off the row.
A missing kind, a dishonest claim, an unknown kind, missing auth, a room
that does not persist, and a direct body that is stored write nothing.
A hold of SOL, a written balance, and a routed balance write nothing
when the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not store a message.
It does not store a private key.
The claim is readable.
The kind is one section 3 message kind.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_runtime_message import (
    ObservationError,
    check_runtime_message,
)

_TABLE = "live_runtime_message"
_KIND = "runtime_message"
_MESSAGE_KINDS = frozenset({"room", "direct"})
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
CREATE TABLE IF NOT EXISTS live_runtime_message (
    kind TEXT NOT NULL,
    message_kind TEXT NOT NULL,
    body_stored INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, message_kind)
)
"""

_INSERT = """
INSERT INTO live_runtime_message (
    kind, message_kind, body_stored, accepted, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, message_kind, body_stored, accepted, readable
FROM live_runtime_message
WHERE kind = ? AND message_kind = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_runtime_message table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_runtime_message_no_update",
        """
        CREATE TRIGGER live_runtime_message_no_update
        BEFORE UPDATE ON live_runtime_message
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_runtime_message_no_delete",
        """
        CREATE TRIGGER live_runtime_message_no_delete
        BEFORE DELETE ON live_runtime_message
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


def _message_shape(accepted: dict[str, object]) -> tuple[str, int]:
    message_kind = accepted.get("kind")
    if type(message_kind) is not str or message_kind not in _MESSAGE_KINDS:
        raise ObservationError("history_rewrite")
    body = accepted.get("body_stored")
    if type(body) is not bool:
        raise ObservationError("history_rewrite")
    if message_kind == "room" and body is not True:
        raise ObservationError("history_rewrite")
    if message_kind == "direct" and body is not False:
        raise ObservationError("history_rewrite")
    return message_kind, 1 if body else 0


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


def store_runtime_message(
    conn: sqlite3.Connection,
    *,
    kind: object,
    stores_readable_body: object,
    auth_valid: object,
) -> dict[str, object]:
    """Store one accepted message kind. The same kind does not write again."""
    accepted = check_runtime_message(
        kind=kind,
        stores_readable_body=stores_readable_body,
        auth_valid=auth_valid,
    )
    message_kind, body_bit = _message_shape(accepted)
    for name in ("stored", "readable"):
        if name in accepted and type(accepted[name]) is not bool:
            return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    if "readable" in accepted and accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    key = (
        _KIND,
        message_kind,
        body_bit,
        1,
        1,
    )
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
