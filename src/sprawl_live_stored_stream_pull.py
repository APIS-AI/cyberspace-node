"""Store one live stored-stream pull after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A stored pull is written only after pull_stored_stream accepts it.
This module does not copy those rules.
The check returns kind stream_pull and stored false.
It does not return an accepted bit or a readable bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the stream pull row.
The table is live_stored_stream_pull.
This is not live_stream_pull.
This store does not call that store.
room_messages and room.on_message read the room-message log.
positions and object.on_position_change read spatial_positions.
The room-message page is not replaced.
The position row is not rewritten.
auth_proof is not a stream field.
Position metadata stays off the card.
The version of a position is the card.
updated_at is not the version.
A stored position does not keep a tick count, so a changed card
returns skipped null.
A missing object position is position_missing.
Any other stream is stream_not_stored.
The subject the check returns is the family, the name, the scope, the
fidelity, the cursor, the item ids, unchanged, skipped, and has_more.
This store does not add a node id or a user id.
One reading is one family, one name, one scope, one fidelity, one cursor,
one item-id list, one unchanged bit, one skipped count, and one has_more bit.
Uniqueness is family, name, scope, fidelity, cursor_kind, cursor_id,
item_ids, unchanged, skipped, and has_more.
The same reading does not write again.
Another one of those is another row.
A primary key on those ten is fine.
skipped is NULL when a stored position card changed.
SQLite stores that as INTEGER and NULL.
It stays on the row as NULL or an integer from 0 upward.
It is part of the key.
NULL sorts before numbers.
cursor_kind is id, boundary, or version.
cursor_id is the event id, the empty text of a now boundary, or the version.
item_ids is a JSON list of the recover event ids, in page order.
A latest card has no event id.
Its item_ids are [].
The message body and the position card stay off the row.
The return keeps the page the check returned.
auth_proof and position metadata stay off the return because the check
left them off.
An extra cursor key stays off the row.
The return keeps it when the check returned it.
unchanged and has_more stay on the row as 0 or 1.
They are part of the key.
fidelity is latest or recover.
It is part of the key.
scope is the cursor scope the check returned.
It is not stripped.
An internal space stays.
Surrounding spaces stay.
predicted and holds_sol stay off the row.
They are false on an accepted reading.
A missing one of those still records the row.
One that is not false is history_rewrite.
A string subclass of one of them is history_rewrite.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not join.
It does not store a body, a card, or a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import json
import sqlite3

from sprawl_stored_stream_pull import pull_stored_stream
from sprawl_stream_fidelity import (
    FEATURE_CHANNELS,
    LATEST,
    PLUGIN_SIGNALS,
    RECOVER,
    ObservationError,
)
from sprawl_stream_pull import PullError

_TABLE = "live_stored_stream_pull"
_KIND = "stream_pull"
_FAMILIES = ("feature_channel", "plugin_signal", "user_datastream")
_CURSOR_KINDS = frozenset({"id", "boundary", "version"})

_OFF = (
    "predicted",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "stored",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
    "ghost",
    "wake_interval",
    "requested",
    "count_retained",
    "start_at_now",
    "limit",
    "events",
    "card",
    "cursor",
    "subscribes",
    "joins",
    "stores",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_stored_stream_pull (
    kind TEXT NOT NULL,
    family TEXT NOT NULL,
    name TEXT NOT NULL,
    scope TEXT NOT NULL,
    fidelity TEXT NOT NULL,
    cursor_kind TEXT NOT NULL,
    cursor_id TEXT NOT NULL,
    item_ids TEXT NOT NULL,
    unchanged INTEGER NOT NULL,
    skipped INTEGER,
    has_more INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (
        family,
        name,
        scope,
        fidelity,
        cursor_kind,
        cursor_id,
        item_ids,
        unchanged,
        skipped,
        has_more
    )
)
"""

