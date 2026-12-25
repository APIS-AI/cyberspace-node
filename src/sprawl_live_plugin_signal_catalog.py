"""Store one live plugin signal catalog row after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin signal catalog row is written only after check_plugin_signal_catalog
accepts it.
This module does not copy those rules.
The check returns kind plugin_signal_catalog, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
The accepted bit stays off the return.
Kind, readable, and stored follow the plugin global message row.
A missing kind still records the row.
The return carries plugin_signal_catalog when the check left kind off.
A missing readable bit still records the row.
The return carries readable true when the check left it off.
A missing stored bit still records the row.
The return carries stored false when the check left it off.
The check has a signal.
The subject the check returns is the signal, the scope, the scope id, and
the field names.
This store does not add a node id or a user id.
This store does not subscribe and does not return the payload.
It does not call check_plugin_global_message.
That reading is already stored.
It is not this catalog row.
It does not call check_plugin_signal_subscribe.
That reading is already stored.
One reading is one signal, one scope, one scope id, and one field list.
Uniqueness is signal, scope, scope_id, and fields.
The same reading does not write again.
Another signal, scope, scope id, or field list is another row.
A primary key on those four is fine.
The field names are stored as newline-separated text, with no trailing newline.
privacy, permission, gated, and fidelity stay on the row and are not the key.
A different one of those for the same reading is history_rewrite and leaves
the row.
A missing one of those still records the catalog value for that signal.
The return carries that catalog value when the check left it off.
permission is empty text on a lifecycle name.
gated is 0 on a lifecycle name and 1 on a subscription name.
fidelity is latest on object.on_position_change and recover on the others.
scope is room_id on a room name.
scope is object_id or room_id on an object name.
scope is plugin_id on permission.on_revoked and on a lifecycle name.
room.on_message fields end in body or body_summary.
An optional reason is not a field name.
It does not change the row.
signal is part of the key.
A missing signal is history_rewrite.
subscribed, joins, and the payload stay off the row.
subscribed and joins are false on an accepted reading.
holds_sol, writes_balance, routes_sol, and stored stay off the row.
A missing one of those still records the row.
The return carries false when the check left subscribed, joins,
holds_sol, writes_balance, or routes_sol off.
One that is not false is history_rewrite.
A string subclass of one of them is history_rewrite.
The payload is an input.
It is not on the result.
A result that names it, and the value is not false, is history_rewrite.
A false one still records the row and stays off it.
The return leaves a false payload off.
A result that names subscribes, stores, constrained, claims_gated, occupancy,
predicted, collapsed, lowers_fidelity, a balance, an internal economy,
plugin object semantics, or a fee is history_rewrite when that value is not
false.
A false closed flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not subscribe.
It does not store the payload or a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_signal_catalog import (
    ObservationError,
    check_plugin_signal_catalog,
)

_TABLE = "live_plugin_signal_catalog"
_KIND = "plugin_signal_catalog"

_JOIN = (
    "join_request_id",
    "room_id",
    "identity_id",
    "display_name",
    "timestamp",
)
_MESSAGE = (
    "message_id",
    "room_id",
    "sender_identity_id",
    "sender_display_name",
    "message_kind",
    "timestamp",
)
_POLICY = (
    "room_id",
    "policy_action",
    "target_kind",
    "target_id",
    "permission_id",
    "new_mode",
    "timestamp",
)
_ENTER = (
    "room_id",
    "identity_id",
    "display_name",
    "participant_id",
    "membership_state",
    "timestamp",
)
_STATE = (
    "object_id",
    "room_id",
    "object_kind",
    "channel",
    "sequence",
    "value",
    "timestamp",
)
_POSITION = (
    "object_id",
    "room_id",
    "x",
    "y",
    "z",
    "vx",
    "vy",
    "vz",
    "timestamp",
)
_REVOKED = (
    "permission_id",
    "previous_state",
    "new_state",
    "timestamp",
)
_DISABLE = ("reason", "deadline_ms")
_PLUGIN_REVOKED = ("permission_id",)
_TERMINATED = ("subscription_id", "signal", "reason")
_WARNING = ("warning_kind", "details")

_SHAPES = {
    "room.on_join_request": (
        frozenset({"room_id"}),
        "identity_visible",
        "room.join_request_inspect",
        True,
        "recover",
        (_JOIN,),
    ),
    "room.on_message": (
        frozenset({"room_id"}),
        "high_privilege",
        "room.message_inspect",
        True,
        "recover",
        (_MESSAGE + ("body",), _MESSAGE + ("body_summary",)),
    ),
    "room.on_policy_change": (
        frozenset({"room_id"}),
        "structural",
        "room.policy_inspect",
        True,
        "recover",
        (_POLICY,),
    ),
    "room.on_join": (
        frozenset({"room_id"}),
        "identity_visible",
        "room.membership_inspect",
        True,
        "recover",
        (_ENTER,),
    ),
    "object.on_state_change": (
        frozenset({"object_id", "room_id"}),
        "structural",
        "object.state_inspect",
        True,
        "recover",
        (_STATE,),
    ),
    "object.on_position_change": (
        frozenset({"object_id", "room_id"}),
        "structural",
        "object.position_inspect",
        True,
        "latest",
        (_POSITION,),
    ),
    "permission.on_revoked": (
        frozenset({"plugin_id"}),
        "structural",
        "permission.inspect",
        True,
        "recover",
        (_REVOKED,),
    ),
    "plugin.on_disable": (
        frozenset({"plugin_id"}),
        "structural",
        "",
        False,
        "recover",
        (_DISABLE,),
    ),
    "plugin.on_permission_revoked": (
        frozenset({"plugin_id"}),
        "structural",
        "",
        False,
        "recover",
        (_PLUGIN_REVOKED,),
    ),
    "plugin.on_subscription_terminated": (
        frozenset({"plugin_id"}),
        "structural",
        "",
        False,
        "recover",
        (_TERMINATED,),
    ),
    "plugin.on_sandbox_warning": (
        frozenset({"plugin_id"}),
        "structural",
        "",
        False,
        "recover",
        (_WARNING,),
    ),
}

_OFF = (
    "subscribed",
    "subscribes",
    "stores",
    "joins",
    "payload",
    "constrained",
    "claims_gated",
    "occupancy",
    "predicted",
    "collapsed",
    "lowers_fidelity",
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
CREATE TABLE IF NOT EXISTS live_plugin_signal_catalog (
    kind TEXT NOT NULL,
    signal TEXT NOT NULL,
    scope TEXT NOT NULL,
    scope_id TEXT NOT NULL,
    fields TEXT NOT NULL,
    privacy TEXT NOT NULL,
    permission TEXT NOT NULL,
    gated INTEGER NOT NULL,
    fidelity TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (signal, scope, scope_id, fields)
)
"""

