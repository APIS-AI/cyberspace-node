"""Store one live scaffold aperture after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An aperture is written only after check_scaffold_aperture accepts it.
This module does not copy those rules.
The check returns kind scaffold_aperture, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the scaffold object row.
The table is live_scaffold_aperture.
This is not live_scaffold_object.
This store does not call that store.
This store does not call the figure store.
The object row is not replaced.
The card carries the pair, whether it is open, whether it is active, and one end.
That end is the portal id, the room id, and whether that end is placed.
room_id stays on the row and is the key.
It may be an empty string when the end is unplaced.
An empty room id is not null.
A missing room_id is history_rewrite.
A room id whose type is not str is history_rewrite.
A string subclass of that room id is history_rewrite.
open, active, and placed stay on the row and are the key.
Each one is a bool.
A missing one of those is history_rewrite.
A non-bool one of those is history_rewrite.
A shape stays off the card.
A planted shape is history_rewrite.
extrudes and traverses stay on the row as false and are not the key.
A true one of those is history_rewrite.
A missing one still records as false.
Those two are not the key.
A different one of those for the same seven is history_rewrite.
Uniqueness is node_id, portal_pair_id, portal_id, room_id, open, active, and placed.
The same seven do not write again.
The check does not extrude.
This store does not extrude.
The check does not traverse.
This store does not traverse.
A missing kind still records as scaffold_aperture.
A kind that is not that plain string is history_rewrite.
A string subclass of that kind is history_rewrite.
A stored bit whose type is not bool returns the result without a write.
stored true is history_rewrite.
A false closed flag still records the row and stays off it.
A true stores flag is history_rewrite.
A false stores flag still records the row and stays off it.
A non-bool joins that the check accepts still records, and joins stays false on the return.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not join.
It does not extrude.
It does not traverse.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_scaffold_aperture import ObservationError, check_scaffold_aperture

_TABLE = "live_scaffold_aperture"
_KIND = "scaffold_aperture"
_FLAGS = (
    "open",
    "active",
    "placed",
)
_FALSE = (
    "extrudes",
    "traverses",
)
_OFF_CARD = (
    "shape",
)
_OFF = (
    "joins",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "stored",
    "stores",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
    "closed",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_scaffold_aperture (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    portal_pair_id TEXT NOT NULL,
    portal_id TEXT NOT NULL,
    room_id TEXT NOT NULL,
    open INTEGER NOT NULL,
    active INTEGER NOT NULL,
    placed INTEGER NOT NULL,
    extrudes INTEGER NOT NULL,
    traverses INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_scaffold_aperture (
    kind,
    node_id,
    portal_pair_id,
    portal_id,
    room_id,
    open,
    active,
    placed,
    extrudes,
    traverses,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    portal_pair_id,
    portal_id,
    room_id,
    open,
    active,
    placed,
    extrudes,
    traverses,
    accepted,
    readable
FROM live_scaffold_aperture
WHERE node_id = ?
  AND portal_pair_id = ?
  AND portal_id = ?
  AND room_id = ?
  AND open = ?
  AND active = ?
  AND placed = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_scaffold_aperture table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_scaffold_aperture_no_update",
        """
        CREATE TRIGGER live_scaffold_aperture_no_update
        BEFORE UPDATE ON live_scaffold_aperture
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_scaffold_aperture_no_delete",
        """
        CREATE TRIGGER live_scaffold_aperture_no_delete
        BEFORE DELETE ON live_scaffold_aperture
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


def _off_card(accepted: dict[str, object]) -> None:
    for name in _OFF_CARD:
        if name in accepted and accepted[name] is not None:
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


def _room(accepted: dict[str, object]) -> str:
    if "room_id" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["room_id"]
    if type(value) is not str:
        raise ObservationError("history_rewrite")
    return value


def _flag(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return 1 if value else 0


def _aperture_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    pair = _plain(accepted, "portal_pair_id")
    portal = _plain(accepted, "portal_id")
    room = _room(accepted)
    _off_card(accepted)
    flags = tuple(_flag(accepted, field) for field in _FLAGS)
    closed = tuple(_false_bit(accepted, field) for field in _FALSE)
    return (
        kind,
        node_id,
        pair,
        portal,
        room,
        flags[0],
        flags[1],
        flags[2],
        closed[0],
        closed[1],
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:8]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_scaffold_aperture(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    portal_pair_id: object,
    portal_id: object,
    room_id: object,
    open: object,
    active: object,
    placed: object,
    shape: object = None,
    extrudes: object = False,
    traverses: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted aperture. The same seven do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_scaffold_aperture(
        node_id=node_id,
        portal_pair_id=portal_pair_id,
        portal_id=portal_id,
        room_id=room_id,
        open=open,
        active=active,
        placed=placed,
        shape=shape,
        extrudes=extrudes,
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
    key = _aperture_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
