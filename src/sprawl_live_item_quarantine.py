"""Store one live item quarantine after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_item_quarantine accepts it.
This module does not copy those rules.
The check returns kind item_quarantine.
It does not return readable, stored, or an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
The table is live_item_quarantine.
This is not the suspend row.
This store does not call that store.
The suspend row is not replaced.
This store does not call the suspend check.
The clear check stays later.
This store does not call that check.
This store does not call the older governance store.
A quarantine names a reason and an authority.
The owner cannot impose it.
The actors are node_operator and registry.
item_id, actor_role, reason, and authority_ref stay on the row and are the key.
A missing item_id, actor_role, reason, or authority_ref is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
A whitespace one of those is its own row.
A value whose type is not str is history_rewrite.
The same four do not write again.
A different item, actor role, reason, or authority is another row.
This store does not copy the actor set.
A return whose actor_role is a non-empty plain string outside node_operator and
registry is another row when the four differ.
An empty actor_role on the return is history_rewrite.
A whitespace actor_role on the return is its own row.
The check refuses a role outside that set.
The store does not refuse that non-empty plain string again.
This store does not copy the reason rule.
An empty reason on the return is history_rewrite.
A whitespace reason is its own row.
The store does not refuse a non-empty plain string reason again.
This store does not copy the authority rule.
An empty authority_ref on the return is history_rewrite.
A whitespace authority_ref is its own row.
The store does not refuse a non-empty plain string authority again.
event stays on the row as item.status_changed and is not the key.
A missing event still records as item.status_changed.
An event that is not that plain string is history_rewrite.
A string subclass of that event is history_rewrite.
A different event for the same four is history_rewrite.
lifecycle stays on the row as quarantined and is not the key.
A missing lifecycle still records as quarantined.
A lifecycle that is not that plain string is history_rewrite.
A string subclass of that lifecycle is history_rewrite.
A different lifecycle for the same four is history_rewrite.
transfer_blocked stays on the row as true and is not the key.
A missing transfer_blocked still records as true.
A transfer_blocked that is not the bool true is history_rewrite.
A different transfer_blocked for the same four is history_rewrite.
exercise_blocked stays on the row as true and is not the key.
A missing exercise_blocked still records as true.
An exercise_blocked that is not the bool true is history_rewrite.
A different exercise_blocked for the same four is history_rewrite.
holds_sol and writes_balance stay off the row.
The check returns both false.
A missing one of those still records.
True holds_sol, or a holds_sol that is not false, is history_rewrite.
True writes_balance, or a writes_balance that is not false, is history_rewrite.
joins stays off the row.
A missing joins still records.
True joins, or a joins that is not false, is history_rewrite.
The check does not take stored.
A stored bit on the return whose type is not bool returns the result without
a write.
stored true on the return is history_rewrite.
A missing kind still records as item_quarantine.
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

from sprawl_item_governance import ItemGovernanceError, check_item_quarantine

_TABLE = "live_item_quarantine"
_KIND = "item_quarantine"
_EVENT = "item.status_changed"
_LIFECYCLE = "quarantined"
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
CREATE TABLE IF NOT EXISTS live_item_quarantine (
    kind TEXT NOT NULL,
    item_id TEXT NOT NULL,
    actor_role TEXT NOT NULL,
    reason TEXT NOT NULL,
    authority_ref TEXT NOT NULL,
    event TEXT NOT NULL,
    lifecycle TEXT NOT NULL,
    transfer_blocked INTEGER NOT NULL,
    exercise_blocked INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_item_quarantine (
    kind,
    item_id,
    actor_role,
    reason,
    authority_ref,
    event,
    lifecycle,
    transfer_blocked,
    exercise_blocked,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    item_id,
    actor_role,
    reason,
    authority_ref,
    event,
    lifecycle,
    transfer_blocked,
    exercise_blocked,
    accepted,
    readable
FROM live_item_quarantine
WHERE item_id = ?
  AND actor_role = ?
  AND reason = ?
  AND authority_ref = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_item_quarantine table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_item_quarantine_no_update",
        """
        CREATE TRIGGER live_item_quarantine_no_update
        BEFORE UPDATE ON live_item_quarantine
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_item_quarantine_no_delete",
        """
        CREATE TRIGGER live_item_quarantine_no_delete
        BEFORE DELETE ON live_item_quarantine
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


def _quarantine_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _text(accepted, "item_id"),
        _text(accepted, "actor_role"),
        _text(accepted, "reason"),
        _text(accepted, "authority_ref"),
        _event(accepted),
        _lifecycle(accepted),
        _bit(accepted, "transfer_blocked"),
        _bit(accepted, "exercise_blocked"),
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:5]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_item_quarantine(
    conn: sqlite3.Connection,
    *,
    item_id: object,
    actor_role: object,
    reason: object,
    authority_ref: object,
) -> dict[str, object]:
    """Store one accepted quarantine. The same four do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ItemGovernanceError("bad_store")
    accepted = check_item_quarantine(
        item_id=item_id,
        actor_role=actor_role,
        reason=reason,
        authority_ref=authority_ref,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ItemGovernanceError("history_rewrite")
    _no_balance(accepted)
    key = _quarantine_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ItemGovernanceError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
