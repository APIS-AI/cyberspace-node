"""Store one live group role after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A role is written only after check_role accepts it.
This module does not copy those rules.
The row records the role id, the group id, the role key, whether it is
protected, the action, and that the role was not removed.
A title is presentation and does not grant a permission.
The owner role stays.
Delete and detach are refused while the role is protected.
A custom role may be observed.
A delete or a detach records that it would remove or detach without
removing the role.
Observe, delete, and detach each keep their own row.
The same role, group, key, and action do not write again.
A different protected or removed fact is history_rewrite and leaves the row.
A role id that is not a str is not stored.
A group id that is not a str is not stored.
A role key that is not a str is not stored.
An action that is not a str is not stored.
An action outside observe, delete, and detach is not stored.
A protected flag that is not a bool is not stored.
A removed flag that is not a bool is not stored.
The title, the display name, and the permission list stay off the row.
The table is append-only.
No lamport, balance, or fee column.
This module does not call Solana and does not route SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_group_role import RoleError, check_role

_TABLE = "live_group_role"
_ACTIONS = frozenset({"observe", "delete", "detach"})

_CREATE = """
CREATE TABLE IF NOT EXISTS live_group_role (
    role_id TEXT NOT NULL,
    group_id TEXT NOT NULL,
    role_key TEXT NOT NULL,
    protected INTEGER NOT NULL,
    action TEXT NOT NULL,
    removed INTEGER NOT NULL,
    PRIMARY KEY (role_id, group_id, role_key, action)
)
"""

_INSERT = """
INSERT INTO live_group_role (
    role_id, group_id, role_key, protected, action, removed
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT role_id, group_id, role_key, protected, action, removed
FROM live_group_role
WHERE role_id = ? AND group_id = ? AND role_key = ? AND action = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_group_role table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_group_role_no_update",
        """
        CREATE TRIGGER live_group_role_no_update
        BEFORE UPDATE ON live_group_role
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_group_role_no_delete",
        """
        CREATE TRIGGER live_group_role_no_delete
        BEFORE DELETE ON live_group_role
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


def _fetch(
    conn: sqlite3.Connection,
    role_id: str,
    group_id: str,
    role_key: str,
    action: str,
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (role_id, group_id, role_key, action)).fetchone()


def _same(
    row: tuple[object, ...],
    role_id: str,
    group_id: str,
    role_key: str,
    action: str,
    protected: int,
    removed: int,
) -> bool:
    return (
        row[0] == role_id
        and row[1] == group_id
        and row[2] == role_key
        and row[3] == protected
        and row[4] == action
        and row[5] == removed
    )


def store_group_role(
    conn: sqlite3.Connection,
    *,
    role_id: object = None,
    group_id: object = None,
    role_key: object = None,
    action: object = "observe",
    protected: object = False,
    permissions: object = None,
    title: object = "",
    display_name: object = "",
    title_grants_permission: object = False,
    second_group: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
    created_at: object = None,
    updated_at: object = None,
) -> dict[str, object]:
    """Store one role. The same role, group, key, and action do not write again."""
    accepted = check_role(
        role_id=role_id,
        group_id=group_id,
        role_key=role_key,
        action=action,
        protected=protected,
        permissions=permissions,
        title=title,
        display_name=display_name,
        title_grants_permission=title_grants_permission,
        second_group=second_group,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
        created_at=created_at,
        updated_at=updated_at,
    )
    observed_role = _text(accepted["role_id"])
    observed_group = _text(accepted["group_id"])
    observed_key = _text(accepted["role_key"])
    observed_action = _text(accepted["action"])
    is_protected = accepted["protected"]
    removed = accepted["removed"]
    would_delete = accepted["would_delete"]
    would_detach = accepted["would_detach"]
    title_is_permission = accepted["title_is_permission"]
    if (
        observed_role is None
        or observed_group is None
        or observed_key is None
        or observed_action not in _ACTIONS
        or type(is_protected) is not bool
        or type(removed) is not bool
        or type(would_delete) is not bool
        or type(would_detach) is not bool
        or type(title_is_permission) is not bool
    ):
        return accepted
    if removed is not False or accepted["stored"] is not False:
        raise RoleError("history_rewrite")
    if title_is_permission is not False:
        raise RoleError("history_rewrite")
    if would_delete is not (observed_action == "delete"):
        raise RoleError("history_rewrite")
    if would_detach is not (observed_action == "detach"):
        raise RoleError("history_rewrite")
    if is_protected and observed_action in ("delete", "detach"):
        raise RoleError("history_rewrite")
    if (
        accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
    ):
        raise RoleError("history_rewrite")
    stored_protected = 1 if is_protected else 0
    stored = _fetch(conn, observed_role, observed_group, observed_key, observed_action)
    if stored is not None:
        if _same(
            stored,
            observed_role,
            observed_group,
            observed_key,
            observed_action,
            stored_protected,
            0,
        ):
            return accepted
        raise RoleError("history_rewrite")
    ensure_schema(conn)
    conn.execute(
        _INSERT,
        (
            observed_role,
            observed_group,
            observed_key,
            stored_protected,
            observed_action,
            0,
        ),
    )
    return accepted
