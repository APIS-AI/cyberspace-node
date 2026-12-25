"""Store one live wrapped action after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_wrapped_action accepts it.
This module does not copy those rules.
The check returns kind wrapped_action.
It does not return readable, stored, or an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
The table is live_wrapped_action.
The table is append only.
This is not the wrap row.
This store does not call that store.
The wrap row is not replaced.
This store does not call the wrap check or the unwrap check.
This store does not call the destroy store.
The bridge stays custodian.
The record stays readable.
wrap_id, item_id, owner_subject_id, bridge_subject_id, action, and lifecycle
stay on the row and are the key.
A missing one of those is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
A whitespace one of those is its own row.
A value whose type is not str is history_rewrite.
The same six do not write again.
A different wrap, item, owner, bridge, action, or lifecycle is another row.
This store does not copy the action set.
A return whose action is a non-empty plain string outside the accepted
actions is another row when the six differ.
An empty action on the return is history_rewrite.
A whitespace action on the return is its own row.
The store does not refuse that non-empty plain string again.
This store does not copy the lifecycle set.
A return whose lifecycle is a non-empty plain string outside the accepted
lifecycles is another row when the six differ.
An empty lifecycle on the return is history_rewrite.
A whitespace lifecycle on the return is its own row.
The store does not refuse that non-empty plain string again.
This store does not copy the same-party rule, the two-active rule, the
mismatch rule, or the transfer and second-wrap blocks.
ordinary_transfer_blocked, external_active, and native_active stay on the
row and are not the key.
There is no single default.
A missing one of those is history_rewrite.
A value whose type is not bool is history_rewrite.
A different one of those for the same six is history_rewrite.
The store does not recompute them from the lifecycle.
holds_sol, writes_balance, and item_deleted stay off the row.
The check returns each false.
A missing one of those still records.
True, or a value that is not false, is history_rewrite.
owner_changed stays off the row.
The check does not return it.
A missing owner_changed still records.
True owner_changed, or an owner_changed that is not false, is history_rewrite.
joins stays off the row.
A missing joins still records.
True joins, or a joins that is not false, is history_rewrite.
The check does not take stored.
A stored bit on the return whose type is not bool returns the result without
a write.
stored true on the return is history_rewrite.
A missing kind still records as wrapped_action.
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

from sprawl_wrapped_item import WrappedItemError, check_wrapped_action

_TABLE = "live_wrapped_action"
_KIND = "wrapped_action"
_OFF = (
    "joins",
    "holds_sol",
    "writes_balance",
    "item_deleted",
    "owner_changed",
    "credit_is_balance",
    "deleted",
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
CREATE TABLE IF NOT EXISTS live_wrapped_action (
    kind TEXT NOT NULL,
    wrap_id TEXT NOT NULL,
    item_id TEXT NOT NULL,
    owner_subject_id TEXT NOT NULL,
    bridge_subject_id TEXT NOT NULL,
    action TEXT NOT NULL,
    lifecycle TEXT NOT NULL,
    ordinary_transfer_blocked INTEGER NOT NULL,
    external_active INTEGER NOT NULL,
    native_active INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_wrapped_action (
    kind,
    wrap_id,
    item_id,
    owner_subject_id,
    bridge_subject_id,
    action,
    lifecycle,
    ordinary_transfer_blocked,
    external_active,
    native_active,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    wrap_id,
    item_id,
    owner_subject_id,
    bridge_subject_id,
    action,
    lifecycle,
    ordinary_transfer_blocked,
    external_active,
    native_active,
    accepted,
    readable
FROM live_wrapped_action
WHERE wrap_id = ?
  AND item_id = ?
  AND owner_subject_id = ?
  AND bridge_subject_id = ?
  AND action = ?
  AND lifecycle = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_wrapped_action table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_wrapped_action_no_update",
        """
        CREATE TRIGGER live_wrapped_action_no_update
        BEFORE UPDATE ON live_wrapped_action
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_wrapped_action_no_delete",
        """
        CREATE TRIGGER live_wrapped_action_no_delete
        BEFORE DELETE ON live_wrapped_action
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
            raise WrappedItemError("history_rewrite")


def _row_kind(accepted: dict[str, object]) -> str:
    if "kind" not in accepted:
        return _KIND
    value = accepted["kind"]
    if type(value) is not str or value != _KIND:
        raise WrappedItemError("history_rewrite")
    return _KIND


def _bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 1
    value = accepted[field]
    if type(value) is not bool or value is not True:
        raise WrappedItemError("history_rewrite")
    return 1


def _text(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise WrappedItemError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise WrappedItemError("history_rewrite")
    return value


def _present_bool(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        raise WrappedItemError("history_rewrite")
    value = accepted[field]
    if type(value) is not bool:
        raise WrappedItemError("history_rewrite")
    if value is True:
        return 1
    return 0


def _action_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _text(accepted, "wrap_id"),
        _text(accepted, "item_id"),
        _text(accepted, "owner_subject_id"),
        _text(accepted, "bridge_subject_id"),
        _text(accepted, "action"),
        _text(accepted, "lifecycle"),
        _present_bool(accepted, "ordinary_transfer_blocked"),
        _present_bool(accepted, "external_active"),
        _present_bool(accepted, "native_active"),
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


def store_wrapped_action(
    conn: sqlite3.Connection,
    *,
    wrap_id: object,
    item_id: object,
    owner_subject_id: object,
    bridge_subject_id: object,
    lifecycle: object,
    action: object,
    external_active: object,
    native_active: object,
    owner_changed: object,
    item_deleted: object,
    holds_sol: object,
    writes_balance: object,
) -> dict[str, object]:
    """Store one accepted action. The same six do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise WrappedItemError("bad_store")
    accepted = check_wrapped_action(
        wrap_id=wrap_id,
        item_id=item_id,
        owner_subject_id=owner_subject_id,
        bridge_subject_id=bridge_subject_id,
        lifecycle=lifecycle,
        action=action,
        external_active=external_active,
        native_active=native_active,
        owner_changed=owner_changed,
        item_deleted=item_deleted,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise WrappedItemError("history_rewrite")
    _no_balance(accepted)
    key = _action_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise WrappedItemError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
