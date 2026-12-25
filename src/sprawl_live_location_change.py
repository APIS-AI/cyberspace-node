"""Store one live location change after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_location_change accepts it.
This module does not copy those rules.
The check returns kind location_change.
It does not return readable, stored, or an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
The table is live_location_change.
This is not live_item_lifecycle.
This store does not call that store.
The lifecycle row is not replaced.
This store does not call check_item_lifecycle.
check_node_spawn stays later.
This store does not call that check.
A location change is possession only.
The returned owner is the owner passed in.
item_id, owner_subject_id, location_type, location_ref, lifecycle,
and actor_is_owner stay on the row and are the key.
A missing item_id or owner_subject_id is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
A whitespace one of those is its own row.
location_type is one of avatar_inventory, room_environment, container,
vault, booth, in_transit, bridge_escrow, unknown, and lost.
A missing location_type is history_rewrite.
An empty location_type is history_rewrite.
A string subclass of location_type is history_rewrite.
A name outside that set is history_rewrite.
location_ref may be empty.
An empty location_ref is its own row.
A whitespace location_ref is its own row.
A missing location_ref is history_rewrite.
A location_ref whose type is not str is history_rewrite.
A string subclass of location_ref is history_rewrite.
lifecycle is a plain string.
A missing lifecycle is history_rewrite.
An empty lifecycle is its own row.
A whitespace lifecycle is its own row.
A lifecycle whose type is not str is history_rewrite.
A string subclass of lifecycle is history_rewrite.
actor_is_owner is a bool.
A missing actor_is_owner is history_rewrite.
An actor_is_owner that is not a bool is history_rewrite.
The same six do not write again.
A different item, owner, location type, location ref, lifecycle,
or actor bit is another row.
This store does not copy the block list.
A lifecycle the check refuses is another row when the six differ.
The check refuses that lifecycle.
The store does not refuse it again.
event stays on the row as item.possession_changed and is not the key.
A missing event still records as item.possession_changed.
An event that is not that plain string is history_rewrite.
A string subclass of that event is history_rewrite.
owner_changed stays on the row as false and is not the key.
A missing owner_changed still records as false.
True owner_changed, or an owner_changed that is not a bool,
is history_rewrite.
A different event or owner_changed for the same six is history_rewrite.
joins stays off the row.
A missing joins still records.
True joins, or a joins that is not false, is history_rewrite.
holds_sol and writes_balance stay off the row.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not move ownership and it does not join.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_item_location import ItemLocationError, check_location_change

_TABLE = "live_location_change"
_KIND = "location_change"
_EVENT = "item.possession_changed"
_LOCATIONS = frozenset(
    {
        "avatar_inventory",
        "room_environment",
        "container",
        "vault",
        "booth",
        "in_transit",
        "bridge_escrow",
        "unknown",
        "lost",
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

_CREATE = """
CREATE TABLE IF NOT EXISTS live_location_change (
    kind TEXT NOT NULL,
    item_id TEXT NOT NULL,
    owner_subject_id TEXT NOT NULL,
    location_type TEXT NOT NULL,
    location_ref TEXT NOT NULL,
    lifecycle TEXT NOT NULL,
    actor_is_owner INTEGER NOT NULL,
    event TEXT NOT NULL,
    owner_changed INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_location_change (
    kind,
    item_id,
    owner_subject_id,
    location_type,
    location_ref,
    lifecycle,
    actor_is_owner,
    event,
    owner_changed,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    item_id,
    owner_subject_id,
    location_type,
    location_ref,
    lifecycle,
    actor_is_owner,
    event,
    owner_changed,
    accepted,
    readable
FROM live_location_change
WHERE item_id = ?
  AND owner_subject_id = ?
  AND location_type = ?
  AND location_ref = ?
  AND lifecycle = ?
  AND actor_is_owner = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_location_change table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_location_change_no_update",
        """
        CREATE TRIGGER live_location_change_no_update
        BEFORE UPDATE ON live_location_change
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_location_change_no_delete",
        """
        CREATE TRIGGER live_location_change_no_delete
        BEFORE DELETE ON live_location_change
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
            raise ItemLocationError("history_rewrite")


def _row_kind(accepted: dict[str, object]) -> str:
    if "kind" not in accepted:
        return _KIND
    value = accepted["kind"]
    if type(value) is not str or value != _KIND:
        raise ItemLocationError("history_rewrite")
    return _KIND


def _bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 1
    value = accepted[field]
    if type(value) is not bool or value is not True:
        raise ItemLocationError("history_rewrite")
    return 1


def _false_bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 0
    value = accepted[field]
    if type(value) is not bool or value is not False:
        raise ItemLocationError("history_rewrite")
    return 0


def _text(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ItemLocationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise ItemLocationError("history_rewrite")
    return value


def _location_type(accepted: dict[str, object]) -> str:
    if "location_type" not in accepted:
        raise ItemLocationError("history_rewrite")
    value = accepted["location_type"]
    if type(value) is not str or value not in _LOCATIONS:
        raise ItemLocationError("history_rewrite")
    return value


def _ref(accepted: dict[str, object]) -> str:
    if "location_ref" not in accepted:
        raise ItemLocationError("history_rewrite")
    value = accepted["location_ref"]
    if type(value) is not str:
        raise ItemLocationError("history_rewrite")
    return value


def _lifecycle(accepted: dict[str, object]) -> str:
    if "lifecycle" not in accepted:
        raise ItemLocationError("history_rewrite")
    value = accepted["lifecycle"]
    if type(value) is not str:
        raise ItemLocationError("history_rewrite")
    return value


def _actor(accepted: dict[str, object]) -> int:
    if "actor_is_owner" not in accepted:
        raise ItemLocationError("history_rewrite")
    value = accepted["actor_is_owner"]
    if type(value) is not bool:
        raise ItemLocationError("history_rewrite")
    return 1 if value else 0


def _event(accepted: dict[str, object]) -> str:
    if "event" not in accepted:
        return _EVENT
    value = accepted["event"]
    if type(value) is not str or value != _EVENT:
        raise ItemLocationError("history_rewrite")
    return _EVENT


def _change_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _text(accepted, "item_id"),
        _text(accepted, "owner_subject_id"),
        _location_type(accepted),
        _ref(accepted),
        _lifecycle(accepted),
        _actor(accepted),
        _event(accepted),
        _false_bit(accepted, "owner_changed"),
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:7]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_location_change(
    conn: sqlite3.Connection,
    *,
    item_id: object,
    owner_subject_id: object,
    to_location_type: object,
    location_ref: object,
    owner_changed: object,
    lifecycle: object,
    actor_is_owner: object,
) -> dict[str, object]:
    """Store one accepted location change. The same six do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ItemLocationError("bad_store")
    accepted = check_location_change(
        item_id=item_id,
        owner_subject_id=owner_subject_id,
        to_location_type=to_location_type,
        location_ref=location_ref,
        owner_changed=owner_changed,
        lifecycle=lifecycle,
        actor_is_owner=actor_is_owner,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ItemLocationError("history_rewrite")
    _no_balance(accepted)
    key = _change_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ItemLocationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
