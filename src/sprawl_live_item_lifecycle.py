"""Store one live item lifecycle after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_item_lifecycle accepts it.
This module does not copy those rules.
The check returns kind item_lifecycle.
It does not return readable, stored, or an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
The table is live_item_lifecycle.
This is not live_item_created.
This store does not call that store.
The create row is not replaced.
This store does not call check_item_create.
check_location_change stays later.
This store does not call that check.
The record stays.
No balance is written.
item_id, from_state, and to_state stay on the row and are the key.
A missing item_id is history_rewrite.
An empty item_id is history_rewrite.
A string subclass of item_id is history_rewrite.
A whitespace item_id is its own row.
A missing from_state or to_state is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
The names are active, suspended, quarantined, destroyed, and wrapped_external.
A name outside that set is history_rewrite.
The same three do not write again.
A different item, from state, or to state is another row.
This store does not copy the transition table.
A pair of two names from that set is another row when the three differ.
The check refuses a pair it does not list.
The store does not refuse that pair again.
event stays on the row and is not the key.
It is item.destroyed when to_state is destroyed.
It is item.status_changed for every other to_state.
A missing event still records as that string.
An event that is not that plain string is history_rewrite.
A string subclass of that event is history_rewrite.
ordinary_transfer_blocked stays on the row and is not the key.
It is true only when to_state is wrapped_external.
A missing ordinary_transfer_blocked still records as that bit.
A value that is not a bool is history_rewrite.
A value that does not match that bit is history_rewrite.
record_kept stays on the row as true and is not the key.
A missing record_kept still records as true.
False record_kept, or a record_kept that is not a bool, is history_rewrite.
deleted stays on the row as false and is not the key.
A missing deleted still records as false.
True deleted, or a deleted that is not a bool, is history_rewrite.
A different event, ordinary_transfer_blocked, record_kept, or deleted
for the same three is history_rewrite.
authorized, is_fungible_changed, and ordinary_transfer stay off the row.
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
It does not join.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_item_instance import ItemInstanceError, check_item_lifecycle

_TABLE = "live_item_lifecycle"
_KIND = "item_lifecycle"
_DESTROYED = "item.destroyed"
_CHANGED = "item.status_changed"
_STATES = frozenset(
    {
        "active",
        "suspended",
        "quarantined",
        "destroyed",
        "wrapped_external",
    }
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
_PLANTED = (
    "authorized",
    "is_fungible_changed",
    "ordinary_transfer",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_item_lifecycle (
    kind TEXT NOT NULL,
    item_id TEXT NOT NULL,
    from_state TEXT NOT NULL,
    to_state TEXT NOT NULL,
    event TEXT NOT NULL,
    ordinary_transfer_blocked INTEGER NOT NULL,
    record_kept INTEGER NOT NULL,
    deleted INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_item_lifecycle (
    kind,
    item_id,
    from_state,
    to_state,
    event,
    ordinary_transfer_blocked,
    record_kept,
    deleted,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    item_id,
    from_state,
    to_state,
    event,
    ordinary_transfer_blocked,
    record_kept,
    deleted,
    accepted,
    readable
FROM live_item_lifecycle
WHERE item_id = ?
  AND from_state = ?
  AND to_state = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_item_lifecycle table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_item_lifecycle_no_update",
        """
        CREATE TRIGGER live_item_lifecycle_no_update
        BEFORE UPDATE ON live_item_lifecycle
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_item_lifecycle_no_delete",
        """
        CREATE TRIGGER live_item_lifecycle_no_delete
        BEFORE DELETE ON live_item_lifecycle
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
            raise ItemInstanceError("history_rewrite")


def _planted_off(accepted: dict[str, object]) -> None:
    for name in _PLANTED:
        if name not in accepted:
            continue
        if accepted[name] is not None:
            raise ItemInstanceError("history_rewrite")


def _row_kind(accepted: dict[str, object]) -> str:
    if "kind" not in accepted:
        return _KIND
    value = accepted["kind"]
    if type(value) is not str or value != _KIND:
        raise ItemInstanceError("history_rewrite")
    return _KIND


def _bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 1
    value = accepted[field]
    if type(value) is not bool or value is not True:
        raise ItemInstanceError("history_rewrite")
    return 1


def _false_bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 0
    value = accepted[field]
    if type(value) is not bool or value is not False:
        raise ItemInstanceError("history_rewrite")
    return 0


def _text(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ItemInstanceError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise ItemInstanceError("history_rewrite")
    return value


def _state(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ItemInstanceError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value not in _STATES:
        raise ItemInstanceError("history_rewrite")
    return value


def _event(accepted: dict[str, object], to_state: str) -> str:
    expected = _DESTROYED if to_state == "destroyed" else _CHANGED
    if "event" not in accepted:
        return expected
    value = accepted["event"]
    if type(value) is not str or value != expected:
        raise ItemInstanceError("history_rewrite")
    return expected


def _blocked(accepted: dict[str, object], to_state: str) -> int:
    expected = to_state == "wrapped_external"
    if "ordinary_transfer_blocked" not in accepted:
        return 1 if expected else 0
    value = accepted["ordinary_transfer_blocked"]
    if type(value) is not bool or value is not expected:
        raise ItemInstanceError("history_rewrite")
    return 1 if expected else 0


def _lifecycle_key(accepted: dict[str, object]) -> tuple[object, ...]:
    to_state = _state(accepted, "to_state")
    return (
        _row_kind(accepted),
        _text(accepted, "item_id"),
        _state(accepted, "from_state"),
        to_state,
        _event(accepted, to_state),
        _blocked(accepted, to_state),
        _bit(accepted, "record_kept"),
        _false_bit(accepted, "deleted"),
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


def store_item_lifecycle(
    conn: sqlite3.Connection,
    *,
    item_id: object,
    from_state: object,
    to_state: object,
    authorized: object,
    is_fungible_changed: object,
    ordinary_transfer: object,
) -> dict[str, object]:
    """Store one accepted lifecycle. The same three do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ItemInstanceError("bad_store")
    accepted = check_item_lifecycle(
        item_id=item_id,
        from_state=from_state,
        to_state=to_state,
        authorized=authorized,
        is_fungible_changed=is_fungible_changed,
        ordinary_transfer=ordinary_transfer,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ItemInstanceError("history_rewrite")
    _no_balance(accepted)
    _planted_off(accepted)
    key = _lifecycle_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ItemInstanceError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
