"""Store one live plugin datastream after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin datastream is written only after check_plugin_datastream
accepts it.
This module does not copy those rules.
The check returns kind plugin_datastream, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin sound publish row.
The check has an action_id.
The subject the check returns is the action, the target, the peer, the
stream, the relay mode, the stream kind, the status, the ttl, and the
idempotency key.
This store does not add a node id or a user id.
This store does not open, list, or revoke a stream.
It does not call check_plugin_sound_publish.
That reading is already stored.
It is not this datastream.
One reading is one action, one target, one peer, one stream, one relay
mode, one stream kind, one status, one ttl, and one idempotency key.
Uniqueness is action_id, target_identity_id, peer_identity_id, stream_id,
relay_mode, stream_kind, status, request_ttl_seconds, and idempotency_key.
The same reading does not write again.
Another action, target, peer, stream, mode, kind, status, ttl, or key is
another row.
A primary key on those nine is fine.
An omitted ttl stores NULL.
SQLite stores that ttl as INTEGER and NULL.
relay_bypass is true only when the action is a request and the mode is
direct, prefer_direct, force_direct, or bypass_relay.
relay_bypass stays on the row as 0 or 1.
It is not a second key.
A different bypass bit for the same mode is history_rewrite and leaves
the row.
A missing bypass bit still records that derived bit.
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
opens, joins, and metadata_read stay off the row.
They are false on an accepted reading.
holds_sol, writes_balance, routes_sol, and stored stay off the row.
A missing one of those still records the row.
One that is not false is history_rewrite.
A string subclass of one of them is history_rewrite.
metadata is an input.
It is not on the result.
A result that names it, and the value is not false, is history_rewrite.
A false one still records the row and stays off it.
The return leaves that false metadata off.
A result that names a balance, an internal economy, plugin object semantics,
or a fee is history_rewrite when that value is not false.
A false closed flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not open a stream, does not list one, and does not revoke one.
It does not join.
It does not store metadata or a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_datastream import (
    ObservationError,
    check_plugin_datastream,
)

_TABLE = "live_plugin_datastream"
_KIND = "plugin_datastream"
_PERMISSION = "datastreams.user_to_user"
_SCOPE = "session"
_ACTIONS = frozenset({
    "user.datastream.request",
    "user.datastream.list",
    "user.datastream.revoke",
})
_DIRECT = frozenset({"direct", "prefer_direct", "force_direct", "bypass_relay"})
_REQUEST_MODES = frozenset({"auto"}) | _DIRECT
_KINDS = frozenset({"", "global.messaging"})
_LIST_STATUS = frozenset({"", "active"})
_KEY_CHARS = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._:-"
)
_OFF = (
    "opens",
    "joins",
    "metadata_read",
    "metadata",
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
CREATE TABLE IF NOT EXISTS live_plugin_datastream (
    kind TEXT NOT NULL,
    action_id TEXT NOT NULL,
    target_identity_id TEXT NOT NULL,
    peer_identity_id TEXT NOT NULL,
    stream_id TEXT NOT NULL,
    relay_mode TEXT NOT NULL,
    stream_kind TEXT NOT NULL,
    status TEXT NOT NULL,
    request_ttl_seconds INTEGER,
    idempotency_key TEXT NOT NULL,
    relay_bypass INTEGER NOT NULL,
    delegable INTEGER NOT NULL,
    permission_id TEXT NOT NULL,
    scope TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (
        action_id,
        target_identity_id,
        peer_identity_id,
        stream_id,
        relay_mode,
        stream_kind,
        status,
        request_ttl_seconds,
        idempotency_key
    )
)
"""

