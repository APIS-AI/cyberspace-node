"""Store one live plugin permission after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin permission is written only after check_plugin_permissions accepts it.
This module does not copy those rules.
The check returns kind plugin_permissions, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin surface boundary row.
The check has a plugin id and a permission id.
Those are the row.
This store does not add a node id or a user id.
One reading is one ledger row.
The row is the host's view of one permission.
Uniqueness is plugin_id and permission_id.
The same pair does not write again.
Another permission is another row.
Another plugin is another row.
plugin_id and permission_id are never NULL.
state, required, reason_if_blocked, and granted stay on the row and are not
the key.
A different state, required bit, reason, or granted bit for the same pair is
history_rewrite and leaves the row.
The states are granted, requested, denied, and revoked.
required is a bool.
reason_if_blocked is text and may be empty.
granted is true only when state is granted.
A granted row has an empty reason.
Any other state has the reason permission_not_granted.
The check does not grant, revoke, prompt, or store the ledger.
This store does not grant.
It does not join.
The row records kind, plugin_id, permission_id, state, required,
reason_if_blocked, and granted, plus the accepted bit and that the row is
readable.
The bools are integers.
A missing kind still records the row.
A plain kind of plugin_permissions is the same row.
A kind that is not plugin_permissions is history_rewrite.
A kind that is a string subclass is history_rewrite.
A string subclass of another word is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is false is history_rewrite.
A readable bit that is not a bool is history_rewrite.
A missing stored bit still records the row.
The row does not have a stored column.
Stored false still records the row.
Stored true is history_rewrite.
A stored bit that is not a bool returns without a write before that rule.
A missing plugin id, an empty plugin id, or a plugin id whose type is not
str is history_rewrite.
A string subclass of a plugin id is history_rewrite.
A missing permission id, an empty permission id, or a permission id whose
type is not str is history_rewrite.
A string subclass of a permission id is history_rewrite.
A missing state, an empty state, or a state whose type is not str is
history_rewrite.
A returned state that is not granted, requested, denied, or revoked is
history_rewrite.
A string subclass of a state is history_rewrite.
required missing records as the required argument the store passed.
A present required that is not a bool, or that is not that argument, is
history_rewrite.
reason_if_blocked missing records as empty when the state is granted, and as
permission_not_granted otherwise.
A present reason whose type is not str, or that is not that text, is
history_rewrite.
A string subclass of a reason is history_rewrite.
granted missing records as true when the state is granted and false otherwise.
A present granted that does not match the state, or that is not a bool, is
history_rewrite.
The check uses type is str and type is bool.
A string subclass is not a string.
Those refusals write nothing.
The store does not add a stricter input rule.
The store keeps the check's defaults: grants false, revokes false,
prompts false, joins false, stores false, holds_sol false, writes_balance
false, and routes_sol false.
plugin_id, permission_id, state, required, and reason_if_blocked have no
defaults.
The store passes them through.
joins, grants, revokes, prompts, stores, holds_sol, writes_balance,
routes_sol, and stored stay off the row.
The check returns joins, grants, revokes, prompts, holds_sol, writes_balance,
routes_sol, and stored false on an accepted reading.
It does not return stores.
A missing one still records the row.
One that is not false is history_rewrite.
A string subclass of one of them is history_rewrite.
A result that names a balance, an internal economy, plugin object semantics,
or a fee is history_rewrite when that value is not false.
A false closed flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not grant, revoke, or prompt, and it does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_permissions import ObservationError, check_plugin_permissions

_TABLE = "live_plugin_permissions"
_KIND = "plugin_permissions"
_STATES = frozenset({"granted", "requested", "denied", "revoked"})
_BLOCKED = "permission_not_granted"
_OFF = (
    "joins",
    "grants",
    "revokes",
    "prompts",
    "stores",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_permissions (
    kind TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    permission_id TEXT NOT NULL,
    state TEXT NOT NULL,
    required INTEGER NOT NULL,
    reason_if_blocked TEXT NOT NULL,
    granted INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (plugin_id, permission_id)
)
"""

_INSERT = """
INSERT INTO live_plugin_permissions (
    kind,
    plugin_id,
    permission_id,
    state,
    required,
    reason_if_blocked,
    granted,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    plugin_id,
    permission_id,
    state,
    required,
    reason_if_blocked,
    granted,
    accepted,
    readable
FROM live_plugin_permissions
WHERE plugin_id = ? AND permission_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_permissions table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_permissions_no_update",
        """
        CREATE TRIGGER live_plugin_permissions_no_update
        BEFORE UPDATE ON live_plugin_permissions
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_permissions_no_delete",
        """
        CREATE TRIGGER live_plugin_permissions_no_delete
        BEFORE DELETE ON live_plugin_permissions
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


def _plain(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _state(accepted: dict[str, object]) -> str:
    if "state" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["state"]
    if type(value) is not str or value not in _STATES:
        raise ObservationError("history_rewrite")
    return value


def _required_bit(accepted: dict[str, object], passed: object) -> int:
    if "required" not in accepted:
        if type(passed) is not bool:
            raise ObservationError("history_rewrite")
        return 1 if passed else 0
    value = accepted["required"]
    if type(value) is not bool or value is not passed:
        raise ObservationError("history_rewrite")
    return 1 if passed else 0


def _reason_text(accepted: dict[str, object], state: str) -> str:
    expected = "" if state == "granted" else _BLOCKED
    if "reason_if_blocked" not in accepted:
        return expected
    value = accepted["reason_if_blocked"]
    if type(value) is not str or value != expected:
        raise ObservationError("history_rewrite")
    return expected


def _granted_bit(accepted: dict[str, object], state: str) -> int:
    expected = state == "granted"
    if "granted" not in accepted:
        return 1 if expected else 0
    value = accepted["granted"]
    if type(value) is not bool or value is not expected:
        raise ObservationError("history_rewrite")
    return 1 if expected else 0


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


def _permission_key(
    accepted: dict[str, object],
    required: object,
) -> tuple[object, ...]:
    state = _state(accepted)
    return (
        _row_kind(accepted),
        _plain(accepted, "plugin_id"),
        _plain(accepted, "permission_id"),
        state,
        _required_bit(accepted, required),
        _reason_text(accepted, state),
        _granted_bit(accepted, state),
        _accepted_bit(accepted),
        _readable(accepted),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[1], key[2])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_plugin_permissions(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    permission_id: object,
    state: object,
    required: object,
    reason_if_blocked: object,
    grants: object = False,
    revokes: object = False,
    prompts: object = False,
    joins: object = False,
    stores: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same pair does not write again."""
    accepted = check_plugin_permissions(
        plugin_id=plugin_id,
        permission_id=permission_id,
        state=state,
        required=required,
        reason_if_blocked=reason_if_blocked,
        grants=grants,
        revokes=revokes,
        prompts=prompts,
        joins=joins,
        stores=stores,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _permission_key(accepted, required)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