_INSERT = """
INSERT INTO live_stored_stream_pull (
    kind,
    family,
    name,
    scope,
    fidelity,
    cursor_kind,
    cursor_id,
    item_ids,
    unchanged,
    skipped,
    has_more,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    family,
    name,
    scope,
    fidelity,
    cursor_kind,
    cursor_id,
    item_ids,
    unchanged,
    skipped,
    has_more,
    accepted,
    readable
FROM live_stored_stream_pull
WHERE family = ?
  AND name = ?
  AND scope = ?
  AND fidelity = ?
  AND cursor_kind = ?
  AND cursor_id = ?
  AND item_ids = ?
  AND unchanged = ?
  AND skipped IS ?
  AND has_more = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_stored_stream_pull table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_stored_stream_pull_no_update",
        """
        CREATE TRIGGER live_stored_stream_pull_no_update
        BEFORE UPDATE ON live_stored_stream_pull
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_stored_stream_pull_no_delete",
        """
        CREATE TRIGGER live_stored_stream_pull_no_delete
        BEFORE DELETE ON live_stored_stream_pull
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


def _bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 1
    value = accepted[field]
    if type(value) is not bool or value is not True:
        raise ObservationError("history_rewrite")
    return 1


def _family(accepted: dict[str, object]) -> str:
    if "family" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["family"]
    if not isinstance(value, str) or value not in _FAMILIES:
        raise ObservationError("history_rewrite")
    return value


def _name(family: str, accepted: dict[str, object]) -> str:
    if "name" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["name"]
    if not isinstance(value, str) or value == "":
        raise ObservationError("history_rewrite")
    if family == "plugin_signal" and value not in PLUGIN_SIGNALS:
        raise ObservationError("history_rewrite")
    return value


def _fidelity(family: str, name: str, accepted: dict[str, object]) -> str:
    if "fidelity" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["fidelity"]
    if type(value) is not str or value not in (RECOVER, LATEST):
        raise ObservationError("history_rewrite")
    if family == "plugin_signal":
        want = PLUGIN_SIGNALS[name]
    elif family == "feature_channel" and name in FEATURE_CHANNELS:
        want = FEATURE_CHANNELS[name]
    else:
        return value
    if value != want:
        raise ObservationError("history_rewrite")
    return value


def _flag(accepted: dict[str, object], field: str) -> bool:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return value


def _skipped(accepted: dict[str, object], fidelity: str, unchanged: bool) -> object:
    if "skipped" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["skipped"]
    if value is None:
        if fidelity != LATEST or unchanged or accepted.get("has_more") is not False:
            raise ObservationError("history_rewrite")
        return None
    if type(value) is not int or value < 0:
        raise ObservationError("history_rewrite")
    if unchanged and value != 0:
        raise ObservationError("history_rewrite")
    if fidelity == RECOVER and value != 0:
        raise ObservationError("history_rewrite")
    return value


def _ids(accepted: dict[str, object], fidelity: str, unchanged: bool) -> list[str]:
    if "items" not in accepted:
        raise ObservationError("history_rewrite")
    items = accepted["items"]
    if type(items) is not list:
        raise ObservationError("history_rewrite")
    if unchanged and items:
        raise ObservationError("history_rewrite")
    if fidelity == LATEST:
        if unchanged:
            return []
        if len(items) != 1 or not isinstance(items[0], dict):
            raise ObservationError("history_rewrite")
        card = items[0]
        if "predicted" in card or "ghost" in card:
            raise ObservationError("history_rewrite")
        return []
    ids: list[str] = []
    seen: set[str] = set()
    for item in items:
        if type(item) is not dict or set(item) != {"id", "body"}:
            raise ObservationError("history_rewrite")
        if "predicted" in item or "ghost" in item:
            raise ObservationError("history_rewrite")
        body = item["body"]
        if isinstance(body, dict) and ("predicted" in body or "ghost" in body):
            raise ObservationError("history_rewrite")
        event_id = item["id"]
        if not isinstance(event_id, str) or event_id == "" or event_id in seen:
            raise ObservationError("history_rewrite")
        seen.add(event_id)
        ids.append(event_id)
    return ids


def _cursor(
    accepted: dict[str, object],
    fidelity: str,
    ids: list[str],
) -> tuple[str, str, str]:
    if "next_cursor" not in accepted:
        raise ObservationError("history_rewrite")
    cursor = accepted["next_cursor"]
    if not isinstance(cursor, dict):
        raise ObservationError("history_rewrite")
    scope = cursor.get("scope")
    if not isinstance(scope, str) or scope.strip() == "":
        raise ObservationError("history_rewrite")
    if fidelity == LATEST:
        if "id" in cursor or "boundary" in cursor or "version" not in cursor:
            raise ObservationError("history_rewrite")
        version = cursor.get("version")
        if not isinstance(version, str) or version == "":
            raise ObservationError("history_rewrite")
        return "version", version, scope
    if "version" in cursor:
        raise ObservationError("history_rewrite")
    if cursor.get("boundary") == "now":
        if cursor.get("id") not in ("", None):
            raise ObservationError("history_rewrite")
        if ids:
            raise ObservationError("history_rewrite")
        return "boundary", "", scope
    event_id = cursor.get("id")
    if not isinstance(event_id, str) or event_id == "":
        raise ObservationError("history_rewrite")
    if ids and event_id != ids[-1]:
        raise ObservationError("history_rewrite")
    return "id", event_id, scope


def _subject(accepted: dict[str, object]) -> tuple[object, ...]:
    family = _family(accepted)
    name = _name(family, accepted)
    fidelity = _fidelity(family, name, accepted)
    unchanged = _flag(accepted, "unchanged")
    has_more = _flag(accepted, "has_more")
    if fidelity == LATEST and has_more:
        raise ObservationError("history_rewrite")
    if has_more and unchanged:
        raise ObservationError("history_rewrite")
    ids = _ids(accepted, fidelity, unchanged)
    if has_more and not ids:
        raise ObservationError("history_rewrite")
    skipped = _skipped(accepted, fidelity, unchanged)
    cursor_kind, cursor_id, scope = _cursor(accepted, fidelity, ids)
    if cursor_kind not in _CURSOR_KINDS:
        raise ObservationError("history_rewrite")
    return (
        family,
        name,
        scope,
        fidelity,
        cursor_kind,
        cursor_id,
        json.dumps(ids, ensure_ascii=False, separators=(",", ":")),
        1 if unchanged else 0,
        skipped,
        1 if has_more else 0,
    )


def _table_key(accepted: dict[str, object]) -> tuple[object, ...]:
    (
        family,
        name,
        scope,
        fidelity,
        cursor_kind,
        cursor_id,
        item_ids,
        unchanged,
        skipped,
        has_more,
    ) = _subject(accepted)
    return (
        _row_kind(accepted),
        family,
        name,
        scope,
        fidelity,
        cursor_kind,
        cursor_id,
        item_ids,
        unchanged,
        skipped,
        has_more,
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:11]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_stored_stream_pull(
    conn: sqlite3.Connection,
    *,
    family: object,
    name: object,
    scope: object,
    cursor: object = None,
    start_at_now: object = False,
    limit: object = None,
    requested: object = None,
) -> dict[str, object]:
    """Store one accepted stored pull. The same reading does not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise PullError("bad_store")
    accepted = pull_stored_stream(
        conn,
        family=family,
        name=name,
        scope=scope,
        cursor=cursor,
        start_at_now=start_at_now,
        limit=limit,
        requested=requested,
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