_INSERT = """
INSERT INTO live_plugin_signal_catalog (
    kind,
    signal,
    scope,
    scope_id,
    fields,
    privacy,
    permission,
    gated,
    fidelity,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    signal,
    scope,
    scope_id,
    fields,
    privacy,
    permission,
    gated,
    fidelity,
    accepted,
    readable
FROM live_plugin_signal_catalog
WHERE signal = ?
  AND scope = ?
  AND scope_id = ?
  AND fields = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_signal_catalog table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_signal_catalog_no_update",
        """
        CREATE TRIGGER live_plugin_signal_catalog_no_update
        BEFORE UPDATE ON live_plugin_signal_catalog
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_signal_catalog_no_delete",
        """
        CREATE TRIGGER live_plugin_signal_catalog_no_delete
        BEFORE DELETE ON live_plugin_signal_catalog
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
    if type(value) is not str or value != value.strip() or value == "":
        raise ObservationError("history_rewrite")
    return value


def _fields(accepted: dict[str, object], allowed: tuple[tuple[str, ...], ...]) -> str:
    if "fields" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["fields"]
    if type(value) is not tuple:
        raise ObservationError("history_rewrite")
    if any(type(name) is not str for name in value):
        raise ObservationError("history_rewrite")
    if value not in allowed:
        raise ObservationError("history_rewrite")
    return "\n".join(value)


def _label(accepted: dict[str, object], field: str, want: str) -> str:
    if field not in accepted:
        return want
    value = accepted[field]
    if type(value) is not str or value != want:
        raise ObservationError("history_rewrite")
    return want


def _gated(accepted: dict[str, object], want: bool) -> int:
    if "gated" not in accepted:
        return 1 if want else 0
    value = accepted["gated"]
    if type(value) is not bool or value is not want:
        raise ObservationError("history_rewrite")
    return 1 if want else 0


def _subject(accepted: dict[str, object]) -> tuple[object, ...]:
    if "signal" not in accepted:
        raise ObservationError("history_rewrite")
    signal = accepted["signal"]
    if type(signal) is not str or signal not in _SHAPES:
        raise ObservationError("history_rewrite")
    scopes, privacy, permission, gated, fidelity, field_sets = _SHAPES[signal]
    scope = _plain(accepted, "scope")
    if scope not in scopes:
        raise ObservationError("history_rewrite")
    return (
        signal,
        scope,
        _plain(accepted, "scope_id"),
        _fields(accepted, field_sets),
        _label(accepted, "privacy", privacy),
        _label(accepted, "permission", permission),
        _gated(accepted, gated),
        _label(accepted, "fidelity", fidelity),
    )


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
    signal, scope, scope_id, fields, privacy, permission, gated, fidelity = _subject(
        accepted
    )
    return (
        _row_kind(accepted),
        signal,
        scope,
        scope_id,
        fields,
        privacy,
        permission,
        gated,
        fidelity,
        _accepted_bit(accepted),
        _readable(accepted),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:5]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


_RETURN_FALSE = (
    "subscribed",
    "joins",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "stored",
)


def _fill(accepted: dict[str, object]) -> dict[str, object]:
    if "kind" not in accepted:
        accepted["kind"] = _KIND
    if "readable" not in accepted:
        accepted["readable"] = True
    for name in _RETURN_FALSE:
        if name not in accepted:
            accepted[name] = False
    signal = accepted.get("signal")
    if type(signal) is str and signal in _SHAPES:
        _scopes, privacy, permission, gated, fidelity, _field_sets = _SHAPES[signal]
        if "privacy" not in accepted:
            accepted["privacy"] = privacy
        if "permission" not in accepted:
            accepted["permission"] = permission
        if "gated" not in accepted:
            accepted["gated"] = gated
        if "fidelity" not in accepted:
            accepted["fidelity"] = fidelity
    accepted.pop("payload", None)
    accepted.pop("accepted", None)
    return accepted


def store_plugin_signal_catalog(
    conn: sqlite3.Connection,
    *,
    signal: object,
    scope: object,
    privacy: object,
    permission: object,
    fidelity: object,
    payload: object,
    constrained: object = False,
    claims_gated: object = None,
    lowers_fidelity: object = False,
    occupancy: object = False,
    predicted: object = False,
    collapsed: object = False,
    subscribes: object = False,
    stores: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted catalog row. The same reading does not write again."""
    accepted = check_plugin_signal_catalog(
        signal=signal,
        scope=scope,
        privacy=privacy,
        permission=permission,
        fidelity=fidelity,
        payload=payload,
        constrained=constrained,
        claims_gated=claims_gated,
        lowers_fidelity=lowers_fidelity,
        occupancy=occupancy,
        predicted=predicted,
        collapsed=collapsed,
        subscribes=subscribes,
        stores=stores,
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
            return _fill(accepted)
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return _fill(accepted)
