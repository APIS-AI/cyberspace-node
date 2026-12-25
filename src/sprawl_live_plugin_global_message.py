"""Store one live plugin global message after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin global message is written only after check_plugin_global_message
accepts it.
This module does not copy those rules.
The check returns kind plugin_global_message, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin datastream row.
The check has an action_id.
The subject the check returns is the action, the stream, the peer, the
idempotency key, the limit, and unconsumed_only.
This store does not add a node id or a user id.
This store does not send, list, or mark mail.
It does not call check_plugin_datastream.
That reading is already stored.
It is not this message.
One reading is one action, one stream, one peer, one idempotency key, one
limit, and one unconsumed_only.
Uniqueness is action_id, stream_id, peer_identity_id, idempotency_key,
limit, and unconsumed_only.
The same reading does not write again.
Another action, stream, peer, key, limit, or unconsumed_only is another row.
A primary key on those six is fine.
A send stores NULL for the limit and for unconsumed_only.
SQLite stores those as INTEGER and NULL.
A list stores the limit the check returned, from 1 through 100.
An omitted list limit is 100.
unconsumed_only is true or false only on a list.
It stays on the row as NULL, 0, or 1.
It is part of the key.
body_encrypted is true only on a send.
It stays on the row as 0 or 1.
It is not a second key.
A different body bit for the same action is history_rewrite and leaves
the row.
A missing body bit still records that derived bit.
The ciphertext stays off the row.
delegable is true on an accepted reading.
It stays on the row as 1.
It is not a second key.
A missing delegable still records 1.
False, or a value that is not a bool, is history_rewrite.
permission_id and scope stay on the row and are not the key.
A different one of those for the same reading is history_rewrite and leaves
the row.
permission_id is datastreams.user_to_user.
scope is session.
A missing one of those still records that text.
action_id is part of the key.
A missing action_id is history_rewrite.
sends, lists, encrypts, joins, metadata_read, and mark_consumed stay off
the row.
They are false on an accepted reading.
holds_sol, writes_balance, routes_sol, and stored stay off the row.
A missing one of those still records the row.
One that is not false is history_rewrite.
A string subclass of one of them is history_rewrite.
metadata is an input.
It is not on the result.
A result that names it, and the value is not false, is history_rewrite.
A false one still records the row and stays off it.
A result that names a balance, an internal economy, plugin object semantics,
or a fee is history_rewrite when that value is not false.
A false closed flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not send mail, does not list mail, and does not mark mail.
It does not join.
It does not store the ciphertext, metadata, or a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_global_message import (
    ObservationError,
    check_plugin_global_message,
)

_TABLE = "live_plugin_global_message"
_KIND = "plugin_global_message"
_PERMISSION = "datastreams.user_to_user"
_SCOPE = "session"
_SEND = "global.message.send"
_LIST = "global.message.list"
_ACTIONS = frozenset({_SEND, _LIST})
_KEY_CHARS = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._:-"
)
_OFF = (
    "sends",
    "lists",
    "encrypts",
    "joins",
    "metadata_read",
    "metadata",
    "mark_consumed",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "stored",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_global_message (
    kind TEXT NOT NULL,
    action_id TEXT NOT NULL,
    stream_id TEXT NOT NULL,
    peer_identity_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    "limit" INTEGER,
    unconsumed_only INTEGER,
    body_encrypted INTEGER NOT NULL,
    delegable INTEGER NOT NULL,
    permission_id TEXT NOT NULL,
    scope TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (
        action_id,
        stream_id,
        peer_identity_id,
        idempotency_key,
        "limit",
        unconsumed_only
    )
)
"""

