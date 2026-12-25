"""Store one live scaffold portal after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A portal is written only after check_scaffold_portal accepts it.
This module does not copy those rules.
The check returns kind scaffold_portal, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the scaffold profile row.
The table is live_scaffold_portal.
This is not live_scaffold_profile.
This store does not call that store.
This store does not call the frame store.
The profile row is not replaced.
The aperture is the current room.
aperture_room_id stays equal to current_room_id.
A different aperture is history_rewrite.
The current room and the destination differ.
The same room is history_rewrite.
Standing and a current destination together are history_rewrite.
The destination shard loads when that room is current, or when a prefetch
has budget.
Standing in the doorway does not require the prefetch.
requires_prefetch stays on the row as false and is not the key.
A true requires_prefetch is history_rewrite.
A missing requires_prefetch still records as false.
A load while merely standing is history_rewrite.
A load that is neither a current room nor a budgeted prefetch is
history_rewrite.
loads_destination stays on the row as the check returned it and is the key.
An artifact pointer names a public shard.
artifact_pointer is null or a plain string and is the key.
A fetch stays on the row as false and is not the key.
A true fetches is history_rewrite.
A missing fetches still records as false.
A wrap is not completed.
completes_wrap stays on the row as false and is not the key.
A true completes_wrap is history_rewrite.
A missing completes_wrap still records as false.
The check does not traverse.
traverses stays on the row as false and is not the key.
A true traverses is history_rewrite.
A missing traverses still records as false.
requires_prefetch, completes_wrap, traverses, and fetches are not the key.
A different one of those for the same twelve is history_rewrite.
Uniqueness is node_id, viewer_id, portal_id, current_room_id,
destination_room_id, aperture_room_id, standing, room_current, prefetch,
has_budget, loads_destination, and artifact_pointer.
The same twelve do not write again.
A missing kind still records as scaffold_portal.
A kind that is not that plain string is history_rewrite.
A string subclass of that kind is history_rewrite.
A stored bit whose type is not bool returns the result without a write.
stored true is history_rewrite.
A false closed flag still records the row and stays off it.
A non-bool joins that the check accepts still records, and joins stays false
on the return.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not join.
It does not traverse.
It does not fetch.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_scaffold_portal import ObservationError, check_scaffold_portal

_TABLE = "live_scaffold_portal"
_KIND = "scaffold_portal"
_FALSE = (
    "requires_prefetch",
    "completes_wrap",
    "traverses",
    "fetches",
)
_OFF = (
    "joins",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "stored",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
    "closed",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_scaffold_portal (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    viewer_id TEXT NOT NULL,
    portal_id TEXT NOT NULL,
    current_room_id TEXT NOT NULL,
    destination_room_id TEXT NOT NULL,
    aperture_room_id TEXT NOT NULL,
    standing INTEGER NOT NULL,
    room_current INTEGER NOT NULL,
    prefetch INTEGER NOT NULL,
    has_budget INTEGER NOT NULL,
    loads_destination INTEGER NOT NULL,
    artifact_pointer TEXT,
    requires_prefetch INTEGER NOT NULL,
    completes_wrap INTEGER NOT NULL,
    traverses INTEGER NOT NULL,
    fetches INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_scaffold_portal (
    kind,
    node_id,
    viewer_id,
    portal_id,
    current_room_id,
    destination_room_id,
    aperture_room_id,
    standing,
    room_current,
    prefetch,
    has_budget,
    loads_destination,
    artifact_pointer,
    requires_prefetch,
    completes_wrap,
    traverses,
    fetches,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    viewer_id,
    portal_id,
    current_room_id,
    destination_room_id,
    aperture_room_id,
    standing,
    room_current,
    prefetch,
    has_budget,
    loads_destination,
    artifact_pointer,
    requires_prefetch,
    completes_wrap,
    traverses,
    fetches,
    accepted,
    readable
FROM live_scaffold_portal
WHERE node_id = ?
  AND viewer_id = ?
  AND portal_id = ?
  AND current_room_id = ?
  AND destination_room_id = ?
  AND aperture_room_id = ?
  AND standing = ?
  AND room_current = ?
  AND prefetch = ?
  AND has_budget = ?
  AND loads_destination = ?
  AND artifact_pointer IS ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_scaffold_portal table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_scaffold_portal_no_update",
        """
        CREATE TRIGGER live_scaffold_portal_no_update
        BEFORE UPDATE ON live_scaffold_portal
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_scaffold_portal_no_delete",
        """
        CREATE TRIGGER live_scaffold_portal_no_delete
        BEFORE DELETE ON live_scaffold_portal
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


def _false_bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 0
    value = accepted[field]
    if type(value) is not bool or value is not False:
        raise ObservationError("history_rewrite")
    return 0


def _plain(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _flag_bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return 1 if value else 0


def _pointer(accepted: dict[str, object]) -> str | None:
    if "artifact_pointer" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["artifact_pointer"]
    if value is None:
        return None
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _portal_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    viewer_id = _plain(accepted, "viewer_id")
    portal_id = _plain(accepted, "portal_id")
    current_room_id = _plain(accepted, "current_room_id")
    destination_room_id = _plain(accepted, "destination_room_id")
    aperture_room_id = _plain(accepted, "aperture_room_id")
    standing = _flag_bit(accepted, "standing")
    room_current = _flag_bit(accepted, "room_current")
    prefetch = _flag_bit(accepted, "prefetch")
    has_budget = _flag_bit(accepted, "has_budget")
    loads_destination = _flag_bit(accepted, "loads_destination")
    artifact_pointer = _pointer(accepted)
    if current_room_id == destination_room_id:
        raise ObservationError("history_rewrite")
    if aperture_room_id != current_room_id:
        raise ObservationError("history_rewrite")
    if standing and room_current:
        raise ObservationError("history_rewrite")
    if loads_destination and not (room_current or (prefetch and has_budget)):
        raise ObservationError("history_rewrite")
    return (
        kind,
        node_id,
        viewer_id,
        portal_id,
        current_room_id,
        destination_room_id,
        aperture_room_id,
        standing,
        room_current,
        prefetch,
        has_budget,
        loads_destination,
        artifact_pointer,
        _false_bit(accepted, "requires_prefetch"),
        _false_bit(accepted, "completes_wrap"),
        _false_bit(accepted, "traverses"),
        _false_bit(accepted, "fetches"),
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:13]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_scaffold_portal(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    viewer_id: object,
    portal_id: object,
    current_room_id: object,
    destination_room_id: object,
    aperture_room_id: object,
    standing: object,
    room_current: object,
    prefetch: object = False,
    has_budget: object = False,
    requires_prefetch: object = False,
    loads_destination: object = False,
    artifact_pointer: object = None,
    completes_wrap: object = False,
    traverses: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted portal. The same twelve do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_scaffold_portal(
        node_id=node_id,
        viewer_id=viewer_id,
        portal_id=portal_id,
        current_room_id=current_room_id,
        destination_room_id=destination_room_id,
        aperture_room_id=aperture_room_id,
        standing=standing,
        room_current=room_current,
        prefetch=prefetch,
        has_budget=has_budget,
        requires_prefetch=requires_prefetch,
        loads_destination=loads_destination,
        artifact_pointer=artifact_pointer,
        completes_wrap=completes_wrap,
        traverses=traverses,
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
    key = _portal_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
