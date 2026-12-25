"""Store one live role permission after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A permission is written only after check_role_permission accepts it.
This module does not copy those rules.
The row records the group id, the role id, the identity id, the permission,
the action, whether that permission excluded, and that the node was not
delisted.
An active membership keeps only the named permission.
Display does not drop that grant.
room.kick does not grant room.delete.
Observe and exclude each keep their own row.
An exclude of room.kick or group.admin records that the permission excluded.
An observe does not delist the node.
The same group, role, identity, permission, and action do not write again.
A different excluded or delisted fact is history_rewrite and leaves the row.
A group id that is not a str is not stored.
A role id that is not a str is not stored.
An identity id that is not a str is not stored.
A permission that is not a str is not stored.
A permission outside the named keys is not stored.
An action that is not a str is not stored.
An action outside observe and exclude is not stored.
A flag that is not a bool is not stored.
The display flag stays off the row.
The table is append-only.
No lamport, balance, or fee column.
This module does not call Solana and does not route SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_role_permission import PermissionError, check_role_permission

_TABLE = "live_role_permission"
_ACTIONS = frozenset({"observe", "exclude"})
_STAFF_GRANT_KEYS = frozenset({"room.kick", "group.admin"})
_PERMISSIONS = frozenset(
    {
        "group.admin",
        "group.profile.edit",
        "group.member.add",
        "group.member.remove",
        "group.role.create",
        "group.role.assign",
        "room.create",
        "room.edit",
        "room.delete",
        "room.mute",
        "chat.images.manage",
        "room.join_request_inspect",
        "room.kick",
        "portal.create",
        "portal.edit",
        "portal.delete",
        "item.spawn.own",
        "item.spawn.foreign",
        "item.return.one",
        "item.return.all",
        "item.return.all_by_owner",
    }
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_role_permission (
    group_id TEXT NOT NULL,
    role_id TEXT NOT NULL,
    identity_id TEXT NOT NULL,
    permission TEXT NOT NULL,
    action TEXT NOT NULL,
    excluded INTEGER NOT NULL,
    delisted INTEGER NOT NULL,
    PRIMARY KEY (group_id, role_id, identity_id, permission, action)
)
"""

_INSERT = """
INSERT INTO live_role_permission (
    group_id, role_id, identity_id, permission, action, excluded, delisted
) VALUES (?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT group_id, role_id, identity_id, permission, action, excluded, delisted
FROM live_role_permission
WHERE group_id = ? AND role_id = ? AND identity_id = ?
  AND permission = ? AND action = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_role_permission table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_role_permission_no_update",
        """
        CREATE TRIGGER live_role_permission_no_update
        BEFORE UPDATE ON live_role_permission
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_role_permission_no_delete",
        """
        CREATE TRIGGER live_role_permission_no_delete
        BEFORE DELETE ON live_role_permission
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


def _text(value: object) -> str | None:
    if type(value) is str:
        return value
    return None


def _recorded(accepted: dict[str, object], name: str, fallback: object) -> object:
    if name in accepted:
        return accepted[name]
    return fallback


def _fetch(
    conn: sqlite3.Connection,
    group_id: str,
    role_id: str,
    identity_id: str,
    permission: str,
    action: str,
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(
        _READ,
        (group_id, role_id, identity_id, permission, action),
    ).fetchone()


def _same(
    row: tuple[object, ...],
    group_id: str,
    role_id: str,
    identity_id: str,
    permission: str,
    action: str,
    excluded: int,
    delisted: int,
) -> bool:
    return (
        row[0] == group_id
        and row[1] == role_id
        and row[2] == identity_id
        and row[3] == permission
        and row[4] == action
        and row[5] == excluded
        and row[6] == delisted
    )


def store_role_permission(
    conn: sqlite3.Connection,
    *,
    group_id: object = None,
    role_id: object = None,
    identity_id: object = None,
    membership_state: object = "active",
    permission: object = None,
    action: object = "observe",
    display_only: object = False,
    drops_permission: object = False,
    implied: object = False,
    staff_grant_live: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one permission. The same group, role, identity, permission, and action do not write again."""
    accepted = check_role_permission(
        group_id=group_id,
        role_id=role_id,
        identity_id=identity_id,
        membership_state=membership_state,
        permission=permission,
        action=action,
        display_only=display_only,
        drops_permission=drops_permission,
        implied=implied,
        staff_grant_live=staff_grant_live,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    observed_group = _text(_recorded(accepted, "group_id", group_id))
    observed_role = _text(_recorded(accepted, "role_id", role_id))
    observed_identity = _text(_recorded(accepted, "identity_id", identity_id))
    observed_permission = _text(accepted["permission"])
    observed_action = _text(accepted["action"])
    excluded = accepted["excluded_by_permission"]
    delisted = accepted["delisted"]
    merged = accepted["merged"]
    staff_exclusion = accepted["staff_exclusion"]
    granted = accepted["granted"]
    if (
        observed_group is None
        or observed_role is None
        or observed_identity is None
        or observed_permission not in _PERMISSIONS
        or observed_action not in _ACTIONS
        or type(excluded) is not bool
        or type(delisted) is not bool
        or type(merged) is not bool
        or type(staff_exclusion) is not bool
        or type(granted) is not list
        or type(accepted["holds_sol"]) is not bool
        or type(accepted["writes_balance"]) is not bool
        or type(accepted["routes_sol"]) is not bool
    ):
        return accepted
    if accepted["stored"] is not False or delisted is not False:
        raise PermissionError("history_rewrite")
    if merged is not False or staff_exclusion is not False:
        raise PermissionError("history_rewrite")
    if granted != [observed_permission]:
        raise PermissionError("history_rewrite")
    expected_excluded = (
        observed_action == "exclude" and observed_permission in _STAFF_GRANT_KEYS
    )
    if excluded is not expected_excluded:
        raise PermissionError("history_rewrite")
    if (
        accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
    ):
        raise PermissionError("history_rewrite")
    stored_excluded = 1 if excluded else 0
    stored = _fetch(
        conn,
        observed_group,
        observed_role,
        observed_identity,
        observed_permission,
        observed_action,
    )
    if stored is not None:
        if _same(
            stored,
            observed_group,
            observed_role,
            observed_identity,
            observed_permission,
            observed_action,
            stored_excluded,
            0,
        ):
            return accepted
        raise PermissionError("history_rewrite")
    ensure_schema(conn)
    conn.execute(
        _INSERT,
        (
            observed_group,
            observed_role,
            observed_identity,
            observed_permission,
            observed_action,
            stored_excluded,
            0,
        ),
    )
    return accepted
