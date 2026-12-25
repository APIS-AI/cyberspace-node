"""Store one live group after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A group is written only after check_group accepts it.
This module does not copy those rules.
The row records the group id, the scope, whether it is free,
and that no fee was collected.
A local group is free and governs one node.
A network group is portable and may name more than one node.
A local group cannot name a second node.
A second governor is refused.
The same group and scope do not write again.
A different free fact is history_rewrite and leaves the row.
A collected fee is history_rewrite and leaves the row.
A group id that is not a str is not stored.
A scope that is not local or network is not stored.
A free flag that is not a bool is not stored.
A collected flag that is not a bool is not stored.
The node list, the name, the owner, and the room stay off the row.
The table is append-only.
No lamport, balance, or fee column.
This module does not call Solana and does not route SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_group import GroupError, check_group

_TABLE = "live_group"
_SCOPES = frozenset({"local", "network"})

_CREATE = """
CREATE TABLE IF NOT EXISTS live_group (
    group_id TEXT NOT NULL,
    group_scope TEXT NOT NULL,
    free INTEGER NOT NULL,
    collected INTEGER NOT NULL,
    PRIMARY KEY (group_id, group_scope)
)
"""

_INSERT = """
INSERT INTO live_group (
    group_id, group_scope, free, collected
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT group_id, group_scope, free, collected
FROM live_group
WHERE group_id = ? AND group_scope = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_group table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_group_no_update",
        """
        CREATE TRIGGER live_group_no_update
        BEFORE UPDATE ON live_group
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_group_no_delete",
        """
        CREATE TRIGGER live_group_no_delete
        BEFORE DELETE ON live_group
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
    group_scope: str,
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (group_id, group_scope)).fetchone()


def _same(
    row: tuple[object, ...],
    group_id: str,
    group_scope: str,
    free: int,
    collected: int,
) -> bool:
    return (
        row[0] == group_id
        and row[1] == group_scope
        and row[2] == free
        and row[3] == collected
    )


def store_group(
    conn: sqlite3.Connection,
    *,
    group_id: object = "",
    group_key: object = "",
    group_scope: object = "",
    display_name: object = "",
    owner_identity_id: object = "",
    default_room_id: object = "",
    description: object = "",
    image_url: object = "",
    visibility: object = "",
    status: object = "",
    metadata: object = None,
    node_ids: object = None,
    governing: object = False,
    another_governing: object = False,
    owner_default: object = False,
    is_plugin: object = False,
    social_kind: object = None,
    collects_fee: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one group. The same group and scope do not write again."""
    accepted = check_group(
        group_id=group_id,  # type: ignore[arg-type]
        group_key=group_key,  # type: ignore[arg-type]
        group_scope=group_scope,  # type: ignore[arg-type]
        display_name=display_name,  # type: ignore[arg-type]
        owner_identity_id=owner_identity_id,  # type: ignore[arg-type]
        default_room_id=default_room_id,  # type: ignore[arg-type]
        description=description,  # type: ignore[arg-type]
        image_url=image_url,  # type: ignore[arg-type]
        visibility=visibility,  # type: ignore[arg-type]
        status=status,  # type: ignore[arg-type]
        metadata=metadata,
        node_ids=node_ids,  # type: ignore[arg-type]
        governing=governing,  # type: ignore[arg-type]
        another_governing=another_governing,  # type: ignore[arg-type]
        owner_default=owner_default,  # type: ignore[arg-type]
        is_plugin=is_plugin,  # type: ignore[arg-type]
        social_kind=social_kind,  # type: ignore[arg-type]
        collects_fee=collects_fee,  # type: ignore[arg-type]
        holds_sol=holds_sol,  # type: ignore[arg-type]
        writes_balance=writes_balance,  # type: ignore[arg-type]
        routes_sol=routes_sol,  # type: ignore[arg-type]
    )
    observed_id = _text(accepted["group_id"])
    observed_scope = _text(accepted["group_scope"])
    free = accepted["free"]
    collected = accepted["fee_collected"]
    if (
        observed_id is None
        or observed_scope not in _SCOPES
        or type(free) is not bool
        or type(collected) is not bool
    ):
        return accepted
    if collected is not False or accepted["stored"] is not False:
        raise GroupError("history_rewrite")
    if free is not (observed_scope == "local"):
        raise GroupError("history_rewrite")
    if (
        accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
    ):
        raise GroupError("history_rewrite")
    stored_free = 1 if free else 0
    stored = _fetch(conn, observed_id, observed_scope)
    if stored is not None:
        if _same(stored, observed_id, observed_scope, stored_free, 0):
            return accepted
        raise GroupError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, (observed_id, observed_scope, stored_free, 0))
    return accepted
