"""Store one live container remove after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_container_remove accepts it.
This module does not copy those rules.
The check returns kind container_remove.
It does not return readable, stored, or an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
The table is live_container_remove.
This is not live_container_place.
This store does not call that store.
The place row is not replaced.
This store does not call the place check.
The moved check stays later.
This store does not call that check.
A remove keeps the content owner passed in.
Ownership of the content stays where it was.
item_id, container_id, and content_owner_id stay on the row and are the key.
A missing item_id, container_id, or content_owner_id is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
A whitespace one of those is its own row.
The same three do not write again.
A different item, container, or content owner is another row.
This store does not copy the ownership rule.
owner_changed True is refused by the check.
The store does not refuse that input again.
owner_changed stays off the row.
The check does not return it.
A planted owner_changed is history_rewrite.
A null owner_changed still records the row and stays off it.
event stays on the row as item.removed_from_container and is not the key.
A missing event still records as item.removed_from_container.
An event that is not that plain string is history_rewrite.
A string subclass of that event is history_rewrite.
A different event for the same three is history_rewrite.
joins stays off the row.
A missing joins still records.
True joins, or a joins that is not false, is history_rewrite.
holds_sol and writes_balance stay off the row.
The check does not take stored.
A stored bit on the return whose type is not bool returns the result without a write.
stored true on the return is history_rewrite.
A missing kind still records as container_remove.
A kind that is not that plain string is history_rewrite.
A string subclass of that kind is history_rewrite.
A false closed flag still records the row and stays off it.
A true stores flag is history_rewrite.
A false stores flag still records the row and stays off it.
The check does not move the content owner and it does not join.
This store does not move the content owner and it does not join.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_item_container import ItemContainerError, check_container_remove

_TABLE = "live_container_remove"
_KIND = "container_remove"
_EVENT = "item.removed_from_container"
_PLANTED = ("owner_changed",)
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
CREATE TABLE IF NOT EXISTS live_container_remove (
    kind TEXT NOT NULL,
    item_id TEXT NOT NULL,
    container_id TEXT NOT NULL,
    content_owner_id TEXT NOT NULL,
    event TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_container_remove (
    kind,
    item_id,
    container_id,
    content_owner_id,
    event,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    item_id,
    container_id,
    content_owner_id,
    event,
    accepted,
    readable
FROM live_container_remove
WHERE item_id = ?
  AND container_id = ?
  AND content_owner_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_container_remove table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_container_remove_no_update",
        """
        CREATE TRIGGER live_container_remove_no_update
        BEFORE UPDATE ON live_container_remove
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_container_remove_no_delete",
        """
        CREATE TRIGGER live_container_remove_no_delete
        BEFORE DELETE ON live_container_remove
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


def _event(accepted: dict[str, object]) -> str:
    if "event" not in accepted:
        return _EVENT
    value = accepted["event"]
    if type(value) is not str or value != _EVENT:
        raise ItemContainerError("history_rewrite")
    return _EVENT


def _remove_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _text(accepted, "item_id"),
        _text(accepted, "container_id"),
        _text(accepted, "content_owner_id"),
        _event(accepted),
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:4]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_container_remove(
    conn: sqlite3.Connection,
    *,
    item_id: object,
    container_id: object,
    content_owner_id: object,
    owner_changed: object,
) -> dict[str, object]:
    """Store one accepted remove. The same three do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ItemContainerError("bad_store")
    accepted = check_container_remove(
        item_id=item_id,
        container_id=container_id,
        content_owner_id=content_owner_id,
        owner_changed=owner_changed,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ItemContainerError("history_rewrite")
    _no_balance(accepted)
    _planted_off(accepted)
    key = _remove_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ItemContainerError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
