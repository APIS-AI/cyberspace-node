"""Store one live stream fidelity after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_stream_fidelity accepts it.
This module does not copy those rules.
The check returns kind stream_fidelity.
A missing kind still records as stream_fidelity.
A kind that is not that plain string is history_rewrite.
A string subclass of that kind is history_rewrite.
The check returns readable true and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
A readable bit that is not true is history_rewrite.
The table is live_stream_fidelity.
The table is append only.
This is not the stream pull row.
This store does not call that store.
The pull row is not replaced.
This store does not call the room interior store.
A subscriber takes the maximum.
The record stays readable.
family, name, and fidelity stay on the row and are the key.
A missing family, name, or fidelity is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
A whitespace one of those is its own row.
A value whose type is not str is history_rewrite.
None is history_rewrite.
The same three do not write again.
A different family, name, or fidelity is another row.
This store does not copy the family set, the name catalogs, or the fidelity set.
A return whose family is a non-empty plain string is that row.
A return whose name is a non-empty plain string is that row.
A return whose fidelity is a non-empty plain string is that row.
The store does not refuse that non-empty plain string again.
The check already shows a user datastream name stripped and lowered.
This store does not strip the name again.
folded and derivative stay on the row and are not the key.
There is no single default.
A missing one of those is history_rewrite.
A value whose type is not bool is history_rewrite.
True is 1 and false is 0.
A different one of those for the same three is history_rewrite.
The store does not recompute them from the fidelity or the name.
predicted stays on the row as false and is not the key.
A missing predicted still records as false.
True predicted, or a predicted that is not false, is history_rewrite.
A different predicted for the same three is history_rewrite.
holds_sol, writes_balance, and routes_sol stay off the row.
The check returns each false.
A missing one of those still records.
True, or a value that is not false, is history_rewrite.
ghost, requested, and wake_interval stay off the row.
A missing one of those still records.
A value that is not false is history_rewrite.
joins stays off the row.
A missing joins still records.
True joins, or a joins that is not false, is history_rewrite.
The check returns stored false.
A stored bit on the return whose type is not bool returns the result without
a write.
stored true on the return is history_rewrite.
A false closed flag still records the row and stays off it.
A true stores flag is history_rewrite.
A false stores flag still records the row and stays off it.
The check does not deliver an event and it does not join.
This store does not deliver an event and it does not join.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_stream_fidelity import ObservationError, check_stream_fidelity

_TABLE = "live_stream_fidelity"
_KIND = "stream_fidelity"
_OFF = (
    "joins",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "credit_is_balance",
    "deleted",
    "stored",
    "stores",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
    "closed",
    "ghost",
    "requested",
    "wake_interval",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_stream_fidelity (
    kind TEXT NOT NULL,
    family TEXT NOT NULL,
    name TEXT NOT NULL,
    fidelity TEXT NOT NULL,
    folded INTEGER NOT NULL,
    derivative INTEGER NOT NULL,
    predicted INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_stream_fidelity (
    kind,
    family,
    name,
    fidelity,
    folded,
    derivative,
    predicted,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    family,
    name,
    fidelity,
    folded,
    derivative,
    predicted,
    accepted,
    readable
FROM live_stream_fidelity
WHERE family = ?
  AND name = ?
  AND fidelity = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_stream_fidelity table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_stream_fidelity_no_update",
        """
        CREATE TRIGGER live_stream_fidelity_no_update
        BEFORE UPDATE ON live_stream_fidelity
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_stream_fidelity_no_delete",
        """
        CREATE TRIGGER live_stream_fidelity_no_delete
        BEFORE DELETE ON live_stream_fidelity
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


def _text(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _choice(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    if value is True:
        return 1
    return 0


def _false_bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 0
    value = accepted[field]
    if type(value) is not bool or value is not False:
        raise ObservationError("history_rewrite")
    return 0


def _fidelity_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _text(accepted, "family"),
        _text(accepted, "name"),
        _text(accepted, "fidelity"),
        _choice(accepted, "folded"),
        _choice(accepted, "derivative"),
        _false_bit(accepted, "predicted"),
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


def store_stream_fidelity(
    conn: sqlite3.Connection,
    *,
    family: object,
    name: object,
    fidelity: object = None,
    requested: object = None,
    ghost: object = False,
    predicted: object = False,
    wake_interval: object = None,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted maximum. The same family, name, and fidelity do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_stream_fidelity(
        family=family,
        name=name,
        fidelity=fidelity,
        requested=requested,
        ghost=ghost,
        predicted=predicted,
        wake_interval=wake_interval,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _fidelity_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
