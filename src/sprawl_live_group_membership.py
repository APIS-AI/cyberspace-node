"""Store one live group membership after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A membership is written only after check_membership accepts it.
This module does not copy those rules.
The row records the group id, the identity id, the membership state,
whether it is active, whether it may hold a role, and that it stays readable.
Invited, active, suspended, and removed each keep their own row.
Only an active membership may hold a role.
A deleted membership is refused.
The same group, identity, and state do not write again.
A different active, may-hold-role, or readable fact is history_rewrite
and leaves the row.
A group id that is not a str is not stored.
An identity id that is not a str is not stored.
A state that is not a str is not stored.
A state outside invited, active, suspended, and removed is not stored.
A flag that is not a bool is not stored.
The deleted flag stays off the row.
The table is append-only.
No lamport, balance, or fee column.
This module does not call Solana and does not route SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_group_membership import MembershipError, check_membership

_TABLE = "live_group_membership"
_STATES = frozenset({"invited", "active", "suspended", "removed"})

_CREATE = """
CREATE TABLE IF NOT EXISTS live_group_membership (
    group_id TEXT NOT NULL,
    identity_id TEXT NOT NULL,
    membership_state TEXT NOT NULL,
    active INTEGER NOT NULL,
    may_hold_role INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (group_id, identity_id, membership_state)
)
"""

_INSERT = """
INSERT INTO live_group_membership (
    group_id, identity_id, membership_state, active, may_hold_role, readable
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT group_id, identity_id, membership_state, active, may_hold_role, readable
FROM live_group_membership
WHERE group_id = ? AND identity_id = ? AND membership_state = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_group_membership table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_group_membership_no_update",
        """
        CREATE TRIGGER live_group_membership_no_update
        BEFORE UPDATE ON live_group_membership
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_group_membership_no_delete",
        """
        CREATE TRIGGER live_group_membership_no_delete
        BEFORE DELETE ON live_group_membership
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
    group_id: str,
    identity_id: str,
    membership_state: str,
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (group_id, identity_id, membership_state)).fetchone()


def _same(
    row: tuple[object, ...],
    group_id: str,
    identity_id: str,
    membership_state: str,
    active: int,
    may_hold_role: int,
    readable: int,
) -> bool:
    return (
        row[0] == group_id
        and row[1] == identity_id
        and row[2] == membership_state
        and row[3] == active
        and row[4] == may_hold_role
        and row[5] == readable
    )


def store_group_membership(
    conn: sqlite3.Connection,
    *,
    group_id: object = None,
    identity_id: object = None,
    membership_state: object = None,
    deleted: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one membership. The same group, identity, and state do not write again."""
    accepted = check_membership(
        group_id=group_id,
        identity_id=identity_id,
        membership_state=membership_state,
        deleted=deleted,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    observed_group = _text(accepted["group_id"])
    observed_identity = _text(accepted["identity_id"])
    observed_state = _text(accepted["membership_state"])
    active = accepted["active"]
    may_hold = accepted["may_hold_role"]
    readable = accepted["readable"]
    if (
        observed_group is None
        or observed_identity is None
        or observed_state not in _STATES
        or type(active) is not bool
        or type(may_hold) is not bool
        or type(readable) is not bool
    ):
        return accepted
    if readable is not True or accepted["stored"] is not False:
        raise MembershipError("history_rewrite")
    if active is not (observed_state == "active"):
        raise MembershipError("history_rewrite")
    if may_hold is not active:
        raise MembershipError("history_rewrite")
    if (
        accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
    ):
        raise MembershipError("history_rewrite")
    stored_active = 1 if active else 0
    stored_role = 1 if may_hold else 0
    stored = _fetch(conn, observed_group, observed_identity, observed_state)
    if stored is not None:
        if _same(
            stored,
            observed_group,
            observed_identity,
            observed_state,
            stored_active,
            stored_role,
            1,
        ):
            return accepted
        raise MembershipError("history_rewrite")
    ensure_schema(conn)
    conn.execute(
        _INSERT,
        (
            observed_group,
            observed_identity,
            observed_state,
            stored_active,
            stored_role,
            1,
        ),
    )
    return accepted