_INSERT = """
INSERT INTO live_plugin_datastream (
    kind,
    action_id,
    target_identity_id,
    peer_identity_id,
    stream_id,
    relay_mode,
    stream_kind,
    status,
    request_ttl_seconds,
    idempotency_key,
    relay_bypass,
    delegable,
    permission_id,
    scope,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    action_id,
    target_identity_id,
    peer_identity_id,
    stream_id,
    relay_mode,
    stream_kind,
    status,
    request_ttl_seconds,
    idempotency_key,
    relay_bypass,
    delegable,
    permission_id,
    scope,
    accepted,
    readable
FROM live_plugin_datastream
WHERE action_id = ?
  AND target_identity_id = ?
  AND peer_identity_id = ?
  AND stream_id = ?
  AND relay_mode = ?
  AND stream_kind = ?
  AND status = ?
  AND request_ttl_seconds IS ?
  AND idempotency_key = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_datastream table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_datastream_no_update",
        """
        CREATE TRIGGER live_plugin_datastream_no_update
        BEFORE UPDATE ON live_plugin_datastream
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_datastream_no_delete",
        """
        CREATE TRIGGER live_plugin_datastream_no_delete
        BEFORE DELETE ON live_plugin_datastream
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


def _ttl(accepted: dict[str, object]) -> object:
    if "request_ttl_seconds" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["request_ttl_seconds"]
    if value is None:
        return None
    if type(value) is not int:
        raise ObservationError("history_rewrite")
    if value < 60 or value > 86400:
        raise ObservationError("history_rewrite")
    return value


def _bypass(accepted: dict[str, object], want: bool) -> int:
    if "relay_bypass" not in accepted:
        return 1 if want else 0
    value = accepted["relay_bypass"]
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


def _subject(accepted: dict[str, object]) -> tuple[object, ...]:
    action = _plain(accepted, "action_id")
    if action not in _ACTIONS:
        raise ObservationError("history_rewrite")
    target = _plain(accepted, "target_identity_id")
    peer = _plain(accepted, "peer_identity_id")
    stream = _plain(accepted, "stream_id")
    mode = _plain(accepted, "relay_mode")
    kind = _plain(accepted, "stream_kind")
    status = _plain(accepted, "status")
    if action == "user.datastream.request":
        if target == "" or peer != "" or stream != "" or status != "":
            raise ObservationError("history_rewrite")
        if mode not in _REQUEST_MODES or kind not in _KINDS:
            raise ObservationError("history_rewrite")
        direct = mode in _DIRECT
    elif action == "user.datastream.list":
        if target != "" or stream != "" or mode != "" or kind != "":
            raise ObservationError("history_rewrite")
        if status not in _LIST_STATUS:
            raise ObservationError("history_rewrite")
        direct = False
    else:
        if stream == "" or target != "" or peer != "" or mode != "" or kind != "" or status != "":
            raise ObservationError("history_rewrite")
        direct = False
    return (
        action,
        target,
        peer,
        stream,
        mode,
        kind,
        status,
        _ttl(accepted),
        _idempotency(accepted),
        _bypass(accepted, direct),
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
    (
        action,
        target,
        peer,
        stream,
        mode,
        kind,
        status,
        ttl,
        key,
        bypass,
    ) = _subject(accepted)
    return (
        _row_kind(accepted),
        action,
        target,
        peer,
        stream,
        mode,
        kind,
        status,
        ttl,
        key,
        bypass,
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
    return conn.execute(_READ, key[1:10]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def _returned(accepted: dict[str, object]) -> dict[str, object]:
    if "metadata" in accepted and accepted["metadata"] is False:
        accepted.pop("metadata")
    return accepted


def store_plugin_datastream(
    conn: sqlite3.Connection,
    *,
    action_id: object,
    target_identity_id: object = "",
    peer_identity_id: object = "",
    stream_id: object = "",
    relay_mode: object = "auto",
    relay_bypass: object = False,
    stream_kind: object = "",
    status: object = "",
    request_ttl_seconds: object = None,
    idempotency_key: object = None,
    metadata: object = None,
    opens: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted datastream. The same reading does not write again."""
    accepted = check_plugin_datastream(
        action_id=action_id,
        target_identity_id=target_identity_id,
        peer_identity_id=peer_identity_id,
        stream_id=stream_id,
        relay_mode=relay_mode,
        relay_bypass=relay_bypass,
        stream_kind=stream_kind,
        status=status,
        request_ttl_seconds=request_ttl_seconds,
        idempotency_key=idempotency_key,
        metadata=metadata,
        opens=opens,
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
            return _returned(accepted)
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return _returned(accepted)
