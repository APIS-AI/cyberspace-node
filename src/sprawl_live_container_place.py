"""Store one live container place after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_container_place accepts it.
This module does not copy those rules.
The check returns kind container_place.
It does not return readable, stored, or an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
The table is live_container_place.
This is not live_node_return.
This store does not call that store.
The return row is not replaced.
This store does not call check_node_return.
check_container_remove stays later.
This store does not call that check.
A place keeps the content owner passed in.
The container owner may differ.
item_id, container_id, content_owner_id, container_owner_id, and
location_ref stay on the row and are the key.
A missing item_id, container_id, content_owner_id, or container_owner_id
is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
A whitespace one of those is its own row.
location_ref is a plain string.
A missing location_ref is history_rewrite.
An empty location_ref is history_rewrite.
A whitespace location_ref is its own row.
A location_ref whose type is not str is history_rewrite.
A string subclass of location_ref is history_rewrite.
The same five do not write again.
A different item, container, content owner, container owner, or
location ref is another row.
This store does not copy the place rules.
A return whose item_id equals container_id is another row when the five differ.
The check refuses that pair.
The store does not refuse it again.
This store does not copy the location equality.
A location_ref that is not the container id is another row when the five differ.
The check sets location_ref to the container id.
The store does not refuse a different ref again.
event stays on the row as item.placed_in_container and is not the key.
A missing event still records as item.placed_in_container.
An event that is not that plain string is history_rewrite.
A string subclass of that event is history_rewrite.
location_type stays on the row as container and is not the key.
A missing location_type still records as container.
A location_type that is not that plain string is history_rewrite.
A string subclass of that location_type is history_rewrite.
A different event or location_type for the same five is history_rewrite.
definition_type, held_count, capacity, allowed_types, item_definition_type,
is_locked, ancestor_ids, and max_nesting_depth stay off the row.
The check does not return them.
A planted one of those is history_rewrite.
A null one of those still records the row and stays off it.
joins stays off the row.
A missing joins still records.
True joins, or a joins that is not false, is history_rewrite.
holds_sol and writes_balance stay off the row.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not move the content owner and it does not join.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_item_container import ItemContainerError, check_container_place

_TABLE = "live_container_place"
_KIND = "container_place"
_PLACE = "container"
_EVENT = "item.placed_in_container"
_PLANTED = (
    "definition_type",
    "held_count",
    "capacity",
    "allowed_types",
    "item_definition_type",
    "is_locked",
    "ancestor_ids",
    "max_nesting_depth",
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
CREATE TABLE IF NOT EXISTS live_container_place (
    kind TEXT NOT NULL,
    item_id TEXT NOT NULL,
    container_id TEXT NOT NULL,
    content_owner_id TEXT NOT NULL,
    container_owner_id TEXT NOT NULL,
    location_ref TEXT NOT NULL,
    event TEXT NOT NULL,
    location_type TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_container_place (
    kind,
    item_id,
    container_id,
    content_owner_id,
    container_owner_id,
    location_ref,
    event,
    location_type,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    item_id,
    container_id,
    content_owner_id,
    container_owner_id,
    location_ref,
    event,
    location_type,
    accepted,
    readable
FROM live_container_place
WHERE item_id = ?
  AND container_id = ?
  AND content_owner_id = ?
  AND container_owner_id = ?
  AND location_ref = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_container_place table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_container_place_no_update",
        """
        CREATE TRIGGER live_container_place_no_update
        BEFORE UPDATE ON live_container_place
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_container_place_no_delete",
        """
        CREATE TRIGGER live_container_place_no_delete
        BEFORE DELETE ON live_container_place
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


def _event(accepted: dict[str, object]) -> str:
    if "event" not in accepted:
        return _EVENT
    value = accepted["event"]
    if type(value) is not str or value != _EVENT:
        raise ItemContainerError("history_rewrite")
    return _EVENT


def _place_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _text(accepted, "item_id"),
        _text(accepted, "container_id"),
        _text(accepted, "content_owner_id"),
        _text(accepted, "container_owner_id"),
        _ref(accepted),
        _event(accepted),
        _place(accepted),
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


def store_container_place(
    conn: sqlite3.Connection,
    *,
    item_id: object,
    container_id: object,
    content_owner_id: object,
    container_owner_id: object,
    definition_type: object,
    held_count: object,
    capacity: object,
    allowed_types: object,
    item_definition_type: object,
    is_locked: object,
    ancestor_ids: object,
    max_nesting_depth: object,
) -> dict[str, object]:
    """Store one accepted place. The same five do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ItemContainerError("bad_store")
    accepted = check_container_place(
        item_id=item_id,
        container_id=container_id,
        content_owner_id=content_owner_id,
        container_owner_id=container_owner_id,
        definition_type=definition_type,
        held_count=held_count,
        capacity=capacity,
        allowed_types=allowed_types,
        item_definition_type=item_definition_type,
        is_locked=is_locked,
        ancestor_ids=ancestor_ids,
        max_nesting_depth=max_nesting_depth,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ItemContainerError("history_rewrite")
    _no_balance(accepted)
    _planted_off(accepted)
    key = _place_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ItemContainerError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
