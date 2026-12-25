"""Store a live item stack after check_stack_split or check_stack_merge accepts it.

The node runtime reaches this store through sprawl_live_records.
A split is written only after check_stack_split accepts it.
A merge is written only after check_stack_merge accepts it.
This module does not copy those rules. A service token quantity is not a balance.
A refused check writes nothing. No lamport, balance, or fee column.
This module does not call Solana.
"""

from __future__ import annotations

import sqlite3

from sprawl_item_stack import ItemStackError, check_stack_merge, check_stack_split

_CREATE = """
CREATE TABLE IF NOT EXISTS live_item_stack (
    item_id TEXT PRIMARY KEY,
    definition_id TEXT NOT NULL,
    owner_subject_id TEXT NOT NULL,
    definition_type TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    record_state TEXT NOT NULL
)
"""

_INSERT = """
INSERT INTO live_item_stack (
    item_id, definition_id, owner_subject_id, definition_type,
    quantity, record_state
) VALUES (?, ?, ?, ?, ?, 'active')
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_item_stack table and no other table."""
    conn.execute(_CREATE)


def _table_exists(conn: sqlite3.Connection) -> bool:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_item_stack'
        """
    ).fetchone()
    return found is not None


def _fetch(conn: sqlite3.Connection, item_id: str) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(
        """
        SELECT item_id, definition_id, owner_subject_id, definition_type,
               quantity, record_state
        FROM live_item_stack
        WHERE item_id = ?
        """,
        (item_id,),
    ).fetchone()


def _changed(cursor: sqlite3.Cursor) -> None:
    if cursor.rowcount != 1:
        raise ItemStackError("stack_missing")


def _insert_active(
    conn: sqlite3.Connection,
    *,
    item_id: object,
    definition_id: object,
    owner_subject_id: object,
    definition_type: object,
    quantity: object,
) -> None:
    conn.execute(
        _INSERT,
        (item_id, definition_id, owner_subject_id, definition_type, quantity),
    )


def store_split(
    conn: sqlite3.Connection,
    *,
    item_id: str,
    new_item_id: str,
    definition_id: str,
    owner_subject_id: str,
    is_fungible: bool,
    quantity: int,
    left: int,
    right: int,
    definition_type: str,
) -> dict[str, object]:
    """Insert or update the split the check accepted. A refusal writes nothing."""
    created = _fetch(conn, new_item_id)
    source = _fetch(conn, item_id)
    if created is not None or source is not None:
        if created is not None:
            raise ItemStackError("status_mismatch")
        if source is None:
            raise ItemStackError("status_mismatch")
        if source[5] != "active":
            raise ItemStackError("status_mismatch")
        if (
            source[2] != owner_subject_id
            or source[1] != definition_id
            or source[3] != definition_type
        ):
            raise ItemStackError("stack_mismatch")
        if type(quantity) is not int or source[4] != quantity:
            raise ItemStackError("quantity_mismatch")
        accepted = check_stack_split(
            item_id=item_id,
            new_item_id=new_item_id,
            definition_id=definition_id,
            owner_subject_id=owner_subject_id,
            is_fungible=is_fungible,
            quantity=quantity,
            left=left,
            right=right,
            definition_type=definition_type,
        )
        _changed(
            conn.execute(
                """
                UPDATE live_item_stack
                SET quantity = ?
                WHERE item_id = ?
                  AND quantity = ?
                  AND record_state = 'active'
                """,
                (accepted["left"], source[0], source[4]),
            )
        )
        _insert_active(
            conn,
            item_id=accepted["new_item_id"],
            definition_id=accepted["definition_id"],
            owner_subject_id=accepted["owner_subject_id"],
            definition_type=accepted["definition_type"],
            quantity=accepted["right"],
        )
        return accepted

    accepted = check_stack_split(
        item_id=item_id,
        new_item_id=new_item_id,
        definition_id=definition_id,
        owner_subject_id=owner_subject_id,
        is_fungible=is_fungible,
        quantity=quantity,
        left=left,
        right=right,
        definition_type=definition_type,
    )
    ensure_schema(conn)
    _insert_active(
        conn,
        item_id=accepted["item_id"],
        definition_id=accepted["definition_id"],
        owner_subject_id=accepted["owner_subject_id"],
        definition_type=accepted["definition_type"],
        quantity=accepted["left"],
    )
    _insert_active(
        conn,
        item_id=accepted["new_item_id"],
        definition_id=accepted["definition_id"],
        owner_subject_id=accepted["owner_subject_id"],
        definition_type=accepted["definition_type"],
        quantity=accepted["right"],
    )
    return accepted


def store_merge(
    conn: sqlite3.Connection,
    *,
    kept_item_id: str,
    consumed_item_id: str,
    definition_id: str,
    other_definition_id: str,
    owner_subject_id: str,
    other_owner_subject_id: str,
    location_type: str,
    location_ref: str,
    other_location_type: str,
    other_location_ref: str,
    is_fungible: bool,
    other_is_fungible: bool,
    quantity: int,
    other_quantity: int,
) -> dict[str, object]:
    """Update the merge the check accepted. A missing row does not create one."""
    if not _table_exists(conn):
        raise ItemStackError("stack_missing")
    kept = _fetch(conn, kept_item_id)
    consumed = _fetch(conn, consumed_item_id)
    if kept is None or consumed is None:
        raise ItemStackError("stack_missing")
    if kept[5] != "active" or consumed[5] != "active":
        raise ItemStackError("status_mismatch")
    if (
        kept[1] != definition_id
        or kept[2] != owner_subject_id
        or consumed[1] != other_definition_id
        or consumed[2] != other_owner_subject_id
    ):
        raise ItemStackError("stack_mismatch")
    if (
        type(quantity) is not int
        or type(other_quantity) is not int
        or kept[4] != quantity
        or consumed[4] != other_quantity
    ):
        raise ItemStackError("quantity_mismatch")
    accepted = check_stack_merge(
        kept_item_id=kept_item_id,
        consumed_item_id=consumed_item_id,
        definition_id=definition_id,
        other_definition_id=other_definition_id,
        owner_subject_id=owner_subject_id,
        other_owner_subject_id=other_owner_subject_id,
        location_type=location_type,
        location_ref=location_ref,
        other_location_type=other_location_type,
        other_location_ref=other_location_ref,
        is_fungible=is_fungible,
        other_is_fungible=other_is_fungible,
        quantity=quantity,
        other_quantity=other_quantity,
    )
    _changed(
        conn.execute(
            """
            UPDATE live_item_stack
            SET quantity = ?
            WHERE item_id = ?
              AND quantity = ?
              AND record_state = 'active'
            """,
            (accepted["quantity"], kept[0], kept[4]),
        )
    )
    _changed(
        conn.execute(
            """
            UPDATE live_item_stack
            SET record_state = 'consumed'
            WHERE item_id = ?
              AND quantity = ?
              AND record_state = 'active'
            """,
            (consumed[0], consumed[4]),
        )
    )
    return accepted
