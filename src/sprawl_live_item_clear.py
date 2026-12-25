"""Store one live item clear after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_item_clear accepts it.
This module does not copy those rules.
The check returns kind item_clear.
It does not return readable, stored, or an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
The table is live_item_clear.
The table is append only.
This is not the quarantine row.
This store does not call that store.
The quarantine row is not replaced.
This store does not call the quarantine check.
The destroy check stays later.
This store does not call that check.
This store does not call the older governance store.
A clear lifts a suspension or resolves a quarantine.
The record stays.
item_id, from_lifecycle, to_lifecycle, imposer_role, actor_role, and
dispute_resolved stay on the row and are the key.
A missing item_id, from_lifecycle, to_lifecycle, imposer_role, or actor_role
is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
A whitespace one of those is its own row.
A value whose type is not str is history_rewrite.
dispute_resolved is a bool on the return and an integer on the row.
False is 0.
True is 1.
A missing dispute_resolved is history_rewrite.
A dispute_resolved whose type is not bool is history_rewrite.
The same six do not write again.
A different item, from lifecycle, to lifecycle, imposer, actor, or dispute bit
is another row.
This store does not copy the state set.
A return whose from_lifecycle is a non-empty plain string outside suspended
and quarantined is another row when the six differ.
An empty from_lifecycle on the return is history_rewrite.
A whitespace from_lifecycle on the return is its own row.
The check refuses a from_lifecycle outside suspended and quarantined.
The store does not refuse that non-empty plain string again.
This store does not copy the transition set.
A return whose to_lifecycle is a non-empty plain string outside the accepted
target is another row when the six differ.
An empty to_lifecycle on the return is history_rewrite.
A whitespace to_lifecycle on the return is its own row.
The store does not refuse that non-empty plain string again.
This store does not copy the rank rule.
A return whose actor rank is below the imposer, with dispute_resolved false,
is another row when the six differ.
The check refuses that pair.
The store does not refuse it again.
event stays on the row and is not the key.
There is no single default.
A missing event is history_rewrite.
An empty event is history_rewrite.
A string subclass of event is history_rewrite.
An event that is not item.status_changed or item.destroyed is history_rewrite.
A different event for the same six is history_rewrite.
This store does not copy the destroyed-event rule.
A return whose event is item.destroyed while to_lifecycle is active still
records when the six are new.
A return whose event is item.status_changed while to_lifecycle is destroyed
still records when the six are new.
lifecycle stays on the row and is not the key.
There is no single default.
A missing lifecycle is history_rewrite.
An empty lifecycle is history_rewrite.
A string subclass of lifecycle is history_rewrite.
A whitespace lifecycle is its own value on a new six.
A different lifecycle for the same six is history_rewrite.
This store does not require lifecycle to equal to_lifecycle.
record_kept stays on the row as true and is not the key.
A missing record_kept still records as true.
A record_kept that is not the bool true is history_rewrite.
A different record_kept for the same six is history_rewrite.
deleted stays off the row.
The check returns deleted false.
A missing deleted still records.
True deleted, or a deleted that is not false, is history_rewrite.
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
A missing kind still records as item_clear.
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

from sprawl_item_governance import ItemGovernanceError, check_item_clear

_TABLE = "live_item_clear"
_KIND = "item_clear"
_EVENTS = frozenset({"item.status_changed", "item.destroyed"})
_OFF = (
    "joins",
    "holds_sol",
    "writes_balance",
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
CREATE TABLE IF NOT EXISTS live_item_clear (
    kind TEXT NOT NULL,
    item_id TEXT NOT NULL,
    from_lifecycle TEXT NOT NULL,
    to_lifecycle TEXT NOT NULL,
    imposer_role TEXT NOT NULL,
    actor_role TEXT NOT NULL,
    dispute_resolved INTEGER NOT NULL,
    event TEXT NOT NULL,
    lifecycle TEXT NOT NULL,
    record_kept INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_item_clear (
    kind,
    item_id,
    from_lifecycle,
    to_lifecycle,
    imposer_role,
    actor_role,
    dispute_resolved,
    event,
    lifecycle,
    record_kept,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    item_id,
    from_lifecycle,
    to_lifecycle,
    imposer_role,
    actor_role,
    dispute_resolved,
    event,
    lifecycle,
    record_kept,
    accepted,
    readable
FROM live_item_clear
WHERE item_id = ?
  AND from_lifecycle = ?
  AND to_lifecycle = ?
  AND imposer_role = ?
  AND actor_role = ?
  AND dispute_resolved = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_item_clear table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_item_clear_no_update",
        """
        CREATE TRIGGER live_item_clear_no_update
        BEFORE UPDATE ON live_item_clear
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_item_clear_no_delete",
        """
        CREATE TRIGGER live_item_clear_no_delete
        BEFORE DELETE ON live_item_clear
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
        raise ItemGovernanceError("history_rewrite")
    value = accepted["event"]
    if type(value) is not str or value not in _EVENTS:
        raise ItemGovernanceError("history_rewrite")
    return value


def _lifecycle(accepted: dict[str, object]) -> str:
    if "lifecycle" not in accepted:
        raise ItemGovernanceError("history_rewrite")
    value = accepted["lifecycle"]
    if type(value) is not str or value == "":
        raise ItemGovernanceError("history_rewrite")
    return value


def _dispute(accepted: dict[str, object]) -> int:
    if "dispute_resolved" not in accepted:
        raise ItemGovernanceError("history_rewrite")
    value = accepted["dispute_resolved"]
    if type(value) is not bool:
        raise ItemGovernanceError("history_rewrite")
    if value:
        return 1
    return 0


def _clear_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _text(accepted, "item_id"),
        _text(accepted, "from_lifecycle"),
        _text(accepted, "to_lifecycle"),
        _text(accepted, "imposer_role"),
        _text(accepted, "actor_role"),
        _dispute(accepted),
        _event(accepted),
        _lifecycle(accepted),
        _bit(accepted, "record_kept"),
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


def store_item_clear(
    conn: sqlite3.Connection,
    *,
    item_id: object,
    from_lifecycle: object,
    to_lifecycle: object,
    imposer_role: object,
    actor_role: object,
    dispute_resolved: object,
) -> dict[str, object]:
    """Store one accepted clear. The same six do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ItemGovernanceError("bad_store")
    accepted = check_item_clear(
        item_id=item_id,
        from_lifecycle=from_lifecycle,
        to_lifecycle=to_lifecycle,
        imposer_role=imposer_role,
        actor_role=actor_role,
        dispute_resolved=dispute_resolved,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ItemGovernanceError("history_rewrite")
    _no_balance(accepted)
    key = _clear_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ItemGovernanceError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
