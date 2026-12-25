"""Store one live bouncer contract after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A contract is written only after check_bouncer_contract accepts it.
This module does not copy those rules.
The check returns kind bouncer_contract, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
The table is live_bouncer_contract.
This is not live_bouncer_decision.
This store does not call that store.
The decision row is not replaced.
The plugin inspects one room join.
It does not install, subscribe, or decide.
The actions are not final.
session and action_id stay on the row and are the key.
A missing one of those is history_rewrite.
A session that is not one_shot or resident is history_rewrite.
An action id that is not room.allow_join or room.deny_join is history_rewrite.
A string subclass of either is history_rewrite.
The same pair does not write again.
A different session is another row.
A different action is another row.
plugin_id, plugin_type, execution_mode, display_name, and description stay
on the row and are not the key.
A missing one of those still records as the contract value.
A value that is not that plain string is history_rewrite.
A string subclass of one of those is history_rewrite.
unsubscribe stays on the row and is not the key.
A resident session records signal.unsubscribe.
A one_shot session records unsupported_op.
A missing unsubscribe still records that value.
A value that does not match the session is history_rewrite.
inspect, signal, signal_scope, confirmation_signal, permission,
optional_permission, and action_permission stay on the row and are not the key.
A missing one of those still records as the contract value.
A value that is not that plain string is history_rewrite.
confirmation_delivered, installed, subscribed, decides, and final stay on
the row as false and are not the key.
A missing one of those still records as false.
True, or a value that is not a bool, is history_rewrite.
surfaces, lifecycle, actions, and action_fields stay on the row and are not
the key.
Each tuple is stored as newline-separated text, with no trailing newline.
A missing one of those still records as that text.
A list, a tuple subclass, a string subclass of an item, or a different
tuple is history_rewrite.
A different one of those contract fields for the same pair is history_rewrite.
joins stays off the row.
A missing joins still records.
True joins, or a joins that is not false, is history_rewrite.
holds_sol, writes_balance, and routes_sol stay off the row.
The check does not take stored.
A stored bit on the return whose type is not bool returns the result without
a write.
stored true on the return is history_rewrite.
A missing kind still records as bouncer_contract.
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
It does not install the plugin.
It does not subscribe.
It does not decide.
It does not join.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_bouncer_contract import ObservationError, check_bouncer_contract

_TABLE = "live_bouncer_contract"
_KIND = "bouncer_contract"
_PLUGIN_ID = "sprawl.executable_bouncer"
_PLUGIN_TYPE = "node"
_MODE = "subprocess_json_pipe"
_DISPLAY = "Executable Bouncer"
_DESCRIPTION = (
    "Room admission plugin that allows or denies join requests using plugin-local rules."
)
_SESSIONS = frozenset(("one_shot", "resident"))
_ACTIONS = frozenset(("room.allow_join", "room.deny_join"))
_UNSUBSCRIBE = {
    "one_shot": "unsupported_op",
    "resident": "signal.unsubscribe",
}
_INSPECT = "unsupported_op"
_SIGNAL = "room.on_join_request"
_SCOPE = "room_id"
_CONFIRMATION = "room.on_join"
_PERMISSION = "room.join_request_inspect"
_OPTIONAL = "room.membership_inspect"
_ACTION_PERMISSION = "room.join_request_decide"
_SURFACES = (
    "host.get_context",
    "host.get_permissions",
    "signal.subscribe",
    "action.execute",
    "event.ack",
)
_LIFECYCLE = (
    "plugin.on_disable",
    "plugin.on_permission_revoked",
    "plugin.on_subscription_terminated",
    "plugin.on_sandbox_warning",
)
_ACTION_IDS = ("room.allow_join", "room.deny_join")
_FIELDS = ("room_id", "join_request_id", "reason")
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
    "moderation_console",
    "full_governance",
    "group_federation",
    "banlist_ui",
    "reputation",
    "needs_inspect",
    "needs_unsubscribe",
    "delivers_confirmation",
    "assumes_final",
    "installs",
    "subscribes",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_bouncer_contract (
    kind TEXT NOT NULL,
    session TEXT NOT NULL,
    action_id TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    plugin_type TEXT NOT NULL,
    execution_mode TEXT NOT NULL,
    display_name TEXT NOT NULL,
    description TEXT NOT NULL,
    unsubscribe TEXT NOT NULL,
    inspect TEXT NOT NULL,
    signal TEXT NOT NULL,
    signal_scope TEXT NOT NULL,
    confirmation_signal TEXT NOT NULL,
    confirmation_delivered INTEGER NOT NULL,
    permission TEXT NOT NULL,
    optional_permission TEXT NOT NULL,
    action_permission TEXT NOT NULL,
    surfaces TEXT NOT NULL,
    lifecycle TEXT NOT NULL,
    actions TEXT NOT NULL,
    action_fields TEXT NOT NULL,
    installed INTEGER NOT NULL,
    subscribed INTEGER NOT NULL,
    decides INTEGER NOT NULL,
    final INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_bouncer_contract (
    kind,
    session,
    action_id,
    plugin_id,
    plugin_type,
    execution_mode,
    display_name,
    description,
    unsubscribe,
    inspect,
    signal,
    signal_scope,
    confirmation_signal,
    confirmation_delivered,
    permission,
    optional_permission,
    action_permission,
    surfaces,
    lifecycle,
    actions,
    action_fields,
    installed,
    subscribed,
    decides,
    final,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    session,
    action_id,
    plugin_id,
    plugin_type,
    execution_mode,
    display_name,
    description,
    unsubscribe,
    inspect,
    signal,
    signal_scope,
    confirmation_signal,
    confirmation_delivered,
    permission,
    optional_permission,
    action_permission,
    surfaces,
    lifecycle,
    actions,
    action_fields,
    installed,
    subscribed,
    decides,
    final,
    accepted,
    readable
FROM live_bouncer_contract
WHERE session = ?
  AND action_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_bouncer_contract table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_bouncer_contract_no_update",
        """
        CREATE TRIGGER live_bouncer_contract_no_update
        BEFORE UPDATE ON live_bouncer_contract
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_bouncer_contract_no_delete",
        """
        CREATE TRIGGER live_bouncer_contract_no_delete
        BEFORE DELETE ON live_bouncer_contract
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


def _choice(accepted: dict[str, object], field: str, choices: frozenset[str]) -> str:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value not in choices:
        raise ObservationError("history_rewrite")
    return value


def _lines(
    accepted: dict[str, object],
    field: str,
    expected: tuple[str, ...],
) -> str:
    text = "\n".join(expected)
    if field not in accepted:
        return text
    value = accepted[field]
    if type(value) is not tuple or len(value) != len(expected):
        raise ObservationError("history_rewrite")
    for item, wanted in zip(value, expected):
        if type(item) is not str or item != wanted:
            raise ObservationError("history_rewrite")
    return text


def _contract_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    session = _choice(accepted, "session", _SESSIONS)
    action_id = _choice(accepted, "action_id", _ACTIONS)
    unsubscribe = _exact(accepted, "unsubscribe", _UNSUBSCRIBE[session])
    return (
        kind,
        session,
        action_id,
        _exact(accepted, "plugin_id", _PLUGIN_ID),
        _exact(accepted, "plugin_type", _PLUGIN_TYPE),
        _exact(accepted, "execution_mode", _MODE),
        _exact(accepted, "display_name", _DISPLAY),
        _exact(accepted, "description", _DESCRIPTION),
        unsubscribe,
        _exact(accepted, "inspect", _INSPECT),
        _exact(accepted, "signal", _SIGNAL),
        _exact(accepted, "signal_scope", _SCOPE),
        _exact(accepted, "confirmation_signal", _CONFIRMATION),
        _false_bit(accepted, "confirmation_delivered"),
        _exact(accepted, "permission", _PERMISSION),
        _exact(accepted, "optional_permission", _OPTIONAL),
        _exact(accepted, "action_permission", _ACTION_PERMISSION),
        _lines(accepted, "surfaces", _SURFACES),
        _lines(accepted, "lifecycle", _LIFECYCLE),
        _lines(accepted, "actions", _ACTION_IDS),
        _lines(accepted, "action_fields", _FIELDS),
        _false_bit(accepted, "installed"),
        _false_bit(accepted, "subscribed"),
        _false_bit(accepted, "decides"),
        _false_bit(accepted, "final"),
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


def store_bouncer_contract(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    plugin_type: object,
    execution_mode: object,
    display_name: object,
    description: object,
    session: object,
    minimum_permission: object = "room.join_request_inspect",
    action_id: object = "room.allow_join",
    moderation_console: object = False,
    full_governance: object = False,
    group_federation: object = False,
    banlist_ui: object = False,
    reputation: object = False,
    needs_inspect: object = False,
    needs_unsubscribe: object = False,
    delivers_confirmation: object = False,
    assumes_final: object = False,
    installs: object = False,
    subscribes: object = False,
    decides: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted contract. The same session and action do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_bouncer_contract(
        plugin_id=plugin_id,
        plugin_type=plugin_type,
        execution_mode=execution_mode,
        display_name=display_name,
        description=description,
        session=session,
        minimum_permission=minimum_permission,
        action_id=action_id,
        moderation_console=moderation_console,
        full_governance=full_governance,
        group_federation=group_federation,
        banlist_ui=banlist_ui,
        reputation=reputation,
        needs_inspect=needs_inspect,
        needs_unsubscribe=needs_unsubscribe,
        delivers_confirmation=delivers_confirmation,
        assumes_final=assumes_final,
        installs=installs,
        subscribes=subscribes,
        decides=decides,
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
    key = _contract_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
