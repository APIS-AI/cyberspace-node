"""Store one live bouncer acceptance claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_bouncer_acceptance accepts it.
This module does not copy those rules.
The check returns kind bouncer_acceptance, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
The table is live_bouncer_acceptance.
This is not live_bouncer_lifecycle.
This store does not call that store.
The lifecycle row is not replaced.
There is one accepted row.
Read that one row.
Do not key a second row.
The same claim does not write again.
A different row is history_rewrite.
sufficient, implemented, built, next, hidden_call, undocumented_signal,
core_database, unsandboxed, and side_channel stay on the row and are not a
second key.
sufficient is true.
A missing sufficient still records as true.
A sufficient that is not true is history_rewrite.
A value whose type is not bool is history_rewrite.
implemented is false.
built is false.
A missing one of those still records as false.
True, or a value that is not a bool, is history_rewrite.
next stays on the row.
The three are stored as newline-separated text, with no trailing newline:
manifest, skeleton, host_tasks.
A missing next still records as that text.
A list, a tuple subclass, a string subclass of an item, or a different tuple
is history_rewrite.
hidden_call, undocumented_signal, core_database, unsandboxed, and
side_channel stay on the row as false.
A missing one of those still records as false.
True, or a value that is not a bool, is history_rewrite.
A different one of those fields for the one row is history_rewrite.
joins stays off the row.
A missing joins still records.
True joins, or a joins that is not false, is history_rewrite.
A non-bool joins that the check accepts still records, and joins stays
false on the return.
holds_sol, writes_balance, and routes_sol stay off the row.
builds stays off the row.
The check does not return it.
It returns built.
A planted builds is history_rewrite.
A null builds still records the row and stays off it.
The check does not take stored.
A stored bit on the return whose type is not bool returns the result without
a write.
stored true on the return is history_rewrite.
A missing kind still records as bouncer_acceptance.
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
It does not build the manifest, the skeleton, or the host tasks.
It does not join.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_bouncer_flow import ObservationError, check_bouncer_acceptance

_TABLE = "live_bouncer_acceptance"
_KIND = "bouncer_acceptance"
_NEXT = ("manifest", "skeleton", "host_tasks")
_FALSE_FIELDS = (
    "implemented",
    "built",
    "hidden_call",
    "undocumented_signal",
    "core_database",
    "unsandboxed",
    "side_channel",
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
_PLANTED = ("builds",)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_bouncer_acceptance (
    kind TEXT NOT NULL,
    sufficient INTEGER NOT NULL,
    implemented INTEGER NOT NULL,
    built INTEGER NOT NULL,
    next TEXT NOT NULL,
    hidden_call INTEGER NOT NULL,
    undocumented_signal INTEGER NOT NULL,
    core_database INTEGER NOT NULL,
    unsandboxed INTEGER NOT NULL,
    side_channel INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_bouncer_acceptance (
    kind,
    sufficient,
    implemented,
    built,
    next,
    hidden_call,
    undocumented_signal,
    core_database,
    unsandboxed,
    side_channel,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    sufficient,
    implemented,
    built,
    next,
    hidden_call,
    undocumented_signal,
    core_database,
    unsandboxed,
    side_channel,
    accepted,
    readable
FROM live_bouncer_acceptance
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_bouncer_acceptance table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_bouncer_acceptance_no_update",
        """
        CREATE TRIGGER live_bouncer_acceptance_no_update
        BEFORE UPDATE ON live_bouncer_acceptance
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_bouncer_acceptance_no_delete",
        """
        CREATE TRIGGER live_bouncer_acceptance_no_delete
        BEFORE DELETE ON live_bouncer_acceptance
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


def _false_bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 0
    value = accepted[field]
    if type(value) is not bool or value is not False:
        raise ObservationError("history_rewrite")
    return 0


def _lines(accepted: dict[str, object]) -> str:
    text = "\n".join(_NEXT)
    if "next" not in accepted:
        return text
    value = accepted["next"]
    if type(value) is not tuple or len(value) != len(_NEXT):
        raise ObservationError("history_rewrite")
    for item, wanted in zip(value, _NEXT):
        if type(item) is not str or item != wanted:
            raise ObservationError("history_rewrite")
    return text


def _acceptance_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _bit(accepted, "sufficient"),
        *(_false_bit(accepted, field) for field in _FALSE_FIELDS[:2]),
        _lines(accepted),
        *(_false_bit(accepted, field) for field in _FALSE_FIELDS[2:]),
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(conn: sqlite3.Connection) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    rows = conn.execute(_READ).fetchall()
    if not rows:
        return None
    if len(rows) != 1:
        raise ObservationError("history_rewrite")
    return rows[0]


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_bouncer_acceptance(
    conn: sqlite3.Connection,
    *,
    hidden_call: object = False,
    undocumented_signal: object = False,
    core_database: object = False,
    unsandboxed: object = False,
    side_channel: object = False,
    implemented: object = False,
    builds: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store the one accepted bar. The same claim does not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_bouncer_acceptance(
        hidden_call=hidden_call,
        undocumented_signal=undocumented_signal,
        core_database=core_database,
        unsandboxed=unsandboxed,
        side_channel=side_channel,
        implemented=implemented,
        builds=builds,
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
    key = _acceptance_key(accepted)
    found = _fetch(conn)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
