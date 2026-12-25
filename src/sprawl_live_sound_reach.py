"""Store one live sound reach after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_sound_reach accepts it.
This module does not copy those rules.
The check returns kind sound.
A missing kind still records as sound.
A kind that is not that plain string is history_rewrite.
A string subclass of that kind is history_rewrite.
The check does not return readable or an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
The table is live_sound_reach.
The table is append only.
This is not another chat row.
This store does not call the fidelity store.
The fidelity row is not replaced.
source, mode, reason, hears, and same_parcel stay on the row and are the key.
A missing source, mode, or reason is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
A whitespace one of those is its own row.
A value whose type is not str is history_rewrite.
None is history_rewrite.
The same five do not write again.
A different one of those is another row.
hears and same_parcel have no single default.
A missing one of those is history_rewrite.
A value whose type is not bool is history_rewrite.
True is 1 and false is 0.
The store does not recompute them from the parcels or the positions.
This store does not copy the source set, the mode set, or the reason set.
A return whose source is a non-empty plain string is that row.
A return whose mode is a non-empty plain string is that row.
A return whose reason is a non-empty plain string is that row.
The store does not refuse that non-empty plain string again.
The positions, the parcel names, and the privacy flags stay off the row.
holds_sol, writes_balance, and routes_sol stay off the row.
The check returns each false.
A missing one of those still records.
True, or a value that is not false, is history_rewrite.
joins stays off the row.
A missing joins still records.
True joins, or a joins that is not false, is history_rewrite.
The check returns stored false.
A stored bit on the return whose type is not bool returns the result without
a write.
stored true on the return is history_rewrite.
A false closed flag still records the row and stays off it.
A true stores flag is history_rewrite.
A false stores flag still records the row and stays off it.
The check does not store the sound and it does not join.
This store does not store the sound and it does not join.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_chat_reach import ChatReachError, check_sound_reach

_TABLE = "live_sound_reach"
_KIND = "sound"
_OFF = (
    "joins",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "credit_is_balance",
    "deleted",
    "stored",
    "stores",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
    "closed",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_sound_reach (
    kind TEXT NOT NULL,
    source TEXT NOT NULL,
    mode TEXT NOT NULL,
    reason TEXT NOT NULL,
    hears INTEGER NOT NULL,
    same_parcel INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_sound_reach (
    kind,
    source,
    mode,
    reason,
    hears,
    same_parcel,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    source,
    mode,
    reason,
    hears,
    same_parcel,
    accepted,
    readable
FROM live_sound_reach
WHERE source = ?
  AND mode = ?
  AND reason = ?
  AND hears = ?
  AND same_parcel = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_sound_reach table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_sound_reach_no_update",
        """
        CREATE TRIGGER live_sound_reach_no_update
        BEFORE UPDATE ON live_sound_reach
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_sound_reach_no_delete",
        """
        CREATE TRIGGER live_sound_reach_no_delete
        BEFORE DELETE ON live_sound_reach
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
            raise ChatReachError("history_rewrite")


def _row_kind(accepted: dict[str, object]) -> str:
    if "kind" not in accepted:
        return _KIND
    value = accepted["kind"]
    if type(value) is not str or value != _KIND:
        raise ChatReachError("history_rewrite")
    return _KIND


def _bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 1
    value = accepted[field]
    if type(value) is not bool or value is not True:
        raise ChatReachError("history_rewrite")
    return 1


def _text(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ChatReachError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise ChatReachError("history_rewrite")
    return value


def _choice(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        raise ChatReachError("history_rewrite")
    value = accepted[field]
    if type(value) is not bool:
        raise ChatReachError("history_rewrite")
    if value is True:
        return 1
    return 0


def _sound_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _text(accepted, "source"),
        _text(accepted, "mode"),
        _text(accepted, "reason"),
        _choice(accepted, "hears"),
        _choice(accepted, "same_parcel"),
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:6]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_sound_reach(
    conn: sqlite3.Connection,
    *,
    source: object,
    mode: object,
    speaker_parcel: object,
    listener_parcel: object,
    speaker_position: object,
    listener_position: object,
    speaker_emits_public: object = True,
    listener_receives_outside: object = True,
) -> dict[str, object]:
    """Store one accepted reach. The same five do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ChatReachError("bad_store")
    accepted = check_sound_reach(
        source=source,
        mode=mode,
        speaker_parcel=speaker_parcel,
        listener_parcel=listener_parcel,
        speaker_position=speaker_position,
        listener_position=listener_position,
        speaker_emits_public=speaker_emits_public,
        listener_receives_outside=listener_receives_outside,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ChatReachError("history_rewrite")
    _no_balance(accepted)
    key = _sound_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ChatReachError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
