"""Store one live plugin sound ask after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin sound ask is written only after check_plugin_sound_publish
accepts it.
This module does not copy those rules.
The check returns kind plugin_sound_publish, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin artifact list row.
The check has a source.
The subject the check returns is the source, the mode, and the point.
This store does not add a node id or a user id.
This store does not publish the sound and does not list who can hear.
Who can hear stays in sprawl_chat_reach.py.
It does not call check_plugin_artifact_list.
That reading is already stored.
It is not this sound ask.
One reading is one source, one mode, and one point.
Uniqueness is source, mode, x, y, and z.
The same reading does not write again.
Another source, mode, or coordinate is another row.
A primary key on those five is fine.
An unplaced ask stores empty coordinates.
SQLite stores those coordinates as REAL and NULL.
placed is true only when all three coordinates are present.
placed stays on the row as 0 or 1.
It is not a second key.
A different placed bit for the same point is history_rewrite and leaves the row.
action_id, permission_id, and scope stay on the row and are not the key.
A different one of those for the same reading is history_rewrite and leaves
the row.
action_id is sound.publish.
permission_id is sound.publish.
scope is session.
A missing one of those still records that text.
published, hears, delegable, joins, and separate_grant stay off the row.
They are false on an accepted reading.
holds_sol, writes_balance, routes_sol, and stored stay off the row.
A missing one of those still records the row.
One that is not false is history_rewrite.
A string subclass of one of them is history_rewrite.
enabled, stores, delegates, and publishes are inputs.
They are not on the result.
A result that names one of them, and the value is not false, is
history_rewrite.
A false one still records the row and stays off it.
The return leaves that false flag off.
A result that names a balance, an internal economy, plugin object semantics,
or a fee is history_rewrite when that value is not false.
A false closed flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not publish, does not join, and does not store the sound.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_sound_publish import (
    ObservationError,
    check_plugin_sound_publish,
)

_TABLE = "live_plugin_sound_publish"
_KIND = "plugin_sound_publish"
_ACTION = "sound.publish"
_PERMISSION = "sound.publish"
_SCOPE = "session"
_SOURCES = frozenset({"voice", "stream", "user_sound", "plugin"})
_MODES = frozenset({"whisper", "say", "shout"})
_OFF = (
    "published",
    "hears",
    "delegable",
    "joins",
    "separate_grant",
    "enabled",
    "stores",
    "delegates",
    "publishes",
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
CREATE TABLE IF NOT EXISTS live_plugin_sound_publish (
    kind TEXT NOT NULL,
    source TEXT NOT NULL,
    mode TEXT NOT NULL,
    x REAL,
    y REAL,
    z REAL,
    placed INTEGER NOT NULL,
    action_id TEXT NOT NULL,
    permission_id TEXT NOT NULL,
    scope TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (source, mode, x, y, z)
)
"""

_INSERT = """
INSERT INTO live_plugin_sound_publish (
    kind,
    source,
    mode,
    x,
    y,
    z,
    placed,
    action_id,
    permission_id,
    scope,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    source,
    mode,
    x,
    y,
    z,
    placed,
    action_id,
    permission_id,
    scope,
    accepted,
    readable
FROM live_plugin_sound_publish
WHERE source = ?
  AND mode = ?
  AND x IS ?
  AND y IS ?
  AND z IS ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_sound_publish table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_sound_publish_no_update",
        """
        CREATE TRIGGER live_plugin_sound_publish_no_update
        BEFORE UPDATE ON live_plugin_sound_publish
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_sound_publish_no_delete",
        """
        CREATE TRIGGER live_plugin_sound_publish_no_delete
        BEFORE DELETE ON live_plugin_sound_publish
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


def _plain(accepted: dict[str, object], field: str, allowed: frozenset[str]) -> str:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value not in allowed or value != value.strip():
        raise ObservationError("history_rewrite")
    return value


def _meters(accepted: dict[str, object]) -> tuple[object, object, object, int]:
    numbers: list[object] = []
    for field in ("x", "y", "z"):
        if field not in accepted:
            raise ObservationError("history_rewrite")
        value = accepted[field]
        if value is None:
            numbers.append(None)
            continue
        if type(value) is not float:
            raise ObservationError("history_rewrite")
        if value != value or value in (float("inf"), float("-inf")):
            raise ObservationError("history_rewrite")
        numbers.append(value)
    all_none = numbers[0] is None and numbers[1] is None and numbers[2] is None
    all_float = (
        type(numbers[0]) is float
        and type(numbers[1]) is float
        and type(numbers[2]) is float
    )
    if all_none is False and all_float is False:
        raise ObservationError("history_rewrite")
    placed_bit = 0 if all_none else 1
    if "placed" in accepted:
        placed = accepted["placed"]
        if type(placed) is not bool or placed is not (placed_bit == 1):
            raise ObservationError("history_rewrite")
    return (numbers[0], numbers[1], numbers[2], placed_bit)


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
    x, y, z, placed = _meters(accepted)
    return (
        _row_kind(accepted),
        _plain(accepted, "source", _SOURCES),
        _plain(accepted, "mode", _MODES),
        x,
        y,
        z,
        placed,
        _label(accepted, "action_id", _ACTION),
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
    return conn.execute(
        _READ,
        (key[1], key[2], key[3], key[4], key[5]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


_ABSENT = ("enabled", "stores", "delegates", "publishes")


def _returned(accepted: dict[str, object]) -> dict[str, object]:
    for name in _ABSENT:
        if name in accepted and accepted[name] is False:
            accepted.pop(name)
    return accepted


def store_plugin_sound_publish(
    conn: sqlite3.Connection,
    *,
    source: object,
    mode: object = None,
    x: object = None,
    y: object = None,
    z: object = None,
    enabled: object = True,
    separate_grant: object = False,
    stores: object = False,
    delegates: object = False,
    publishes: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted sound ask. The same point does not write again."""
    accepted = check_plugin_sound_publish(
        source=source,
        mode=mode,
        x=x,
        y=y,
        z=z,
        enabled=enabled,
        separate_grant=separate_grant,
        stores=stores,
        delegates=delegates,
        publishes=publishes,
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
