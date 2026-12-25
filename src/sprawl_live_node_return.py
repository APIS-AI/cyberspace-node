"""Store one live node return after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_node_return accepts it.
This module does not copy those rules.
The check returns kind node_return.
It does not return readable, stored, or an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
The table is live_node_return.
This is not live_node_spawn.
This store does not call that store.
The spawn row is not replaced.
This store does not call check_node_spawn.
check_container_place stays later.
This store does not call that check.
A return is possession only.
Ownership stays.
The returned owner is the owner passed in.
item_id, owner_subject_id, mode, actor_role, location_ref, and owner_filter
stay on the row and are the key.
A missing item_id or owner_subject_id is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
A whitespace one of those is its own row.
mode is return_one, return_all, or return_all_by_owner.
A missing mode is history_rewrite.
An empty mode is history_rewrite.
A string subclass of mode is history_rewrite.
A name outside that set is history_rewrite.
actor_role is owner, node_operator, or return_permission.
A missing actor_role is history_rewrite.
An empty actor_role is history_rewrite.
A string subclass of actor_role is history_rewrite.
A name outside that set is history_rewrite.
location_ref is a plain string.
A missing location_ref is history_rewrite.
An empty location_ref is history_rewrite.
A whitespace location_ref is its own row.
A location_ref whose type is not str is history_rewrite.
A string subclass of location_ref is history_rewrite.
owner_filter may be empty.
An empty owner_filter is its own row.
A whitespace owner_filter is its own row.
A missing owner_filter is history_rewrite.
An owner_filter whose type is not str is history_rewrite.
A string subclass of owner_filter is history_rewrite.
The same six do not write again.
A different item, owner, mode, role, location ref, or filter is another row.
This store does not copy the target rule.
A location_ref that is not the owner is another row when the six differ.
The check refuses that ref.
The store does not refuse it again.
This store does not copy the filter rule.
return_all_by_owner with an empty owner_filter is another row
when the six differ.
The check refuses that filter.
The store does not refuse it again.
event stays on the row and is not the key.
It is item.returned_to_owner when mode is return_one.
It is item.return_batch when mode is return_all or return_all_by_owner.
A missing event still records as that string.
An event that is not that plain string is history_rewrite.
A string subclass of that event is history_rewrite.
location_type stays on the row as avatar_inventory and is not the key.
A missing location_type still records as avatar_inventory.
A location_type that is not that plain string is history_rewrite.
A string subclass of that location_type is history_rewrite.
owner_changed stays on the row as false and is not the key.
A missing owner_changed still records as false.
True owner_changed, or an owner_changed that is not a bool,
is history_rewrite.
A different event, location_type, or owner_changed for the same six
is history_rewrite.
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

from sprawl_item_location import ItemLocationError, check_node_return

_TABLE = "live_node_return"
_KIND = "node_return"
_PLACE = "avatar_inventory"
_ONE = "item.returned_to_owner"
_BATCH = "item.return_batch"
_MODES = frozenset({"return_one", "return_all", "return_all_by_owner"})
_ROLES = frozenset({"owner", "node_operator", "return_permission"})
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
CREATE TABLE IF NOT EXISTS live_node_return (
    kind TEXT NOT NULL,
    item_id TEXT NOT NULL,
    owner_subject_id TEXT NOT NULL,
    mode TEXT NOT NULL,
    actor_role TEXT NOT NULL,
    location_ref TEXT NOT NULL,
    owner_filter TEXT NOT NULL,
    event TEXT NOT NULL,
    location_type TEXT NOT NULL,
    owner_changed INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_node_return (
    kind,
    item_id,
    owner_subject_id,
    mode,
    actor_role,
    location_ref,
    owner_filter,
    event,
    location_type,
    owner_changed,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    item_id,
    owner_subject_id,
    mode,
    actor_role,
    location_ref,
    owner_filter,
    event,
    location_type,
    owner_changed,
    accepted,
    readable
FROM live_node_return
WHERE item_id = ?
  AND owner_subject_id = ?
  AND mode = ?
  AND actor_role = ?
  AND location_ref = ?
  AND owner_filter = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_node_return table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_node_return_no_update",
        """
        CREATE TRIGGER live_node_return_no_update
        BEFORE UPDATE ON live_node_return
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_node_return_no_delete",
        """
        CREATE TRIGGER live_node_return_no_delete
        BEFORE DELETE ON live_node_return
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


def _choice(
    accepted: dict[str, object],
    field: str,
    allowed: frozenset[str],
) -> str:
    if field not in accepted:
        raise ItemLocationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value not in allowed:
        raise ItemLocationError("history_rewrite")
    return value


def _ref(accepted: dict[str, object]) -> str:
    if "location_ref" not in accepted:
        raise ItemLocationError("history_rewrite")
    value = accepted["location_ref"]
    if type(value) is not str or value == "":
        raise ItemLocationError("history_rewrite")
    return value


def _filter(accepted: dict[str, object]) -> str:
    if "owner_filter" not in accepted:
        raise ItemLocationError("history_rewrite")
    value = accepted["owner_filter"]
    if type(value) is not str:
        raise ItemLocationError("history_rewrite")
    return value


def _place(accepted: dict[str, object]) -> str:
    if "location_type" not in accepted:
        return _PLACE
    value = accepted["location_type"]
    if type(value) is not str or value != _PLACE:
        raise ItemLocationError("history_rewrite")
    return _PLACE


def _event_for(mode: str) -> str:
    if mode == "return_one":
        return _ONE
    return _BATCH


def _event(accepted: dict[str, object], mode: str) -> str:
    expected = _event_for(mode)
    if "event" not in accepted:
        return expected
    value = accepted["event"]
    if type(value) is not str or value != expected:
        raise ItemLocationError("history_rewrite")
    return expected


def _return_key(accepted: dict[str, object]) -> tuple[object, ...]:
    mode = _choice(accepted, "mode", _MODES)
    return (
        _row_kind(accepted),
        _text(accepted, "item_id"),
        _text(accepted, "owner_subject_id"),
        mode,
        _choice(accepted, "actor_role", _ROLES),
        _ref(accepted),
        _filter(accepted),
        _event(accepted, mode),
        _place(accepted),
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


def store_node_return(
    conn: sqlite3.Connection,
    *,
    item_id: object,
    owner_subject_id: object,
    mode: object,
    actor_role: object,
    location_ref: object,
    owner_filter: object = "",
) -> dict[str, object]:
    """Store one accepted node return. The same six do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ItemLocationError("bad_store")
    accepted = check_node_return(
        item_id=item_id,
        owner_subject_id=owner_subject_id,
        mode=mode,
        actor_role=actor_role,
        location_ref=location_ref,
        owner_filter=owner_filter,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ItemLocationError("history_rewrite")
    _no_balance(accepted)
    key = _return_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ItemLocationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
