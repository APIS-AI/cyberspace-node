"""Store one live plugin priority after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A priority reading is written only after check_plugin_priority accepts it.
This module does not copy those rules.
The check returns kind plugin_priority, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin code share row.
A missing kind still records the row.
A plain kind of plugin_priority is the same row.
A kind that is not plugin priority returns without a write.
A kind that is a string subclass of plugin_priority is history_rewrite.
A kind that is a string subclass of another word returns without a write.
A readable bit that is missing still records the row.
A readable bit that is false is history_rewrite.
A readable bit that is not a bool returns without a write.
A missing stored bit still records the row.
The row does not have a stored column.
Stored false still records the row.
Stored true is history_rewrite.
A stored bit that is not a bool returns without a write.
Section 20 is node-plugin priority for a user connected to that node.
The priority covers every user connected to the node.
It does not interfere with that user's privacy or ownership.
The user has priority over themselves and does not have priority over
the other people connected to the node.
Movement stays with the node.
The user's movement is a request.
A dictated position is refused.
A user who is not connected is outside this reading.
The check does not apply the priority, does not accept a move, does not
commit a position, and does not join.
The row records node_id, user_id, connected, node_plugin_priority,
over_all_connected, interferes_with_privacy, interferes_with_ownership,
priority_over_self, priority_over_others, node_controls_movement,
movement_is_a_request, and dictates_movement, plus the accepted bit and
that the row is readable.
The bools are integers.
Uniqueness is node_id and user_id.
The same pair does not write again.
The ten bools stay on the row and are not the key.
A different one of those for the same pair is history_rewrite and leaves
the row.
A missing connected, node_plugin_priority, over_all_connected,
priority_over_self, node_controls_movement, or movement_is_a_request
records as true.
A missing interferes_with_privacy, interferes_with_ownership,
priority_over_others, or dictates_movement records as false.
One that is not that value, or not a bool, is history_rewrite.
The check uses type is str.
A string subclass is not a string.
An empty node id, or a node id whose type is not str, is node_id_missing.
An empty user id, or a user id whose type is not str, is user_id_missing.
Those refusals write nothing.
The store does not add a stricter input rule.
A returned node id or user id that is missing, not a plain string, or
empty is history_rewrite.
joins, installs, holds_sol, writes_balance, routes_sol, and stored stay
off the row.
The check returns each of those false.
A missing one still records the row.
One that is not false is history_rewrite.
A string subclass of one of them is history_rewrite.
A stored bit that is not a bool returns without a write before that rule.
A result that names a balance, an internal economy, plugin object
semantics, or a fee is history_rewrite when that value is not false.
A false closed flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not apply the priority, does not accept a move, does not commit
a position, and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_priority import (
    ObservationError,
    check_plugin_priority,
)

_TABLE = "live_plugin_priority"
_KIND = "plugin_priority"
_FIELDS = (
    ("connected", True),
    ("node_plugin_priority", True),
    ("over_all_connected", True),
    ("interferes_with_privacy", False),
    ("interferes_with_ownership", False),
    ("priority_over_self", True),
    ("priority_over_others", False),
    ("node_controls_movement", True),
    ("movement_is_a_request", True),
    ("dictates_movement", False),
)
_OFF = (
    "joins",
    "installs",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_priority (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    connected INTEGER NOT NULL,
    node_plugin_priority INTEGER NOT NULL,
    over_all_connected INTEGER NOT NULL,
    interferes_with_privacy INTEGER NOT NULL,
    interferes_with_ownership INTEGER NOT NULL,
    priority_over_self INTEGER NOT NULL,
    priority_over_others INTEGER NOT NULL,
    node_controls_movement INTEGER NOT NULL,
    movement_is_a_request INTEGER NOT NULL,
    dictates_movement INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (node_id, user_id)
)
"""

_INSERT = """
INSERT INTO live_plugin_priority (
    kind,
    node_id,
    user_id,
    connected,
    node_plugin_priority,
    over_all_connected,
    interferes_with_privacy,
    interferes_with_ownership,
    priority_over_self,
    priority_over_others,
    node_controls_movement,
    movement_is_a_request,
    dictates_movement,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    user_id,
    connected,
    node_plugin_priority,
    over_all_connected,
    interferes_with_privacy,
    interferes_with_ownership,
    priority_over_self,
    priority_over_others,
    node_controls_movement,
    movement_is_a_request,
    dictates_movement,
    accepted,
    readable
FROM live_plugin_priority
WHERE node_id = ? AND user_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_priority table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_priority_no_update",
        """
        CREATE TRIGGER live_plugin_priority_no_update
        BEFORE UPDATE ON live_plugin_priority
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_priority_no_delete",
        """
        CREATE TRIGGER live_plugin_priority_no_delete
        BEFORE DELETE ON live_plugin_priority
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


def _plain(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _bit(accepted: dict[str, object], field: str, required: bool) -> int:
    if field not in accepted:
        return 1 if required else 0
    value = accepted[field]
    if type(value) is not bool or value is not required:
        raise ObservationError("history_rewrite")
    return 1 if required else 0


def _priority_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    node_id = _plain(accepted, "node_id")
    user_id = _plain(accepted, "user_id")
    bits = tuple(_bit(accepted, field, required) for field, required in _FIELDS)
    if "accepted" in accepted:
        accepted_bit = accepted["accepted"]
        if type(accepted_bit) is not bool or accepted_bit is not True:
            raise ObservationError("history_rewrite")
    return (kind, node_id, user_id, *bits, 1, 1)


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


def store_plugin_priority(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    user_id: object,
    connected: object,
    node_plugin_priority: object,
    over_all_connected: object,
    interferes_with_privacy: object,
    interferes_with_ownership: object,
    priority_over_self: object,
    priority_over_others: object,
    node_controls_movement: object,
    movement_is_a_request: object,
    dictates_movement: object,
    joins: object = False,
    installs: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same pair does not write again."""
    accepted = check_plugin_priority(
        node_id=node_id,
        user_id=user_id,
        connected=connected,
        node_plugin_priority=node_plugin_priority,
        over_all_connected=over_all_connected,
        interferes_with_privacy=interferes_with_privacy,
        interferes_with_ownership=interferes_with_ownership,
        priority_over_self=priority_over_self,
        priority_over_others=priority_over_others,
        node_controls_movement=node_controls_movement,
        movement_is_a_request=movement_is_a_request,
        dictates_movement=dictates_movement,
        joins=joins,
        installs=installs,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if "kind" in accepted and accepted["kind"] != _KIND:
        return accepted
    if "kind" in accepted and type(accepted["kind"]) is not str:
        raise ObservationError("history_rewrite")
    for field in ("stored", "readable"):
        if field in accepted and type(accepted[field]) is not bool:
            return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    if "readable" in accepted and accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _priority_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
