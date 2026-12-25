"""Store one live plugin host error after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin host error is written only after check_plugin_host_error accepts it.
This module does not copy those rules.
The check returns kind plugin_host_error, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin host termination row.
The check has a code and a scope.
Those are the row.
Scope may be NULL.
This store does not add a plugin id, a node id, or a user id.
This store does not return the error.
It does not call check_plugin_on_disable.
It does not call check_plugin_on_permission_revoked.
It does not call check_plugin_on_subscription_terminated.
Those events are already stored.
They are not this row.
One reading is one code and one scope.
Uniqueness is code and scope.
The same pair does not write again.
Another scope is another row.
Another code is another row.
A NULL scope is one row.
SQLite does not treat NULL as equal to NULL, so the primary key is code
and scope_key.
scope_key is the scope text, or an empty string when scope is NULL.
The scope column stays NULL when the check returns None.
scope_key is not a second rule.
It only keeps that pair unique.
An empty scope_key is not a scope the check returns.
wider, light_client, explicit, silent, and returns stay on the row and are
not the key.
emitted is not a field.
A different one of those for the same pair is history_rewrite and leaves
the row.
explicit is true on every row.
silent is false.
returns is false.
wider and light_client follow the check.
A wider code records scope NULL, wider true, and light_client false.
permission_denied records the named scope, wider true, and light_client
true.
A dispatch code records scope NULL, wider false, and light_client true.
A scoped code records that scope, wider false, and light_client true.
permission_denied does not require a plain str scope.
A scope that compares equal to session, owner_network, or owner_files is
accepted, including a str subclass.
The store records that text.
It does not refuse a subclass the check accepted.
holds_sol, writes_balance, routes_sol, and stored stay off the row.
The check returns silent, returns, explicit, wider, light_client,
holds_sol, writes_balance, routes_sol, and stored on an accepted reading.
silent is false and stays on the row.
returns is false and stays on the row.
explicit is true and stays on the row.
wider and light_client stay on the row.
A missing holds_sol, writes_balance, routes_sol, or stored still records
the row.
One of those that is not false is history_rewrite.
A string subclass of one of them is history_rewrite.
A result that names a balance, an internal economy, plugin object semantics,
or a fee is history_rewrite when that value is not false.
A false closed flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not return the error and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_host_error import ObservationError, check_plugin_host_error

_TABLE = "live_plugin_host_error"
_KIND = "plugin_host_error"
_OFF = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_host_error (
    kind TEXT NOT NULL,
    code TEXT NOT NULL,
    scope TEXT,
    scope_key TEXT NOT NULL,
    wider INTEGER NOT NULL,
    light_client INTEGER NOT NULL,
    explicit INTEGER NOT NULL,
    silent INTEGER NOT NULL,
    returns INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (code, scope_key)
)
"""

_INSERT = """
INSERT INTO live_plugin_host_error (
    kind,
    code,
    scope,
    scope_key,
    wider,
    light_client,
    explicit,
    silent,
    returns,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    code,
    scope,
    scope_key,
    wider,
    light_client,
    explicit,
    silent,
    returns,
    accepted,
    readable
FROM live_plugin_host_error
WHERE code = ? AND scope_key = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_host_error table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_host_error_no_update",
        """
        CREATE TRIGGER live_plugin_host_error_no_update
        BEFORE UPDATE ON live_plugin_host_error
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_host_error_no_delete",
        """
        CREATE TRIGGER live_plugin_host_error_no_delete
        BEFORE DELETE ON live_plugin_host_error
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


def _code(accepted: dict[str, object]) -> str:
    if "code" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["code"]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _scope_pair(accepted: dict[str, object]) -> tuple[object, object]:
    if "scope" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["scope"]
    if value is None:
        return None, ""
    if isinstance(value, str):
        return value, value
    raise ObservationError("history_rewrite")


def _bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    if value is True:
        return 1
    return 0


def _true_bit(accepted: dict[str, object], field: str) -> int:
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


def _error_key(accepted: dict[str, object]) -> tuple[object, ...]:
    scope, scope_key = _scope_pair(accepted)
    return (
        _row_kind(accepted),
        _code(accepted),
        scope,
        scope_key,
        _bit(accepted, "wider"),
        _bit(accepted, "light_client"),
        _true_bit(accepted, "explicit"),
        _false_bit(accepted, "silent"),
        _false_bit(accepted, "returns"),
        _accepted_bit(accepted),
        _readable(accepted),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[1], key[3])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_plugin_host_error(
    conn: sqlite3.Connection,
    *,
    code: object,
    scope: object = None,
    silent: object = False,
    returns: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same pair does not write again."""
    accepted = check_plugin_host_error(
        code=code,
        scope=scope,
        silent=silent,
        returns=returns,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _error_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
