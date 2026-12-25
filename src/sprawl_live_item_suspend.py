"""Store one live item suspend after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_item_suspend accepts it.
This module does not copy those rules.
The check returns kind item_suspend.
It does not return readable, stored, or an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
The table is live_item_suspend.
This is not the merge row.
This store does not call that store.
The merge row is not replaced.
This store does not call the merge check.
The quarantine check stays later.
This store does not call that check.
This store does not call the older governance store.
A suspend says what a suspended item still allows.
The accepted actions are inspect, and place when the actor is the owner.
item_id, actor_role, and action stay on the row and are the key.
A missing item_id is history_rewrite.
An empty item_id is history_rewrite.
A string subclass of item_id is history_rewrite.
A whitespace item_id is its own row.
actor_role and action are plain strings.
A missing one of those is history_rewrite.
An empty one of those is history_rewrite.
A whitespace one of those is its own row.
A value whose type is not str is history_rewrite.
A string subclass of one of those is history_rewrite.
The same three do not write again.
A different item, actor role, or action is another row.
This store does not copy the role set.
A return whose actor_role is not owner, node_operator, or registry is another
row when the three differ.
The check refuses that role.
The store does not refuse it again.
This store does not copy the action set.
A return whose action is not inspect, transfer, place, or exercise is another
row when the three differ.
The check refuses that action.
The store does not refuse it again.
This store does not copy the block rules.
A return whose action is transfer, or exercise, or place with a role other than
owner, is another row when the three differ.
The check refuses those.
The store does not refuse them again.
event stays on the row as the empty string and is not the key.
A missing event still records as the empty string.
An event that is not that empty plain string is history_rewrite.
A string subclass of that event is history_rewrite.
A different event for the same three is history_rewrite.
The empty event is not a missing id.
lifecycle stays on the row as suspended and is not the key.
A missing lifecycle still records as suspended.
A lifecycle that is not that plain string is history_rewrite.
A string subclass of that lifecycle is history_rewrite.
A different lifecycle for the same three is history_rewrite.
allowed stays on the row as true and is not the key.
A missing allowed still records as true.
An allowed that is not the bool true is history_rewrite.
A different allowed for the same three is history_rewrite.
exercised stays off the row.
The check returns exercised false.
A missing exercised still records.
True exercised, or an exercised that is not false, is history_rewrite.
holds_sol and writes_balance stay off the row.
joins stays off the row.
A missing joins still records.
True joins, or a joins that is not false, is history_rewrite.
The check does not take stored.
A stored bit on the return whose type is not bool returns the result without
a write.
stored true on the return is history_rewrite.
A missing kind still records as item_suspend.
A kind that is not that plain string is history_rewrite.
A string subclass of that kind is history_rewrite.
A false closed flag still records the row and stays off it.
A true stores flag is history_rewrite.
A false stores flag still records the row and stays off it.
The check does not move the item and it does not join.
This store does not move the item and it does not join.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_item_governance import ItemGovernanceError, check_item_suspend

_TABLE = "live_item_suspend"
_KIND = "item_suspend"
_EVENT = ""
_LIFECYCLE = "suspended"
_OFF = (
    "joins",
    "holds_sol",
    "writes_balance",
    "credit_is_balance",
    "exercised",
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
CREATE TABLE IF NOT EXISTS live_item_suspend (
    kind TEXT NOT NULL,
    item_id TEXT NOT NULL,
    actor_role TEXT NOT NULL,
    action TEXT NOT NULL,
    event TEXT NOT NULL,
    lifecycle TEXT NOT NULL,
    allowed INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_item_suspend (
    kind,
    item_id,
    actor_role,
    action,
    event,
    lifecycle,
    allowed,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    item_id,
    actor_role,
    action,
    event,
    lifecycle,
    allowed,
    accepted,
    readable
FROM live_item_suspend
WHERE item_id = ?
  AND actor_role = ?
  AND action = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_item_suspend table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_item_suspend_no_update",
        """
        CREATE TRIGGER live_item_suspend_no_update
        BEFORE UPDATE ON live_item_suspend
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_item_suspend_no_delete",
        """
        CREATE TRIGGER live_item_suspend_no_delete
        BEFORE DELETE ON live_item_suspend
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
            raise ItemGovernanceError("history_rewrite")


def _row_kind(accepted: dict[str, object]) -> str:
    if "kind" not in accepted:
        return _KIND
    value = accepted["kind"]
    if type(value) is not str or value != _KIND:
        raise ItemGovernanceError("history_rewrite")
    return _KIND


def _bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 1
    value = accepted[field]
    if type(value) is not bool or value is not True:
        raise ItemGovernanceError("history_rewrite")
    return 1


def _text(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ItemGovernanceError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise ItemGovernanceError("history_rewrite")
    return value


def _event(accepted: dict[str, object]) -> str:
    if "event" not in accepted:
        return _EVENT
    value = accepted["event"]
    if type(value) is not str or value != _EVENT:
        raise ItemGovernanceError("history_rewrite")
    return _EVENT


def _lifecycle(accepted: dict[str, object]) -> str:
    if "lifecycle" not in accepted:
        return _LIFECYCLE
    value = accepted["lifecycle"]
    if type(value) is not str or value != _LIFECYCLE:
        raise ItemGovernanceError("history_rewrite")
    return _LIFECYCLE


def _suspend_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _text(accepted, "item_id"),
        _text(accepted, "actor_role"),
        _text(accepted, "action"),
        _event(accepted),
        _lifecycle(accepted),
        _bit(accepted, "allowed"),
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


def store_item_suspend(
    conn: sqlite3.Connection,
    *,
    item_id: object,
    actor_role: object,
    action: object,
) -> dict[str, object]:
    """Store one accepted suspend. The same three do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ItemGovernanceError("bad_store")
    accepted = check_item_suspend(
        item_id=item_id,
        actor_role=actor_role,
        action=action,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ItemGovernanceError("history_rewrite")
    _no_balance(accepted)
    key = _suspend_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ItemGovernanceError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
