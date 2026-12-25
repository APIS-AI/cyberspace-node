"""Store one live plugin permission revocation after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin permission revocation is written only after
check_plugin_on_permission_revoked accepts it.
This module does not copy those rules.
The check returns kind plugin_host_event, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin host disable row.
The check has a permission id, a reason_if_any, ends_subscription, and
denies_request.
Those are the row.
This store does not add a plugin id, a node id, or a user id.
event_kind is plugin.on_permission_revoked on every row.
This store does not emit the event.
It does not call check_plugin_on_disable.
It does not call check_plugin_on_subscription_terminated.
Disable is already stored.
Termination is not this row.
One reading is one permission, one reason_if_any, one ends_subscription,
and one denies_request.
Uniqueness is permission_id, reason_if_any, ends_subscription, and
denies_request.
The same four do not write again.
Another denies_request is another row.
Another ends_subscription is another row.
Another reason_if_any is another row.
Another permission is another row.
permission_id is never NULL and never empty.
reason_if_any is never NULL and may be empty.
A reason of only spaces is a row.
ends_subscription and denies_request are integers and are the key.
reason_optional, stops_surface, and emitted stay on the row and are not
the key.
A different one of those for the same four is history_rewrite and leaves
the row.
reason_optional is true on every row.
stops_surface is true.
emitted is false.
ends_subscription and denies_request follow the check.
depends false with both of those false is the same reading as depends true
with both false.
The second does not write again.
depends stays off the row.
reason_if_any stays on the row, including when it is empty.
A permission with surrounding spaces records as that text.
The check returns the original string.
reason_required, depends, emits, joins, stores, holds_sol, writes_balance,
routes_sol, and stored stay off the row.
The check returns joins, emitted, reason_optional, stops_surface,
ends_subscription, denies_request, holds_sol, writes_balance, routes_sol,
and stored on an accepted reading.
It does not return reason_required, depends, or emits.
emitted is false and stays on the row.
reason_optional and stops_surface are true and stay on the row.
ends_subscription and denies_request stay on the row.
A missing joins, holds_sol, writes_balance, routes_sol, or stored still
records the row.
One of those that is not false is history_rewrite.
A string subclass of one of them is history_rewrite.
A result that names a balance, an internal economy, plugin object semantics,
or a fee is history_rewrite when that value is not false.
A false closed flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not emit and does not join.
It does not stop the surface.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_host_events import (
    ObservationError,
    check_plugin_on_permission_revoked,
)

_TABLE = "live_plugin_host_revocation"
_KIND = "plugin_host_event"
_EVENT = "plugin.on_permission_revoked"
_OFF = (
    "reason_required",
    "depends",
    "emits",
    "joins",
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
CREATE TABLE IF NOT EXISTS live_plugin_host_revocation (
    kind TEXT NOT NULL,
    event_kind TEXT NOT NULL,
    permission_id TEXT NOT NULL,
    reason_if_any TEXT NOT NULL,
    ends_subscription INTEGER NOT NULL,
    denies_request INTEGER NOT NULL,
    reason_optional INTEGER NOT NULL,
    stops_surface INTEGER NOT NULL,
    emitted INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (
        permission_id,
        reason_if_any,
        ends_subscription,
        denies_request
    )
)
"""

_INSERT = """
INSERT INTO live_plugin_host_revocation (
    kind,
    event_kind,
    permission_id,
    reason_if_any,
    ends_subscription,
    denies_request,
    reason_optional,
    stops_surface,
    emitted,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    event_kind,
    permission_id,
    reason_if_any,
    ends_subscription,
    denies_request,
    reason_optional,
    stops_surface,
    emitted,
    accepted,
    readable
FROM live_plugin_host_revocation
WHERE permission_id = ?
  AND reason_if_any = ?
  AND ends_subscription = ?
  AND denies_request = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_host_revocation table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_host_revocation_no_update",
        """
        CREATE TRIGGER live_plugin_host_revocation_no_update
        BEFORE UPDATE ON live_plugin_host_revocation
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_host_revocation_no_delete",
        """
        CREATE TRIGGER live_plugin_host_revocation_no_delete
        BEFORE DELETE ON live_plugin_host_revocation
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


def _event_kind(accepted: dict[str, object]) -> str:
    if "event_kind" not in accepted:
        return _EVENT
    value = accepted["event_kind"]
    if type(value) is not str or value != _EVENT:
        raise ObservationError("history_rewrite")
    return _EVENT


def _permission(accepted: dict[str, object]) -> str:
    if "permission_id" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["permission_id"]
    if type(value) is not str or value.strip() == "":
        raise ObservationError("history_rewrite")
    return value


def _reason_if_any(accepted: dict[str, object]) -> str:
    if "reason_if_any" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["reason_if_any"]
    if type(value) is not str:
        raise ObservationError("history_rewrite")
    return value


def _key_bit(accepted: dict[str, object], field: str) -> int:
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


def _revocation_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _event_kind(accepted),
        _permission(accepted),
        _reason_if_any(accepted),
        _key_bit(accepted, "ends_subscription"),
        _key_bit(accepted, "denies_request"),
        _true_bit(accepted, "reason_optional"),
        _true_bit(accepted, "stops_surface"),
        _false_bit(accepted, "emitted"),
        _accepted_bit(accepted),
        _readable(accepted),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[2], key[3], key[4], key[5])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_plugin_on_permission_revoked(
    conn: sqlite3.Connection,
    *,
    permission_id: object,
    reason_if_any: object = "",
    reason_required: object = False,
    stops_surface: object = True,
    ends_subscription: object = False,
    denies_request: object = False,
    depends: object = True,
    emits: object = False,
    joins: object = False,
    stores: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same four do not write again."""
    accepted = check_plugin_on_permission_revoked(
        permission_id=permission_id,
        reason_if_any=reason_if_any,
        reason_required=reason_required,
        stops_surface=stops_surface,
        ends_subscription=ends_subscription,
        denies_request=denies_request,
        depends=depends,
        emits=emits,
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
    key = _revocation_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
