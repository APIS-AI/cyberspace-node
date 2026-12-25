"""Store one live stack merge after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_stack_merge accepts it.
This module does not copy those rules.
The check returns kind quantity_merge.
It does not return readable, stored, or an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
The table is live_stack_merge.
This is not the split row.
This store does not call that store.
The split row is not replaced.
This store does not call the split check.
The suspend check stays later.
This store does not call that check.
A merge keeps the kept owner, the kept definition, and the kept location
passed in.
The quantity on the row is the sum.
The consumed item is kept as a record.
kept_item_id, consumed_item_id, definition_id, owner_subject_id,
location_type, location_ref, and quantity stay on the row and are the key.
A missing kept_item_id, consumed_item_id, definition_id, or owner_subject_id
is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
A whitespace one of those is its own row.
location_type and location_ref are plain strings.
A missing one of those is history_rewrite.
An empty one of those is history_rewrite.
A whitespace one of those is its own row.
A value whose type is not str is history_rewrite.
A string subclass of one of those is history_rewrite.
quantity is an int.
A missing quantity is history_rewrite.
A value whose type is not int is history_rewrite.
A bool is history_rewrite.
The same seven do not write again.
A different kept item, consumed item, definition, owner, location type,
location ref, or quantity is another row.
This store does not copy the same-item rule.
A return whose consumed_item_id equals kept_item_id is another row when the
seven differ.
The check refuses that pair.
The store does not refuse it again.
This store does not copy the fungible rule.
The store does not refuse that input again.
This store does not copy the definition rule.
The store does not refuse that input again.
This store does not copy the owner rule.
The store does not refuse that input again.
This store does not copy the location rule.
The store does not refuse that input again.
This store does not copy the quantity rule.
The store does not refuse that input again.
A return whose quantity is not the sum is another row when the seven differ.
A quantity below 1 on the return is another row when the seven differ.
The check allows any non-empty plain string as location_type.
The store does not refuse a different type again.
event stays on the row as item.quantity_merged and is not the key.
A missing event still records as item.quantity_merged.
An event that is not that plain string is history_rewrite.
A string subclass of that event is history_rewrite.
A different event for the same seven is history_rewrite.
consumed_kept stays on the row as true and is not the key.
A missing consumed_kept still records as true.
A consumed_kept that is not the bool true is history_rewrite.
A different consumed_kept for the same seven is history_rewrite.
credit_is_balance stays off the row.
The startup ban rejects a column name that contains balance.
The check returns credit_is_balance false.
A missing credit_is_balance still records.
True credit_is_balance, or a credit_is_balance that is not false, is
history_rewrite.
other_definition_id, other_owner_subject_id, other_location_type,
other_location_ref, is_fungible, other_is_fungible, and other_quantity stay
off the row.
The check does not return them.
A planted one of those is history_rewrite.
A null one of those still records the row and stays off it.
joins stays off the row.
A missing joins still records.
True joins, or a joins that is not false, is history_rewrite.
holds_sol and writes_balance stay off the row.
The check does not take stored.
A stored bit on the return whose type is not bool returns the result without
a write.
stored true on the return is history_rewrite.
A missing kind still records as quantity_merge.
A kind that is not that plain string is history_rewrite.
A string subclass of that kind is history_rewrite.
A false closed flag still records the row and stays off it.
A true stores flag is history_rewrite.
A false stores flag still records the row and stays off it.
The check does not move the owner and it does not join.
This store does not move the owner and it does not join.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_item_stack import ItemStackError, check_stack_merge

_TABLE = "live_stack_merge"
_KIND = "quantity_merge"
_EVENT = "item.quantity_merged"
_PLANTED = (
    "other_definition_id",
    "other_owner_subject_id",
    "other_location_type",
    "other_location_ref",
    "is_fungible",
    "other_is_fungible",
    "other_quantity",
)
_OFF = (
    "joins",
    "holds_sol",
    "writes_balance",
    "credit_is_balance",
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
CREATE TABLE IF NOT EXISTS live_stack_merge (
    kind TEXT NOT NULL,
    kept_item_id TEXT NOT NULL,
    consumed_item_id TEXT NOT NULL,
    definition_id TEXT NOT NULL,
    owner_subject_id TEXT NOT NULL,
    location_type TEXT NOT NULL,
    location_ref TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    event TEXT NOT NULL,
    consumed_kept INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_stack_merge (
    kind,
    kept_item_id,
    consumed_item_id,
    definition_id,
    owner_subject_id,
    location_type,
    location_ref,
    quantity,
    event,
    consumed_kept,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    kept_item_id,
    consumed_item_id,
    definition_id,
    owner_subject_id,
    location_type,
    location_ref,
    quantity,
    event,
    consumed_kept,
    accepted,
    readable
FROM live_stack_merge
WHERE kept_item_id = ?
  AND consumed_item_id = ?
  AND definition_id = ?
  AND owner_subject_id = ?
  AND location_type = ?
  AND location_ref = ?
  AND quantity = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_stack_merge table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_stack_merge_no_update",
        """
        CREATE TRIGGER live_stack_merge_no_update
        BEFORE UPDATE ON live_stack_merge
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_stack_merge_no_delete",
        """
        CREATE TRIGGER live_stack_merge_no_delete
        BEFORE DELETE ON live_stack_merge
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
            raise ItemStackError("history_rewrite")


def _planted_off(accepted: dict[str, object]) -> None:
    for name in _PLANTED:
        if name not in accepted:
            continue
        if accepted[name] is not None:
            raise ItemStackError("history_rewrite")


def _row_kind(accepted: dict[str, object]) -> str:
    if "kind" not in accepted:
        return _KIND
    value = accepted["kind"]
    if type(value) is not str or value != _KIND:
        raise ItemStackError("history_rewrite")
    return _KIND


def _bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 1
    value = accepted[field]
    if type(value) is not bool or value is not True:
        raise ItemStackError("history_rewrite")
    return 1


def _text(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ItemStackError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise ItemStackError("history_rewrite")
    return value


def _count(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        raise ItemStackError("history_rewrite")
    value = accepted[field]
    if type(value) is not int:
        raise ItemStackError("history_rewrite")
    return value


def _event(accepted: dict[str, object]) -> str:
    if "event" not in accepted:
        return _EVENT
    value = accepted["event"]
    if type(value) is not str or value != _EVENT:
        raise ItemStackError("history_rewrite")
    return _EVENT


def _kept(accepted: dict[str, object]) -> int:
    if "consumed_kept" not in accepted:
        return 1
    value = accepted["consumed_kept"]
    if type(value) is not bool or value is not True:
        raise ItemStackError("history_rewrite")
    return 1


def _merge_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _text(accepted, "kept_item_id"),
        _text(accepted, "consumed_item_id"),
        _text(accepted, "definition_id"),
        _text(accepted, "owner_subject_id"),
        _text(accepted, "location_type"),
        _text(accepted, "location_ref"),
        _count(accepted, "quantity"),
        _event(accepted),
        _kept(accepted),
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


def store_stack_merge(
    conn: sqlite3.Connection,
    *,
    kept_item_id: object,
    consumed_item_id: object,
    definition_id: object,
    other_definition_id: object,
    owner_subject_id: object,
    other_owner_subject_id: object,
    location_type: object,
    location_ref: object,
    other_location_type: object,
    other_location_ref: object,
    is_fungible: object,
    other_is_fungible: object,
    quantity: object,
    other_quantity: object,
) -> dict[str, object]:
    """Store one accepted merge. The same seven do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ItemStackError("bad_store")
    accepted = check_stack_merge(
        kept_item_id=kept_item_id,
        consumed_item_id=consumed_item_id,
        definition_id=definition_id,
        other_definition_id=other_definition_id,
        owner_subject_id=owner_subject_id,
        other_owner_subject_id=other_owner_subject_id,
        location_type=location_type,
        location_ref=location_ref,
        other_location_type=other_location_type,
        other_location_ref=other_location_ref,
        is_fungible=is_fungible,
        other_is_fungible=other_is_fungible,
        quantity=quantity,
        other_quantity=other_quantity,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ItemStackError("history_rewrite")
    _no_balance(accepted)
    _planted_off(accepted)
    key = _merge_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ItemStackError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
