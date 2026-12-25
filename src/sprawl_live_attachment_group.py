"""Store one live attachment group after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A group is written only after check_attachment_group accepts it.
This module does not copy those rules.
The row records the group type, the state, the members, and the detach scope.
The same group does not write again.
A different record for that id is history_rewrite and leaves the row.
A closed group stays readable. Neither detach scope removes a member.
The table is append-only.
A royalty is not a debit of a server balance.
No lamport, balance, or fee column.
This module does not call Solana.
"""

from __future__ import annotations

import json
import sqlite3

from sprawl_attachment_group import AttachmentGroupError, check_attachment_group

_TABLE = "live_attachment_group"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_attachment_group (
    attachment_group_id TEXT PRIMARY KEY,
    group_type TEXT NOT NULL,
    group_state TEXT NOT NULL,
    member_ids TEXT NOT NULL,
    detach_scope TEXT NOT NULL
)
"""

_INSERT = """
INSERT INTO live_attachment_group (
    attachment_group_id, group_type, group_state, member_ids, detach_scope
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT attachment_group_id, group_type, group_state, member_ids, detach_scope
FROM live_attachment_group
WHERE attachment_group_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_attachment_group table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_attachment_group_no_update",
        """
        CREATE TRIGGER live_attachment_group_no_update
        BEFORE UPDATE ON live_attachment_group
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_attachment_group_no_delete",
        """
        CREATE TRIGGER live_attachment_group_no_delete
        BEFORE DELETE ON live_attachment_group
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


def _members(raw: object) -> list[str]:
    if type(raw) is not str or raw == "":
        return []
    loaded = json.loads(raw)
    if type(loaded) is not list:
        return []
    return loaded


def _encoded(members: object) -> str:
    if type(members) is not list:
        return "[]"
    return json.dumps(members, separators=(",", ":"))


def _fetch(conn: sqlite3.Connection, attachment_group_id: object) -> tuple[object, ...] | None:
    if type(attachment_group_id) is not str or attachment_group_id == "":
        return None
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (attachment_group_id,)).fetchone()


def _same(row: tuple[object, ...], accepted: dict[str, object]) -> bool:
    return (
        row[0] == accepted["attachment_group_id"]
        and row[1] == accepted["group_type"]
        and row[2] == accepted["group_state"]
        and _members(row[3]) == accepted["member_ids"]
        and row[4] == accepted["detach_scope"]
    )


def store_attachment_group(
    conn: sqlite3.Connection,
    *,
    attachment_group_id: str,
    group_type: str,
    group_state: str,
    member_ids: list[str],
    detach_scope: str,
    is_license: bool = False,
    is_item: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
) -> dict[str, object]:
    """Store one group. The same group does not write again."""
    accepted = check_attachment_group(
        attachment_group_id=attachment_group_id,
        group_type=group_type,
        group_state=group_state,
        member_ids=member_ids,
        detach_scope=detach_scope,
        is_license=is_license,
        is_item=is_item,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
    )
    stored = _fetch(conn, accepted["attachment_group_id"])
    if stored is not None:
        if _same(stored, accepted):
            return accepted
        raise AttachmentGroupError("history_rewrite")
    ensure_schema(conn)
    conn.execute(
        _INSERT,
        (
            accepted["attachment_group_id"],
            accepted["group_type"],
            accepted["group_state"],
            _encoded(accepted["member_ids"]),
            accepted["detach_scope"],
        ),
    )
    return accepted
