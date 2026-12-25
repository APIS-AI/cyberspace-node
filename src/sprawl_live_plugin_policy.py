"""Store one live plugin policy after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A policy is written only after check_plugin_policy accepts it.
This module does not copy those rules.
The row records the governing group, the role id, the policy, that no
permission was granted, and that it is not a room permission.
Allow, deny, and inherit each keep their own row.
A plugin policy is not a room permission.
A second governor is refused.
The same governing group, role, and policy do not write again.
A different granted or room-permission fact is history_rewrite and leaves
the row.
A governing group that is not a str is not stored.
A role id that is not a str is not stored.
A policy that is not a str is not stored.
A policy outside allow, deny, and inherit is not stored.
A flag that is not a bool is not stored.
The second governor flag stays off the row.
The table is append-only.
No lamport, balance, or fee column.
This module does not call Solana and does not route SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_role_permission import PermissionError, check_plugin_policy

_TABLE = "live_plugin_policy"
_POLICIES = frozenset({"allow", "deny", "inherit"})

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_policy (
    governing_group TEXT NOT NULL,
    role_id TEXT NOT NULL,
    policy TEXT NOT NULL,
    permission_granted INTEGER NOT NULL,
    room_permission INTEGER NOT NULL,
    PRIMARY KEY (governing_group, role_id, policy)
)
"""

_INSERT = """
INSERT INTO live_plugin_policy (
    governing_group, role_id, policy, permission_granted, room_permission
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT governing_group, role_id, policy, permission_granted, room_permission
FROM live_plugin_policy
WHERE governing_group = ? AND role_id = ? AND policy = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_policy table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_policy_no_update",
        """
        CREATE TRIGGER live_plugin_policy_no_update
        BEFORE UPDATE ON live_plugin_policy
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_policy_no_delete",
        """
        CREATE TRIGGER live_plugin_policy_no_delete
        BEFORE DELETE ON live_plugin_policy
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
    governing_group: str,
    role_id: str,
    policy: str,
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(
        _READ,
        (governing_group, role_id, policy),
    ).fetchone()


def _same(
    row: tuple[object, ...],
    governing_group: str,
    role_id: str,
    policy: str,
    permission_granted: int,
    room_permission: int,
) -> bool:
    return (
        row[0] == governing_group
        and row[1] == role_id
        and row[2] == policy
        and row[3] == permission_granted
        and row[4] == room_permission
    )


def store_plugin_policy(
    conn: sqlite3.Connection,
    *,
    governing_group: object = None,
    role_id: object = None,
    policy: object = None,
    second_governor: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one policy. The same governing group, role, and policy do not write again."""
    accepted = check_plugin_policy(
        governing_group=governing_group,
        role_id=role_id,
        policy=policy,
        second_governor=second_governor,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    observed_group = _text(accepted["governing_group"])
    observed_role = _text(accepted["role_id"])
    observed_policy = _text(accepted["policy"])
    permission_granted = accepted["permission_granted"]
    room_permission = accepted["room_permission"]
    governor = accepted["second_governor"]
    if (
        observed_group is None
        or observed_role is None
        or observed_policy not in _POLICIES
        or type(permission_granted) is not bool
        or type(room_permission) is not bool
        or type(governor) is not bool
        or type(accepted["holds_sol"]) is not bool
        or type(accepted["writes_balance"]) is not bool
        or type(accepted["routes_sol"]) is not bool
    ):
        return accepted
    if accepted["stored"] is not False:
        raise PermissionError("history_rewrite")
    if permission_granted is not False or room_permission is not False:
        raise PermissionError("history_rewrite")
    if governor is not False:
        raise PermissionError("history_rewrite")
    if (
        accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
    ):
        raise PermissionError("history_rewrite")
    stored = _fetch(conn, observed_group, observed_role, observed_policy)
    if stored is not None:
        if _same(
            stored,
            observed_group,
            observed_role,
            observed_policy,
            0,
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
            observed_policy,
            0,
            0,
        ),
    )
    return accepted
