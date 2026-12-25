"""Store one live skeleton command after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A command is written only after check_skeleton_commands accepts it.
This module does not copy those rules.
The check returns the action and the accepted bit, so those stay on the row.
The check does not return a kind, an MCP bit, a readable bit, or a stored bit.
The row records the kind, the action, the accepted bit, and that the row is
readable.
The kind is skeleton_commands.
The accepted bit is true.
Section 11 is the stable command set.
An action is one of the thirteen world commands.
The action can exist before MCP exposure.
MCP is not required for the action to be in the set.
The MCP bit stays off the row.
It is not the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the action.
The same action does not write again.
An MCP bit the check accepts does not write it again.
A different action is another row.
An action of only spaces is not a row.
A case-different action is not a row.
An empty action is not a row.
A different accepted bit for that action is history_rewrite and leaves the row.
A different readable bit for that action is history_rewrite and leaves the row.
A kind that is not skeleton commands returns without a write.
A missing kind still records the row.
A kind that is not a string and is not skeleton commands returns without a write.
A kind that is a string subclass of skeleton commands is history_rewrite.
A returned action that is missing, not a string, empty, a string subclass, or
not one of the thirteen is history_rewrite.
A string subclass is not a string.
A string subclass of an action passes the check when the value matches and is
history_rewrite.
It is not a row.
The check can return a string subclass.
An accepted bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is false still records the row.
A stored bit that is missing still records the row.
A stored bit that is not a bool returns without a write.
A result that names an MCP bit, a balance, a SOL hold, an internal economy,
plugin object semantics, or a fee is history_rewrite when that value is not
false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a closed flag on the result is history_rewrite.
An MCP bit that is exactly true is mcp_not_required.
That refusal is checked before the action.
An empty action is action_missing.
A string subclass of an empty action is action_missing.
Any other action is action_unknown.
An action of only spaces is action_unknown.
A case-different action is action_unknown.
An action that is not a string and is not a matching subclass is
action_unknown.
A string subclass of an action that is not in the set is action_unknown.
The check uses identity with True on the MCP bit.
It does not require a bool.
A non-bool the check accepts is the same row and stays off it.
The store does not add a bool rule.
An MCP requirement, a missing action, and an unknown action write nothing.
A hold of SOL, a written balance, and a routed balance write nothing when
the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not decide that a command is valid.
It does not dispatch a command.
It does not store an MCP bit.
It does not store a private key.
The claim is readable.
The action is one section 11 action the check returned.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_skeleton_commands import (
    ObservationError,
    check_skeleton_commands,
)

_TABLE = "live_skeleton_commands"
_KIND = "skeleton_commands"
_ACTIONS = frozenset(
    {
        "world.inspect_root",
        "world.inspect_current_room",
        "world.inspect_scene_objects",
        "world.inspect_participants",
        "world.inspect_movement_state",
        "world.move",
        "world.create_room",
        "world.expand_room",
        "world.update_room",
        "world.inspect_portals",
        "world.create_portal",
        "world.place_portal_end",
        "world.traverse_portal",
    }
)
_CLOSED = (
    "mcp_required",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_skeleton_commands (
    kind TEXT NOT NULL,
    action TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, action)
)
"""

_INSERT = """
INSERT INTO live_skeleton_commands (
    kind, action, accepted, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, action, accepted, readable
FROM live_skeleton_commands
WHERE kind = ? AND action = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_skeleton_commands table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_skeleton_commands_no_update",
        """
        CREATE TRIGGER live_skeleton_commands_no_update
        BEFORE UPDATE ON live_skeleton_commands
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_skeleton_commands_no_delete",
        """
        CREATE TRIGGER live_skeleton_commands_no_delete
        BEFORE DELETE ON live_skeleton_commands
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
    for name in _CLOSED:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _commands_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    action = accepted.get("action")
    if type(action) is not str or action not in _ACTIONS:
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        action,
        1,
        1,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(
        _READ,
        (key[0], key[1]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_skeleton_commands(
    conn: sqlite3.Connection,
    *,
    action: object,
    mcp_required: object = False,
) -> dict[str, object]:
    """Store one accepted command. The same action does not write again."""
    accepted = check_skeleton_commands(
        action=action,
        mcp_required=mcp_required,
    )
    if "kind" in accepted and accepted["kind"] != _KIND:
        return accepted
    if "kind" in accepted and type(accepted["kind"]) is not str:
        raise ObservationError("history_rewrite")
    for name in ("stored", "readable"):
        if name in accepted and type(accepted[name]) is not bool:
            return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    if "readable" in accepted and accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _commands_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
