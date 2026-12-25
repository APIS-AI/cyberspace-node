"""Store one live plugin network fetch after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin network fetch is written only after check_plugin_network_fetch
accepts it.
This module does not copy those rules.
The check returns kind plugin_network_fetch, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin signal delivery row.
The check has a url.
The subject the check returns is part of that same row.
This store does not add a node id or a user id.
This store does not dial and does not parse the url.
It does not call check_plugin_signal_delivery.
That reading is already stored.
It is not this fetch.
One reading is one method, one url, one credential, one header count, and
one body size.
Uniqueness is method, url, credential_id, header_count, and body_bytes.
The same reading does not write again.
Another method, url, credential, header count, or body size is another row.
A primary key on those five is fine.
The method and the credential are not stripped here.
The store passes the check's text through.
The url is already stripped.
action_id, permission_id, and scope stay on the row and are not the key.
A different one of those for the same reading is history_rewrite and leaves
the row.
action_id is network.fetch.
permission_id is network.external.
scope is owner_network.
A missing one of those still records that text.
A header count is 0 through 32.
A body size is 0 through 1048576.
A missing count is history_rewrite.
dialed, parsed, delegable, joins, and receives_secret stay off the row.
They are false on an accepted reading.
holds_sol, writes_balance, routes_sol, and stored stay off the row.
A missing one of those still records the row.
One that is not false is history_rewrite.
A string subclass of one of them is history_rewrite.
headers, body, owner_scope, dials, and delegates are not on the result.
A result that names one of them, and the value is not false, is
history_rewrite.
A false one still records the row and stays off it.
The return leaves those false flags off.
A result that names a balance, an internal economy, plugin object semantics,
or a fee is history_rewrite when that value is not false.
A false closed flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not dial, does not parse, and does not join.
It does not store a header, a body, or a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_network_fetch import (
    ObservationError,
    check_plugin_network_fetch,
)

_TABLE = "live_plugin_network_fetch"
_KIND = "plugin_network_fetch"
_ACTION = "network.fetch"
_PERMISSION = "network.external"
_SCOPE = "owner_network"
_MAX_HEADERS = 32
_MAX_BODY = 1024 * 1024
_OFF = (
    "dialed",
    "parsed",
    "delegable",
    "joins",
    "receives_secret",
    "owner_scope",
    "dials",
    "delegates",
    "headers",
    "body",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "stored",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_network_fetch (
    kind TEXT NOT NULL,
    method TEXT NOT NULL,
    url TEXT NOT NULL,
    credential_id TEXT NOT NULL,
    header_count INTEGER NOT NULL,
    body_bytes INTEGER NOT NULL,
    action_id TEXT NOT NULL,
    permission_id TEXT NOT NULL,
    scope TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (method, url, credential_id, header_count, body_bytes)
)
"""

_INSERT = """
INSERT INTO live_plugin_network_fetch (
    kind,
    method,
    url,
    credential_id,
    header_count,
    body_bytes,
    action_id,
    permission_id,
    scope,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    method,
    url,
    credential_id,
    header_count,
    body_bytes,
    action_id,
    permission_id,
    scope,
    accepted,
    readable
FROM live_plugin_network_fetch
WHERE method = ?
  AND url = ?
  AND credential_id = ?
  AND header_count = ?
  AND body_bytes = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_network_fetch table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_network_fetch_no_update",
        """
        CREATE TRIGGER live_plugin_network_fetch_no_update
        BEFORE UPDATE ON live_plugin_network_fetch
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_network_fetch_no_delete",
        """
        CREATE TRIGGER live_plugin_network_fetch_no_delete
        BEFORE DELETE ON live_plugin_network_fetch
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


def _method(accepted: dict[str, object]) -> str:
    if "method" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["method"]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _url(accepted: dict[str, object]) -> str:
    if "url" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["url"]
    if type(value) is not str or value == "" or value != value.strip():
        raise ObservationError("history_rewrite")
    return value


def _credential(accepted: dict[str, object]) -> str:
    if "credential_id" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["credential_id"]
    if type(value) is not str:
        raise ObservationError("history_rewrite")
    return value


def _count(accepted: dict[str, object], field: str, upper: int) -> int:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not int or value < 0 or value > upper:
        raise ObservationError("history_rewrite")
    return value


def _label(accepted: dict[str, object], field: str, want: str) -> str:
    if field not in accepted:
        return want
    value = accepted[field]
    if type(value) is not str or value != want:
        raise ObservationError("history_rewrite")
    return want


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
    return (
        _row_kind(accepted),
        _method(accepted),
        _url(accepted),
        _credential(accepted),
        _count(accepted, "header_count", _MAX_HEADERS),
        _count(accepted, "body_bytes", _MAX_BODY),
        _label(accepted, "action_id", _ACTION),
        _label(accepted, "permission_id", _PERMISSION),
        _label(accepted, "scope", _SCOPE),
        _accepted_bit(accepted),
        _readable(accepted),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[1], key[2], key[3], key[4], key[5])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


_ABSENT = ("headers", "body", "owner_scope", "dials", "delegates")


def _returned(accepted: dict[str, object]) -> dict[str, object]:
    for name in _ABSENT:
        if name in accepted and accepted[name] is False:
            accepted.pop(name)
    return accepted


def store_plugin_network_fetch(
    conn: sqlite3.Connection,
    *,
    url: object,
    method: object = None,
    headers: object = None,
    body: object = None,
    credential_id: object = None,
    owner_scope: object = True,
    receives_secret: object = False,
    dials: object = False,
    delegates: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted fetch. The same reading does not write again."""
    accepted = check_plugin_network_fetch(
        url=url,
        method=method,
        headers=headers,
        body=body,
        credential_id=credential_id,
        owner_scope=owner_scope,
        receives_secret=receives_secret,
        dials=dials,
        delegates=delegates,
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
            return _returned(accepted)
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return _returned(accepted)