_INSERT = """
INSERT INTO live_plugin_global_message (
    kind,
    action_id,
    stream_id,
    peer_identity_id,
    idempotency_key,
    "limit",
    unconsumed_only,
    body_encrypted,
    delegable,
    permission_id,
    scope,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    action_id,
    stream_id,
    peer_identity_id,
    idempotency_key,
    "limit",
    unconsumed_only,
    body_encrypted,
    delegable,
    permission_id,
    scope,
    accepted,
    readable
FROM live_plugin_global_message
WHERE action_id = ?
  AND stream_id = ?
  AND peer_identity_id = ?
  AND idempotency_key = ?
  AND "limit" IS ?
  AND unconsumed_only IS ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_global_message table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_global_message_no_update",
        """
        CREATE TRIGGER live_plugin_global_message_no_update
        BEFORE UPDATE ON live_plugin_global_message
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_global_message_no_delete",
        """
        CREATE TRIGGER live_plugin_global_message_no_delete
        BEFORE DELETE ON live_plugin_global_message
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
    for name in _OFF:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _row_kind(accepted: dict[str, object]) -> str:
    if "kind" not in accepted:
        return _KIND
    value = accepted["kind"]
    if type(value) is not str or value != _KIND:
        raise ObservationError("history_rewrite")
    return _KIND


def _plain(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value != value.strip():
        raise ObservationError("history_rewrite")
    return value


def _idempotency(accepted: dict[str, object]) -> str:
    value = _plain(accepted, "idempotency_key")
    if len(value) > 128 or any(ch not in _KEY_CHARS for ch in value):
        raise ObservationError("history_rewrite")
    return value


def _body(accepted: dict[str, object], want: bool) -> int:
    if "body_encrypted" not in accepted:
        return 1 if want else 0
    value = accepted["body_encrypted"]
    if type(value) is not bool or value is not want:
        raise ObservationError("history_rewrite")
    return 1 if want else 0


def _delegable(accepted: dict[str, object]) -> int:
    if "delegable" not in accepted:
        return 1
    value = accepted["delegable"]
    if type(value) is not bool or value is not True:
        raise ObservationError("history_rewrite")
    return 1


def _window(accepted: dict[str, object], action: str) -> tuple[object, object, bool]:
    if "limit" not in accepted or "unconsumed_only" not in accepted:
        raise ObservationError("history_rewrite")
    limit = accepted["limit"]
    unread = accepted["unconsumed_only"]
    if action == _SEND:
        if limit is not None or unread is not None:
            raise ObservationError("history_rewrite")
        return (None, None, True)
    if type(limit) is not int or limit < 1 or limit > 100:
        raise ObservationError("history_rewrite")
    if type(unread) is not bool:
        raise ObservationError("history_rewrite")
    return (limit, 1 if unread else 0, False)


def _subject(accepted: dict[str, object]) -> tuple[object, ...]:
    action = _plain(accepted, "action_id")
    if action not in _ACTIONS:
        raise ObservationError("history_rewrite")
    stream = _plain(accepted, "stream_id")
    peer = _plain(accepted, "peer_identity_id")
    key = _idempotency(accepted)
    limit, unread, body_want = _window(accepted, action)
    if action == _SEND:
        if stream == "" or peer != "":
            raise ObservationError("history_rewrite")
    elif stream != "":
        raise ObservationError("history_rewrite")
    return (
        action,
        stream,
        peer,
        key,
        limit,
        unread,
        _body(accepted, body_want),
    )


def _label(accepted: dict[str, object], field: str, want: str) -> str:
    if field not in accepted:
        return want
    value = accepted[field]
    if type(value) is not str or value != want:
        raise ObservationError("history_rewrite")
    return want


def _accepted_bit(accepted: dict[str, object]) -> int:
    if "accepted" not in accepted:
        return 1
    value = accepted["accepted"]
    if type(value) is not bool or value is not True:
        raise ObservationError("history_rewrite")
    return 1


def _readable(accepted: dict[str, object]) -> int:
    if "readable" not in accepted:
        return 1
    value = accepted["readable"]
    if type(value) is not bool or value is not True:
        raise ObservationError("history_rewrite")
    return 1


def _table_key(accepted: dict[str, object]) -> tuple[object, ...]:
    action, stream, peer, key, limit, unread, body = _subject(accepted)
    return (
        _row_kind(accepted),
        action,
        stream,
        peer,
        key,
        limit,
        unread,
        body,
        _delegable(accepted),
        _label(accepted, "permission_id", _PERMISSION),
        _label(accepted, "scope", _SCOPE),
        _accepted_bit(accepted),
        _readable(accepted),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:7]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_plugin_global_message(
    conn: sqlite3.Connection,
    *,
    action_id: object,
    stream_id: object = "",
    body_encrypted: object = "",
    peer_identity_id: object = "",
    idempotency_key: object = None,
    metadata: object = None,
    mark_consumed: object = None,
    limit: object = None,
    unconsumed_only: object = None,
    encrypts: object = False,
    sends: object = False,
    lists: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted message. The same reading does not write again."""
    accepted = check_plugin_global_message(
        action_id=action_id,
        stream_id=stream_id,
        body_encrypted=body_encrypted,
        peer_identity_id=peer_identity_id,
        idempotency_key=idempotency_key,
        metadata=metadata,
        mark_consumed=mark_consumed,
        limit=limit,
        unconsumed_only=unconsumed_only,
        encrypts=encrypts,
        sends=sends,
        lists=lists,
        joins=joins,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _table_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
