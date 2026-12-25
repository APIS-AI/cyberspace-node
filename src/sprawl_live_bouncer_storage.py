"""Store one live bouncer storage claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_bouncer_storage accepts it.
This module does not copy those rules.
The check returns kind bouncer_storage, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
The table is live_bouncer_storage.
This is not live_bouncer_contract.
This store does not call that store.
The contract row is not replaced.
The file stays closed.
This store does not create the bouncer tables.
table, default_mode, capacity_limit, decision, and reason stay on the row
and are the key.
A missing table is history_rewrite.
An empty table is history_rewrite.
A table that is not one of the four is history_rewrite.
A string subclass of that table is history_rewrite.
default_mode may be null.
It may be allow or deny.
A missing default_mode is history_rewrite.
An empty default_mode is history_rewrite.
A mode whose type is not str, and is not null, is history_rewrite.
A string subclass of that mode is history_rewrite.
Null compares with IS.
capacity_limit may be null.
A missing capacity_limit is history_rewrite.
A bool is not an int.
A value whose type is not int, and is not null, is history_rewrite.
Null compares with IS.
decision may be null.
reason may be null.
A missing one of those is history_rewrite.
An empty one of those is history_rewrite.
A value whose type is not str, and is not null, is history_rewrite.
A string subclass of one of those is history_rewrite.
Null compares with IS.
The same five do not write again.
plugin_id stays on the row as sprawl.executable_bouncer and is not the key.
file stays on the row as state.sqlite and is not the key.
A missing one of those still records as that value.
A value that is not that plain string is history_rewrite.
A string subclass of one of those is history_rewrite.
columns stay on the row and are not the key.
The tuple for that table is stored as newline-separated text, with no
trailing newline.
A missing columns still records as that text.
A list, a tuple subclass, a string subclass of an item, or a different
tuple is history_rewrite.
capacity_nullable stays on the row and is not the key.
It is true only for room_rules.
A missing capacity_nullable still records as that value.
A value that is not that bool is history_rewrite.
opened, created, host_audit, and confirmation_delivered stay on the row as
false and are not the key.
A missing one of those still records as false.
True, or a value that is not a bool, is history_rewrite.
A different one of those fields for the same five is history_rewrite.
joins stays off the row.
A missing joins still records.
True joins, or a joins that is not false, is history_rewrite.
data_dir stays off the row.
The check does not return it.
A planted data_dir is history_rewrite.
A null data_dir still records the row and stays off it.
holds_sol, writes_balance, and routes_sol stay off the row.
The check does not take stored.
A stored bit on the return whose type is not bool returns the result without
a write.
stored true on the return is history_rewrite.
A missing kind still records as bouncer_storage.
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
It does not open the file.
It does not create room_rules, identity_allowlist, identity_denylist, or
admission_log.
It does not join.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_bouncer_storage import ObservationError, check_bouncer_storage

_TABLE = "live_bouncer_storage"
_KIND = "bouncer_storage"
_PLUGIN_ID = "sprawl.executable_bouncer"
_FILE = "state.sqlite"
OMITTED = object()
_NAMES = frozenset(
    {
        "room_rules",
        "identity_allowlist",
        "identity_denylist",
        "admission_log",
    }
)
_COLUMNS = {
    "room_rules": ("room_id", "default_mode", "capacity_limit", "updated_at"),
    "identity_allowlist": ("room_id", "identity_id", "note", "created_at"),
    "identity_denylist": ("room_id", "identity_id", "reason", "created_at"),
    "admission_log": (
        "join_request_id",
        "room_id",
        "identity_id",
        "decision",
        "reason",
        "decided_at",
        "confirmed_join_at",
    ),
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
_PLANTED = ("data_dir",)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_bouncer_storage (
    kind TEXT NOT NULL,
    "table" TEXT NOT NULL,
    default_mode TEXT,
    capacity_limit INTEGER,
    decision TEXT,
    reason TEXT,
    plugin_id TEXT NOT NULL,
    file TEXT NOT NULL,
    columns TEXT NOT NULL,
    capacity_nullable INTEGER NOT NULL,
    opened INTEGER NOT NULL,
    created INTEGER NOT NULL,
    host_audit INTEGER NOT NULL,
    confirmation_delivered INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_bouncer_storage (
    kind,
    "table",
    default_mode,
    capacity_limit,
    decision,
    reason,
    plugin_id,
    file,
    columns,
    capacity_nullable,
    opened,
    created,
    host_audit,
    confirmation_delivered,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    "table",
    default_mode,
    capacity_limit,
    decision,
    reason,
    plugin_id,
    file,
    columns,
    capacity_nullable,
    opened,
    created,
    host_audit,
    confirmation_delivered,
    accepted,
    readable
FROM live_bouncer_storage
WHERE "table" = ?
  AND default_mode IS ?
  AND capacity_limit IS ?
  AND decision IS ?
  AND reason IS ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_bouncer_storage table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_bouncer_storage_no_update",
        """
        CREATE TRIGGER live_bouncer_storage_no_update
        BEFORE UPDATE ON live_bouncer_storage
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_bouncer_storage_no_delete",
        """
        CREATE TRIGGER live_bouncer_storage_no_delete
        BEFORE DELETE ON live_bouncer_storage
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


def _exact(accepted: dict[str, object], field: str, expected: str) -> str:
    if field not in accepted:
        return expected
    value = accepted[field]
    if type(value) is not str or value != expected:
        raise ObservationError("history_rewrite")
    return expected


def _table_name(accepted: dict[str, object]) -> str:
    if "table" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["table"]
    if type(value) is not str or value not in _NAMES:
        raise ObservationError("history_rewrite")
    return value


def _nullable_text(accepted: dict[str, object], field: str) -> str | None:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if value is None:
        return None
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _capacity(accepted: dict[str, object]) -> int | None:
    if "capacity_limit" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["capacity_limit"]
    if value is None:
        return None
    if type(value) is not int:
        raise ObservationError("history_rewrite")
    return value


def _lines(accepted: dict[str, object], table: str) -> str:
    expected = _COLUMNS[table]
    text = "\n".join(expected)
    if "columns" not in accepted:
        return text
    value = accepted["columns"]
    if type(value) is not tuple or len(value) != len(expected):
        raise ObservationError("history_rewrite")
    for item, wanted in zip(value, expected):
        if type(item) is not str or item != wanted:
            raise ObservationError("history_rewrite")
    return text


def _nullable_flag(accepted: dict[str, object], table: str) -> int:
    expected = table == "room_rules"
    if "capacity_nullable" not in accepted:
        return 1 if expected else 0
    value = accepted["capacity_nullable"]
    if type(value) is not bool or value is not expected:
        raise ObservationError("history_rewrite")
    return 1 if expected else 0


def _storage_key(accepted: dict[str, object]) -> tuple[object, ...]:
    table = _table_name(accepted)
    return (
        _row_kind(accepted),
        table,
        _nullable_text(accepted, "default_mode"),
        _capacity(accepted),
        _nullable_text(accepted, "decision"),
        _nullable_text(accepted, "reason"),
        _exact(accepted, "plugin_id", _PLUGIN_ID),
        _exact(accepted, "file", _FILE),
        _lines(accepted, table),
        _nullable_flag(accepted, table),
        _false_bit(accepted, "opened"),
        _false_bit(accepted, "created"),
        _false_bit(accepted, "host_audit"),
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
    return conn.execute(_READ, key[1:6]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_bouncer_storage(
    conn: sqlite3.Connection,
    *,
    table: object,
    plugin_id: object,
    data_dir: object,
    file_name: object = _FILE,
    columns: object = None,
    default_mode: object = None,
    capacity_limit: object = OMITTED,
    decision: object = None,
    reason: object = None,
    host_audit: object = False,
    core_table: object = False,
    opens: object = False,
    creates: object = False,
    outside_storage: object = False,
    confirms_join: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted storage claim. The same five do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    kwargs: dict[str, object] = {
        "table": table,
        "plugin_id": plugin_id,
        "data_dir": data_dir,
        "file_name": file_name,
        "columns": columns,
        "default_mode": default_mode,
        "decision": decision,
        "reason": reason,
        "host_audit": host_audit,
        "core_table": core_table,
        "opens": opens,
        "creates": creates,
        "outside_storage": outside_storage,
        "confirms_join": confirms_join,
        "joins": joins,
        "holds_sol": holds_sol,
        "writes_balance": writes_balance,
        "routes_sol": routes_sol,
    }
    if capacity_limit is not OMITTED:
        kwargs["capacity_limit"] = capacity_limit
    accepted = check_bouncer_storage(**kwargs)
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    _planted_off(accepted)
    key = _storage_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
