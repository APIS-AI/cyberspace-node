"""Store one live item create after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_item_create accepts it.
This module does not copy those rules.
The check returns kind item_created.
It does not return readable, stored, or an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
The table is live_item_created.
This is not live_inventory_type_gate.
This store does not call that store.
The gate row is not replaced.
check_item_lifecycle stays later.
This store does not call that check.
The check does not mint.
item_id, definition_id, owner_subject_id, possessor_subject_id,
created_by_event_id, is_fungible, quantity, definition_type,
location_type, and location_ref stay on the row and are the key.
A missing text id is history_rewrite.
An empty text id is history_rewrite.
A string subclass of a text id is history_rewrite.
The text ids are item_id, definition_id, owner_subject_id,
possessor_subject_id, created_by_event_id, location_type, and location_ref.
A whitespace one of those is its own row.
is_fungible is a bool.
A missing is_fungible is history_rewrite.
An is_fungible that is not a bool is history_rewrite.
quantity is an int.
A missing quantity is history_rewrite.
A bool is not an int.
A quantity whose type is not int is history_rewrite.
When is_fungible is false, a quantity that is not 1 is history_rewrite.
When is_fungible is true, a quantity below 1 is history_rewrite.
definition_type may be null.
A missing definition_type is history_rewrite.
An empty definition_type is its own row.
A definition_type whose type is not str, and is not null, is history_rewrite.
A string subclass of that definition_type is history_rewrite.
Null compares with IS.
The same ten do not write again.
A different item, definition, owner, possessor, creating event, fungible bit,
quantity, definition type, location type, or location ref is another row.
event stays on the row as item.created and is not the key.
A missing event still records as item.created.
An event that is not that plain string is history_rewrite.
A string subclass of that event is history_rewrite.
lifecycle stays on the row as active and is not the key.
A missing lifecycle still records as active.
A lifecycle that is not that plain string is history_rewrite.
A string subclass of that lifecycle is history_rewrite.
one_owner, one_possession, and record_kept stay on the row as true
and are not the key.
A missing one of those still records as true.
False for one of those, or one of those that is not a bool, is history_rewrite.
credit_is_balance stays on the row as false and is not the key.
A missing credit_is_balance still records as false.
True credit_is_balance, or a credit_is_balance that is not a bool,
is history_rewrite.
A service_token does not make that bit true.
A different event, lifecycle, one_owner, one_possession, record_kept,
or credit_is_balance for the same ten is history_rewrite.
destroyed_at stays off the row.
The check returns null.
A planted destroyed_at is history_rewrite.
A null destroyed_at still records the row and stays off it.
definition_exists and definition_may_mint stay off the row.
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
It does not mint.
It does not join.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_item_instance import ItemInstanceError, check_item_create

_TABLE = "live_item_created"
_KIND = "item_created"
_EVENT = "item.created"
_LIFECYCLE = "active"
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
    "destroyed_at",
    "definition_exists",
    "definition_may_mint",
)
_TEXT_IDS = (
    "item_id",
    "definition_id",
    "owner_subject_id",
    "possessor_subject_id",
    "created_by_event_id",
    "location_type",
    "location_ref",
)
_TRUE_BITS = (
    "one_owner",
    "one_possession",
    "record_kept",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_item_created (
    kind TEXT NOT NULL,
    item_id TEXT NOT NULL,
    definition_id TEXT NOT NULL,
    owner_subject_id TEXT NOT NULL,
    possessor_subject_id TEXT NOT NULL,
    created_by_event_id TEXT NOT NULL,
    is_fungible INTEGER NOT NULL,
    quantity INTEGER NOT NULL,
    definition_type TEXT,
    location_type TEXT NOT NULL,
    location_ref TEXT NOT NULL,
    event TEXT NOT NULL,
    lifecycle TEXT NOT NULL,
    one_owner INTEGER NOT NULL,
    one_possession INTEGER NOT NULL,
    record_kept INTEGER NOT NULL,
    credit_is_balance INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_item_created (
    kind,
    item_id,
    definition_id,
    owner_subject_id,
    possessor_subject_id,
    created_by_event_id,
    is_fungible,
    quantity,
    definition_type,
    location_type,
    location_ref,
    event,
    lifecycle,
    one_owner,
    one_possession,
    record_kept,
    credit_is_balance,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    item_id,
    definition_id,
    owner_subject_id,
    possessor_subject_id,
    created_by_event_id,
    is_fungible,
    quantity,
    definition_type,
    location_type,
    location_ref,
    event,
    lifecycle,
    one_owner,
    one_possession,
    record_kept,
    credit_is_balance,
    accepted,
    readable
FROM live_item_created
WHERE item_id = ?
  AND definition_id = ?
  AND owner_subject_id = ?
  AND possessor_subject_id = ?
  AND created_by_event_id = ?
  AND is_fungible = ?
  AND quantity = ?
  AND definition_type IS ?
  AND location_type = ?
  AND location_ref = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_item_created table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_item_created_no_update",
        """
        CREATE TRIGGER live_item_created_no_update
        BEFORE UPDATE ON live_item_created
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_item_created_no_delete",
        """
        CREATE TRIGGER live_item_created_no_delete
        BEFORE DELETE ON live_item_created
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


def _key_bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        raise ItemInstanceError("history_rewrite")
    value = accepted[field]
    if type(value) is not bool:
        raise ItemInstanceError("history_rewrite")
    return 1 if value else 0


def _quantity(accepted: dict[str, object], fungible: int) -> int:
    if "quantity" not in accepted:
        raise ItemInstanceError("history_rewrite")
    value = accepted["quantity"]
    if type(value) is not int:
        raise ItemInstanceError("history_rewrite")
    if fungible:
        if value < 1:
            raise ItemInstanceError("history_rewrite")
    elif value != 1:
        raise ItemInstanceError("history_rewrite")
    return value


def _definition_type(accepted: dict[str, object]) -> str | None:
    if "definition_type" not in accepted:
        raise ItemInstanceError("history_rewrite")
    value = accepted["definition_type"]
    if value is None:
        return None
    if type(value) is not str:
        raise ItemInstanceError("history_rewrite")
    return value


def _plain(accepted: dict[str, object], field: str, expected: str) -> str:
    if field not in accepted:
        return expected
    value = accepted[field]
    if type(value) is not str or value != expected:
        raise ItemInstanceError("history_rewrite")
    return expected


def _created_key(accepted: dict[str, object]) -> tuple[object, ...]:
    fungible = _key_bit(accepted, "is_fungible")
    return (
        _row_kind(accepted),
        *(_text(accepted, field) for field in _TEXT_IDS[:5]),
        fungible,
        _quantity(accepted, fungible),
        _definition_type(accepted),
        *(_text(accepted, field) for field in _TEXT_IDS[5:]),
        _plain(accepted, "event", _EVENT),
        _plain(accepted, "lifecycle", _LIFECYCLE),
        *(_bit(accepted, field) for field in _TRUE_BITS),
        _false_bit(accepted, "credit_is_balance"),
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:11]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_item_create(
    conn: sqlite3.Connection,
    *,
    item_id: object,
    definition_id: object,
    owner_subject_id: object,
    possessor_subject_id: object,
    created_by_event_id: object,
    is_fungible: object,
    quantity: object,
    definition_exists: object,
    definition_may_mint: object,
    definition_type: object,
    location_type: object,
    location_ref: object,
) -> dict[str, object]:
    """Store one accepted create. The same ten do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ItemInstanceError("bad_store")
    accepted = check_item_create(
        item_id=item_id,
        definition_id=definition_id,
        owner_subject_id=owner_subject_id,
        possessor_subject_id=possessor_subject_id,
        created_by_event_id=created_by_event_id,
        is_fungible=is_fungible,
        quantity=quantity,
        definition_exists=definition_exists,
        definition_may_mint=definition_may_mint,
        definition_type=definition_type,
        location_type=location_type,
        location_ref=location_ref,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ItemInstanceError("history_rewrite")
    _no_balance(accepted)
    _planted_off(accepted)
    key = _created_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ItemInstanceError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
