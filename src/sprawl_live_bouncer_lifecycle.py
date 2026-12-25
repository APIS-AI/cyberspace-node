"""Store one live bouncer lifecycle claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_bouncer_lifecycle accepts it.
This module does not copy those rules.
The check returns kind bouncer_lifecycle, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
The table is live_bouncer_lifecycle.
This is not live_bouncer_flow.
This store does not call that store.
The flow row is not replaced.
The check does not stop the plugin.
event_kind and resubscribed stay on the row and are the key.
A missing event_kind is history_rewrite.
An empty event_kind is history_rewrite.
An event that is not one of the four is history_rewrite.
A string subclass of that event is history_rewrite.
resubscribed is true or false.
It is never null.
A missing resubscribed is history_rewrite.
A value whose type is not bool is history_rewrite.
True and false are different rows.
resubscribed true is a row only for plugin.on_subscription_terminated.
resubscribed true on another event is history_rewrite.
The same pair does not write again.
Compare resubscribed with =.
There is no null.
idle, exited, reduced, flushed, sqlite_closed, acting, and unsandboxed stay
on the row and are not the key.
A missing one of those still records as the bit for that pair.
A value that is not that bool is history_rewrite.
A revoked row is idle.
A terminated row is idle.
A disable row is exited, flushed, and sqlite_closed.
A warning row is reduced.
A different one of those bits for the same pair is history_rewrite.
joins stays off the row.
A missing joins still records.
True joins, or a joins that is not false, is history_rewrite.
A non-bool joins that the check accepts still records, and joins stays
false on the return.
permission_ready, keeps_acting, flushes, closes_sqlite, exits_in_window,
reduces, finishes_current, expensive, and runs_unsandboxed stay off the row.
The check does not return them.
A planted one of those is history_rewrite.
A null one of those still records the row and stays off it.
holds_sol, writes_balance, and routes_sol stay off the row.
The check does not take stored.
A stored bit on the return whose type is not bool returns the result without
a write.
stored true on the return is history_rewrite.
A missing kind still records as bouncer_lifecycle.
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
It does not stop the plugin.
It does not flush.
It does not close sqlite.
It does not resubscribe.
It does not join.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_bouncer_flow import ObservationError, check_bouncer_lifecycle

_TABLE = "live_bouncer_lifecycle"
_KIND = "bouncer_lifecycle"
_REVOKED = "plugin.on_permission_revoked"
_TERMINATED = "plugin.on_subscription_terminated"
_DISABLE = "plugin.on_disable"
_WARNING = "plugin.on_sandbox_warning"
_EVENTS = frozenset({_REVOKED, _TERMINATED, _DISABLE, _WARNING})
_STATE_FIELDS = (
    "idle",
    "exited",
    "reduced",
    "flushed",
    "sqlite_closed",
    "acting",
    "unsandboxed",
)
_IDLE = (True, False, False, False, False, False, False)
_STATES = {
    _REVOKED: _IDLE,
    _TERMINATED: _IDLE,
    _DISABLE: (False, True, False, True, True, False, False),
    _WARNING: (False, False, True, False, False, False, False),
}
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
    "permission_ready",
    "keeps_acting",
    "flushes",
    "closes_sqlite",
    "exits_in_window",
    "reduces",
    "finishes_current",
    "expensive",
    "runs_unsandboxed",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_bouncer_lifecycle (
    kind TEXT NOT NULL,
    event_kind TEXT NOT NULL,
    resubscribed INTEGER NOT NULL,
    idle INTEGER NOT NULL,
    exited INTEGER NOT NULL,
    reduced INTEGER NOT NULL,
    flushed INTEGER NOT NULL,
    sqlite_closed INTEGER NOT NULL,
    acting INTEGER NOT NULL,
    unsandboxed INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_bouncer_lifecycle (
    kind,
    event_kind,
    resubscribed,
    idle,
    exited,
    reduced,
    flushed,
    sqlite_closed,
    acting,
    unsandboxed,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    event_kind,
    resubscribed,
    idle,
    exited,
    reduced,
    flushed,
    sqlite_closed,
    acting,
    unsandboxed,
    accepted,
    readable
FROM live_bouncer_lifecycle
WHERE event_kind = ?
  AND resubscribed = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_bouncer_lifecycle table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_bouncer_lifecycle_no_update",
        """
        CREATE TRIGGER live_bouncer_lifecycle_no_update
        BEFORE UPDATE ON live_bouncer_lifecycle
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_bouncer_lifecycle_no_delete",
        """
        CREATE TRIGGER live_bouncer_lifecycle_no_delete
        BEFORE DELETE ON live_bouncer_lifecycle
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


def _planted_off(accepted: dict[str, object]) -> None:
    for name in _PLANTED:
        if name not in accepted:
            continue
        if accepted[name] is not None:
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


def _flag(accepted: dict[str, object], field: str, expected: bool) -> int:
    if field not in accepted:
        return 1 if expected else 0
    value = accepted[field]
    if type(value) is not bool or value is not expected:
        raise ObservationError("history_rewrite")
    return 1 if expected else 0


def _event(accepted: dict[str, object]) -> str:
    if "event_kind" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["event_kind"]
    if type(value) is not str or value not in _EVENTS:
        raise ObservationError("history_rewrite")
    return value


def _resubscribed(accepted: dict[str, object], event_kind: str) -> int:
    if "resubscribed" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["resubscribed"]
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    if value is True and event_kind != _TERMINATED:
        raise ObservationError("history_rewrite")
    return 1 if value else 0


def _state(accepted: dict[str, object], event_kind: str) -> tuple[int, ...]:
    expected = _STATES[event_kind]
    return tuple(
        _flag(accepted, field, bit)
        for field, bit in zip(_STATE_FIELDS, expected)
    )


def _lifecycle_key(accepted: dict[str, object]) -> tuple[object, ...]:
    event_kind = _event(accepted)
    return (
        _row_kind(accepted),
        event_kind,
        _resubscribed(accepted, event_kind),
        *_state(accepted, event_kind),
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


def store_bouncer_lifecycle(
    conn: sqlite3.Connection,
    *,
    event_kind: object,
    keeps_acting: object = False,
    resubscribes: object = False,
    permission_ready: object = False,
    flushes: object = False,
    closes_sqlite: object = False,
    exits_in_window: object = False,
    reduces: object = False,
    finishes_current: object = False,
    expensive: object = False,
    runs_unsandboxed: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted lifecycle claim. The same pair does not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_bouncer_lifecycle(
        event_kind=event_kind,
        keeps_acting=keeps_acting,
        resubscribes=resubscribes,
        permission_ready=permission_ready,
        flushes=flushes,
        closes_sqlite=closes_sqlite,
        exits_in_window=exits_in_window,
        reduces=reduces,
        finishes_current=finishes_current,
        expensive=expensive,
        runs_unsandboxed=runs_unsandboxed,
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
    _planted_off(accepted)
    key = _lifecycle_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
