"""Store one live plugin delegation after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin delegation is written only after check_plugin_delegation accepts it.
This module does not copy those rules.
The check returns kind plugin_delegation, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin action shape row.
The check has an op, a grantee, a grantor, and an action id.
That call is the row.
This store does not add a node id or a user id.
This store does not record a delegation grant.
It does not run the action.
It does not call check_plugin_action_shape.
That reading is already stored.
It is not this call.
One reading is one op, one grantee, one grantor, and one action id.
Uniqueness is those four.
The same call does not write again.
Another op, grantee, grantor, or action id is another row.
A primary key on those four is fine.
The check strips a plugin id.
The row stores that stripped text.
op, action_id, and provenance are not stripped here.
The store passes them through.
provenance stays on the row and is not the key.
A missing provenance still records as owner.
gains_permission stays on the row and is not the key.
It is false on every row.
A missing gains_permission still records as false.
recorded, ran, and joins stay off the row.
They are false on an accepted reading.
holds_sol, writes_balance, routes_sol, and stored stay off the row.
A missing one of those still records the row.
One that is not false is history_rewrite.
A string subclass of one of them is history_rewrite.
A result that names a balance, an internal economy, plugin object semantics,
or a fee is history_rewrite when that value is not false.
A false closed flag still records the row and stays off it.
A false recorded flag still records the row and stays off it.
A false ran flag still records the row and stays off it.
A false joins flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not record a grant, does not run the action, and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_delegation import (
    ObservationError,
    check_plugin_delegation,
)

_TABLE = "live_plugin_delegation"
_KIND = "plugin_delegation"
_CALLS = frozenset({"plugin.call", "host.delegate", "plugin.dispatch"})
_ACTIONS = frozenset(
    {
        "room.allow_join",
        "room.deny_join",
        "user.datastream.request",
        "user.datastream.list",
        "user.datastream.revoke",
        "global.message.send",
        "global.message.list",
    }
)
_OFF = (
    "recorded",
    "ran",
    "joins",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_delegation (
    kind TEXT NOT NULL,
    op TEXT NOT NULL,
    grantee_plugin_id TEXT NOT NULL,
    grantor_plugin_id TEXT NOT NULL,
    action_id TEXT NOT NULL,
    provenance TEXT NOT NULL,
    gains_permission INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (op, grantee_plugin_id, grantor_plugin_id, action_id)
)
"""

_INSERT = """
INSERT INTO live_plugin_delegation (
    kind,
    op,
    grantee_plugin_id,
    grantor_plugin_id,
    action_id,
    provenance,
    gains_permission,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    op,
    grantee_plugin_id,
    grantor_plugin_id,
    action_id,
    provenance,
    gains_permission,
    accepted,
    readable
FROM live_plugin_delegation
WHERE op = ?
  AND grantee_plugin_id = ?
  AND grantor_plugin_id = ?
  AND action_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_delegation table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_delegation_no_update",
        """
        CREATE TRIGGER live_plugin_delegation_no_update
        BEFORE UPDATE ON live_plugin_delegation
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_delegation_no_delete",
        """
        CREATE TRIGGER live_plugin_delegation_no_delete
        BEFORE DELETE ON live_plugin_delegation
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


def _op(accepted: dict[str, object]) -> str:
    if "op" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["op"]
    if type(value) is not str or value not in _CALLS:
        raise ObservationError("history_rewrite")
    return value


def _plugin_id(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "" or value.strip() != value:
        raise ObservationError("history_rewrite")
    return value


def _action_id(accepted: dict[str, object]) -> str:
    if "action_id" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["action_id"]
    if type(value) is not str or value not in _ACTIONS:
        raise ObservationError("history_rewrite")
    return value


def _provenance(accepted: dict[str, object]) -> str:
    if "provenance" not in accepted:
        return "owner"
    value = accepted["provenance"]
    if type(value) is not str or value != "owner":
        raise ObservationError("history_rewrite")
    return "owner"


def _gains(accepted: dict[str, object]) -> int:
    if "gains_permission" not in accepted:
        return 0
    value = accepted["gains_permission"]
    if type(value) is not bool or value is not False:
        raise ObservationError("history_rewrite")
    return 0


def _accepted_bit(accepted: dict[str, object]) -> int:
    if "accepted" not in accepted:
        return 1
    value = accepted["accepted"]
    if type(value) is not bool or value is not True:
        raise ObservationError("history_rewrite")
    return 1


def _readable(accepted: dict[str, object]) -> int:
    if "readable" not in accepted:
        return 1
    value = accepted["readable"]
    if type(value) is not bool or value is not True:
        raise ObservationError("history_rewrite")
    return 1


def _table_key(accepted: dict[str, object]) -> tuple[object, ...]:
    grantee = _plugin_id(accepted, "grantee_plugin_id")
    grantor = _plugin_id(accepted, "grantor_plugin_id")
    if grantee == grantor:
        raise ObservationError("history_rewrite")
    return (
        _row_kind(accepted),
        _op(accepted),
        grantee,
        grantor,
        _action_id(accepted),
        _provenance(accepted),
        _gains(accepted),
        _accepted_bit(accepted),
        _readable(accepted),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[1], key[2], key[3], key[4])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_plugin_delegation(
    conn: sqlite3.Connection,
    *,
    op: object,
    grantee_plugin_id: object,
    grantor_plugin_id: object,
    action_id: object,
    owner_named: object = True,
    provenance: object = "owner",
    gains_permission: object = False,
    grants: object = False,
    widens: object = False,
    runs: object = False,
    records: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted call. The same call does not write again."""
    accepted = check_plugin_delegation(
        op=op,
        grantee_plugin_id=grantee_plugin_id,
        grantor_plugin_id=grantor_plugin_id,
        action_id=action_id,
        owner_named=owner_named,
        provenance=provenance,
        gains_permission=gains_permission,
        grants=grants,
        widens=widens,
        runs=runs,
        records=records,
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
    key = _table_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
