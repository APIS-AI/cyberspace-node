"""Store one live bouncer flow claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_bouncer_flow accepts it.
This module does not copy those rules.
The check returns kind bouncer_flow, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
The table is live_bouncer_flow.
This is not live_bouncer_storage.
This store does not call that store.
The storage row is not replaced.
The happy path is ten steps.
A confirmation tail is not an eleventh step.
The check does not run the path.
action_id and confirmation stay on the row and are the key.
A missing action_id is history_rewrite.
An empty action_id is history_rewrite.
An action id that is not room.allow_join or room.deny_join is history_rewrite.
A string subclass of that action id is history_rewrite.
confirmation may be an empty string.
It may be room.on_join.
A missing confirmation is history_rewrite.
A confirmation whose type is not str is history_rewrite.
A string subclass of that confirmation is history_rewrite.
A confirmation that is not empty and is not room.on_join is history_rewrite.
The same pair does not write again.
steps stay on the row and are not the key.
The ten are stored as newline-separated text, with no trailing newline.
A missing steps still records as that text.
A list, a tuple subclass, a string subclass of an item, or a different
tuple is history_rewrite.
executed and confirmation_delivered stay on the row as false and are not
the key.
A missing one of those still records as false.
True, or a value that is not a bool, is history_rewrite.
A different steps, executed, or confirmation_delivered for the same pair
is history_rewrite.
joins stays off the row.
A missing joins still records.
True joins, or a joins that is not false, is history_rewrite.
A non-bool joins that the check accepts still records, and joins stays
false on the return.
holds_sol, writes_balance, and routes_sol stay off the row.
The check does not take stored.
A stored bit on the return whose type is not bool returns the result without
a write.
stored true on the return is history_rewrite.
A missing kind still records as bouncer_flow.
A kind that is not that plain string is history_rewrite.
A string subclass of that kind is history_rewrite.
A false closed flag still records the row and stays off it.
A true stores flag is history_rewrite.
A false stores flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not run the path.
It does not join.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_bouncer_flow import ObservationError, check_bouncer_flow

_TABLE = "live_bouncer_flow"
_KIND = "bouncer_flow"
_STEPS = (
    "sandbox",
    "host.get_context",
    "host.get_permissions",
    "state.sqlite",
    "room.on_join_request",
    "signal.event",
    "evaluate",
    "host_action",
    "admission_log",
    "event.ack",
)
_ACTIONS = frozenset({"room.allow_join", "room.deny_join"})
_CONFIRM = "room.on_join"
_CONFIRMATIONS = frozenset({"", _CONFIRM})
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
CREATE TABLE IF NOT EXISTS live_bouncer_flow (
    kind TEXT NOT NULL,
    action_id TEXT NOT NULL,
    confirmation TEXT NOT NULL,
    steps TEXT NOT NULL,
    executed INTEGER NOT NULL,
    confirmation_delivered INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_bouncer_flow (
    kind,
    action_id,
    confirmation,
    steps,
    executed,
    confirmation_delivered,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    action_id,
    confirmation,
    steps,
    executed,
    confirmation_delivered,
    accepted,
    readable
FROM live_bouncer_flow
WHERE action_id = ?
  AND confirmation = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_bouncer_flow table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_bouncer_flow_no_update",
        """
        CREATE TRIGGER live_bouncer_flow_no_update
        BEFORE UPDATE ON live_bouncer_flow
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_bouncer_flow_no_delete",
        """
        CREATE TRIGGER live_bouncer_flow_no_delete
        BEFORE DELETE ON live_bouncer_flow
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
            raise ObservationError("history_rewrite")


def _row_kind(accepted: dict[str, object]) -> str:
    if "kind" not in accepted:
        return _KIND
    value = accepted["kind"]
    if type(value) is not str or value != _KIND:
        raise ObservationError("history_rewrite")
    return _KIND


def _bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 1
    value = accepted[field]
    if type(value) is not bool or value is not True:
        raise ObservationError("history_rewrite")
    return 1


def _false_bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 0
    value = accepted[field]
    if type(value) is not bool or value is not False:
        raise ObservationError("history_rewrite")
    return 0


def _action(accepted: dict[str, object]) -> str:
    if "action_id" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["action_id"]
    if type(value) is not str or value not in _ACTIONS:
        raise ObservationError("history_rewrite")
    return value


def _confirmation(accepted: dict[str, object]) -> str:
    if "confirmation" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["confirmation"]
    if type(value) is not str or value not in _CONFIRMATIONS:
        raise ObservationError("history_rewrite")
    return value


def _lines(accepted: dict[str, object]) -> str:
    text = "\n".join(_STEPS)
    if "steps" not in accepted:
        return text
    value = accepted["steps"]
    if type(value) is not tuple or len(value) != len(_STEPS):
        raise ObservationError("history_rewrite")
    for item, wanted in zip(value, _STEPS):
        if type(item) is not str or item != wanted:
            raise ObservationError("history_rewrite")
    return text


def _flow_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _action(accepted),
        _confirmation(accepted),
        _lines(accepted),
        _false_bit(accepted, "executed"),
        _false_bit(accepted, "confirmation_delivered"),
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:3]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_bouncer_flow(
    conn: sqlite3.Connection,
    *,
    steps: object,
    action_id: object,
    confirmation: object = False,
    delivered: object = False,
    executes: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted flow claim. The same pair does not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_bouncer_flow(
        steps=steps,
        action_id=action_id,
        confirmation=confirmation,
        delivered=delivered,
        executes=executes,
        joins=joins,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _flow_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
