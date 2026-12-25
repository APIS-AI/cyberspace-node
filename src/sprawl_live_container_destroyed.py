"""Store one live container destroy after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_container_destroyed accepts it.
This module does not copy those rules.
The check returns kind container_destroyed.
It does not return readable, stored, an accepted bit, or an event.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
The table is live_container_destroyed.
This is not the moved row.
This store does not call that store.
The moved row is not replaced.
This store does not call the moved check.
The stack split check stays later.
This store does not call that check.
A destroy keeps the contents and moves them to unknown or lost.
There is no event column.
container_id and contents_location stay on the row and are the key.
A missing container_id is history_rewrite.
An empty container_id is history_rewrite.
A string subclass of container_id is history_rewrite.
A whitespace container_id is its own row.
contents_location is a plain string.
A missing contents_location is history_rewrite.
An empty contents_location is history_rewrite.
A whitespace contents_location is its own row.
A contents_location whose type is not str is history_rewrite.
A string subclass of contents_location is history_rewrite.
The same two do not write again.
A different container or contents location is another row.
unknown and lost are different rows.
This store does not copy the destroy rules.
destroy_contents True is refused by the check.
The store does not refuse that input again.
This store does not copy the location set.
A contents_location that is not unknown or lost is another row when the two differ.
The check allows only unknown and lost.
The store does not refuse a different location again.
contents_exist stays on the row as true and is not the key.
A missing contents_exist still records as true.
A contents_exist that is not the bool true is history_rewrite.
A different contents_exist for the same two is history_rewrite.
destroy_contents stays off the row.
The check does not return it.
A planted destroy_contents is history_rewrite.
A null destroy_contents still records the row and stays off it.
next_location stays off the row.
The check does not return it.
A planted next_location is history_rewrite.
A null next_location still records the row and stays off it.
item_id, content_owner_id, event, location_type, and location_ref stay off the row.
A planted one of those is history_rewrite.
A null one of those still records the row and stays off it.
joins stays off the row.
A missing joins still records.
True joins, or a joins that is not false, is history_rewrite.
holds_sol and writes_balance stay off the row.
The check does not take stored.
A stored bit on the return whose type is not bool returns the result without a write.
stored true on the return is history_rewrite.
A missing kind still records as container_destroyed.
A kind that is not that plain string is history_rewrite.
A string subclass of that kind is history_rewrite.
A false closed flag still records the row and stays off it.
A true stores flag is history_rewrite.
A false stores flag still records the row and stays off it.
The check does not destroy the contents and it does not join.
This store does not destroy the contents and it does not join.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_item_container import ItemContainerError, check_container_destroyed

_TABLE = "live_container_destroyed"
_KIND = "container_destroyed"
_PLANTED = (
    "destroy_contents",
    "next_location",
    "item_id",
    "content_owner_id",
    "event",
    "location_type",
    "location_ref",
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
CREATE TABLE IF NOT EXISTS live_container_destroyed (
    kind TEXT NOT NULL,
    container_id TEXT NOT NULL,
    contents_location TEXT NOT NULL,
    contents_exist INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_container_destroyed (
    kind,
    container_id,
    contents_location,
    contents_exist,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    container_id,
    contents_location,
    contents_exist,
    accepted,
    readable
FROM live_container_destroyed
WHERE container_id = ?
  AND contents_location = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_container_destroyed table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_container_destroyed_no_update",
        """
        CREATE TRIGGER live_container_destroyed_no_update
        BEFORE UPDATE ON live_container_destroyed
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_container_destroyed_no_delete",
        """
        CREATE TRIGGER live_container_destroyed_no_delete
        BEFORE DELETE ON live_container_destroyed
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
            raise ItemContainerError("history_rewrite")


def _planted_off(accepted: dict[str, object]) -> None:
    for name in _PLANTED:
        if name not in accepted:
            continue
        if accepted[name] is not None:
            raise ItemContainerError("history_rewrite")


def _row_kind(accepted: dict[str, object]) -> str:
    if "kind" not in accepted:
        return _KIND
    value = accepted["kind"]
    if type(value) is not str or value != _KIND:
        raise ItemContainerError("history_rewrite")
    return _KIND


def _bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 1
    value = accepted[field]
    if type(value) is not bool or value is not True:
        raise ItemContainerError("history_rewrite")
    return 1


def _text(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ItemContainerError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise ItemContainerError("history_rewrite")
    return value


def _location(accepted: dict[str, object]) -> str:
    if "contents_location" not in accepted:
        raise ItemContainerError("history_rewrite")
    value = accepted["contents_location"]
    if type(value) is not str or value == "":
        raise ItemContainerError("history_rewrite")
    return value


def _exist(accepted: dict[str, object]) -> int:
    if "contents_exist" not in accepted:
        return 1
    value = accepted["contents_exist"]
    if type(value) is not bool or value is not True:
        raise ItemContainerError("history_rewrite")
    return 1


def _destroyed_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _text(accepted, "container_id"),
        _location(accepted),
        _exist(accepted),
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:3]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_container_destroyed(
    conn: sqlite3.Connection,
    *,
    container_id: object,
    destroy_contents: object,
    next_location: object,
) -> dict[str, object]:
    """Store one accepted destroy. The same two do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ItemContainerError("bad_store")
    accepted = check_container_destroyed(
        container_id=container_id,
        destroy_contents=destroy_contents,
        next_location=next_location,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ItemContainerError("history_rewrite")
    _no_balance(accepted)
    _planted_off(accepted)
    key = _destroyed_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ItemContainerError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
