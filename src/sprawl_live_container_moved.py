"""Store one live container move after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_container_moved accepts it.
This module does not copy those rules.
The check returns kind container_moved.
It does not return readable, stored, an accepted bit, or an event.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
The table is live_container_moved.
This is not the remove row.
This store does not call that store.
The remove row is not replaced.
This store does not call the remove check.
The destroyed check stays later.
This store does not call that check.
A move leaves each content record where it is.
There is no event column.
container_id and location_ref stay on the row and are the key.
A missing container_id is history_rewrite.
An empty container_id is history_rewrite.
A string subclass of container_id is history_rewrite.
A whitespace container_id is its own row.
location_ref is a plain string.
A missing location_ref is history_rewrite.
An empty location_ref is history_rewrite.
A whitespace location_ref is its own row.
A location_ref whose type is not str is history_rewrite.
A string subclass of location_ref is history_rewrite.
The same two do not write again.
A different container or location ref is another row.
This store does not copy the move rules.
rewrite_contents True is refused by the check.
The store does not refuse that input again.
This store does not copy the location equality.
A location_ref that is not the container id is another row when the two differ.
The check sets location_ref to the container id.
The store does not refuse a different ref again.
location_type stays on the row as container and is not the key.
A missing location_type still records as container.
A location_type that is not that plain string is history_rewrite.
A string subclass of that location_type is history_rewrite.
A different location_type for the same two is history_rewrite.
contents_records_unchanged stays on the row as true and is not the key.
A missing contents_records_unchanged still records as true.
A contents_records_unchanged that is not the bool true is history_rewrite.
A different contents_records_unchanged for the same two is history_rewrite.
rewrite_contents stays off the row.
The check does not return it.
A planted rewrite_contents is history_rewrite.
A null rewrite_contents still records the row and stays off it.
item_id, content_owner_id, and event stay off the row.
A planted one of those is history_rewrite.
A null one of those still records the row and stays off it.
joins stays off the row.
A missing joins still records.
True joins, or a joins that is not false, is history_rewrite.
holds_sol and writes_balance stay off the row.
The check does not take stored.
A stored bit on the return whose type is not bool returns the result without a write.
stored true on the return is history_rewrite.
A missing kind still records as container_moved.
A kind that is not that plain string is history_rewrite.
A string subclass of that kind is history_rewrite.
A false closed flag still records the row and stays off it.
A true stores flag is history_rewrite.
A false stores flag still records the row and stays off it.
The check does not rewrite content records and it does not join.
This store does not rewrite content records and it does not join.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_item_container import ItemContainerError, check_container_moved

_TABLE = "live_container_moved"
_KIND = "container_moved"
_PLACE = "container"
_PLANTED = (
    "rewrite_contents",
    "item_id",
    "content_owner_id",
    "event",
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
CREATE TABLE IF NOT EXISTS live_container_moved (
    kind TEXT NOT NULL,
    container_id TEXT NOT NULL,
    location_ref TEXT NOT NULL,
    location_type TEXT NOT NULL,
    contents_records_unchanged INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_container_moved (
    kind,
    container_id,
    location_ref,
    location_type,
    contents_records_unchanged,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    container_id,
    location_ref,
    location_type,
    contents_records_unchanged,
    accepted,
    readable
FROM live_container_moved
WHERE container_id = ?
  AND location_ref = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_container_moved table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_container_moved_no_update",
        """
        CREATE TRIGGER live_container_moved_no_update
        BEFORE UPDATE ON live_container_moved
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_container_moved_no_delete",
        """
        CREATE TRIGGER live_container_moved_no_delete
        BEFORE DELETE ON live_container_moved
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


def _ref(accepted: dict[str, object]) -> str:
    if "location_ref" not in accepted:
        raise ItemContainerError("history_rewrite")
    value = accepted["location_ref"]
    if type(value) is not str or value == "":
        raise ItemContainerError("history_rewrite")
    return value


def _place(accepted: dict[str, object]) -> str:
    if "location_type" not in accepted:
        return _PLACE
    value = accepted["location_type"]
    if type(value) is not str or value != _PLACE:
        raise ItemContainerError("history_rewrite")
    return _PLACE


def _unchanged(accepted: dict[str, object]) -> int:
    if "contents_records_unchanged" not in accepted:
        return 1
    value = accepted["contents_records_unchanged"]
    if type(value) is not bool or value is not True:
        raise ItemContainerError("history_rewrite")
    return 1


def _moved_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _text(accepted, "container_id"),
        _ref(accepted),
        _place(accepted),
        _unchanged(accepted),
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


def store_container_moved(
    conn: sqlite3.Connection,
    *,
    container_id: object,
    rewrite_contents: object,
) -> dict[str, object]:
    """Store one accepted move. The same two do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ItemContainerError("bad_store")
    accepted = check_container_moved(
        container_id=container_id,
        rewrite_contents=rewrite_contents,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ItemContainerError("history_rewrite")
    _no_balance(accepted)
    _planted_off(accepted)
    key = _moved_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ItemContainerError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
