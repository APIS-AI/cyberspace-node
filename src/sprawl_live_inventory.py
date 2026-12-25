"""Live inventory rows on a caller-owned sqlite connection.

The node runtime reaches this store through sprawl_live_records.
ensure_schema creates only live_item_definition and live_item_instance.
A check accepts a row before this module stores it. Refused checks write nothing.
No lamport, balance, or fee column.
"""

from __future__ import annotations

import sqlite3

from sprawl_item_definition import check_definition, check_definition_state
from sprawl_item_instance import check_item_create, check_item_lifecycle
from sprawl_item_location import check_location_change


class LiveInventoryError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_DEFINITION = """
CREATE TABLE IF NOT EXISTS live_item_definition (
    definition_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    definition_type TEXT NOT NULL,
    creator_ref TEXT NOT NULL,
    is_fungible INTEGER NOT NULL,
    definition_state TEXT NOT NULL,
    active_count INTEGER NOT NULL,
    max_supply INTEGER,
    forge_ref TEXT,
    may_mint INTEGER NOT NULL
)
"""

_INSTANCE = """
CREATE TABLE IF NOT EXISTS live_item_instance (
    item_id TEXT PRIMARY KEY,
    definition_id TEXT NOT NULL,
    owner_subject_id TEXT NOT NULL,
    possessor_subject_id TEXT NOT NULL,
    created_by_event_id TEXT NOT NULL,
    is_fungible INTEGER NOT NULL,
    quantity INTEGER NOT NULL,
    definition_type TEXT NOT NULL,
    location_type TEXT NOT NULL,
    location_ref TEXT NOT NULL,
    lifecycle TEXT NOT NULL
)
"""


class LiveInventory:
    def __init__(self, conn: sqlite3.Connection) -> None:
        if type(conn) is not sqlite3.Connection:
            raise LiveInventoryError("bad_connection")
        self._conn = conn

    def ensure_schema(self) -> None:
        self._conn.execute(_DEFINITION)
        self._conn.execute(_INSTANCE)

    def add_definition(
        self,
        *,
        definition_id: str,
        name: str,
        definition_type: str,
        creator_ref: str,
        is_fungible: bool,
        definition_state: str,
        active_count: int,
        max_supply: int | None = None,
        forge_ref: str | None = None,
    ) -> dict[str, object]:
        accepted = check_definition(
            definition_id=definition_id,
            name=name,
            definition_type=definition_type,
            creator_ref=creator_ref,
            is_fungible=is_fungible,
            definition_state=definition_state,
            active_count=active_count,
            max_supply=max_supply,
            forge_ref=forge_ref,
        )
        self._conn.execute(
            """
            INSERT INTO live_item_definition (
                definition_id, name, definition_type, creator_ref, is_fungible,
                definition_state, active_count, max_supply, forge_ref, may_mint
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                accepted["definition_id"],
                accepted["name"],
                accepted["definition_type"],
                accepted["creator_ref"],
                1 if accepted["is_fungible"] else 0,
                accepted["definition_state"],
                accepted["active_count"],
                accepted["max_supply"],
                accepted["forge_ref"],
                1 if accepted["may_mint"] else 0,
            ),
        )
        return accepted

    def change_definition_state(
        self,
        *,
        definition_id: str,
        to_state: str,
    ) -> dict[str, object]:
        """Store one accepted status change. Existing instances stay."""
        row = self._definition_row(definition_id)
        if row is None:
            raise LiveInventoryError("missing")
        accepted = check_definition_state(
            definition_id=row[0],
            from_state=row[5],
            to_state=to_state,
        )
        self._conn.execute(
            """
            UPDATE live_item_definition
            SET definition_state = ?, may_mint = ?
            WHERE definition_id = ?
            """,
            (
                accepted["to_state"],
                1 if accepted["may_mint"] else 0,
                accepted["definition_id"],
            ),
        )
        return accepted

    def add_instance(
        self,
        *,
        item_id: str,
        definition_id: str,
        owner_subject_id: str,
        possessor_subject_id: str,
        created_by_event_id: str,
        is_fungible: bool,
        quantity: int,
        location_type: str,
        location_ref: str,
    ) -> dict[str, object]:
        row = self._definition_row(definition_id)
        counted = None
        if row is not None:
            counted = self._count_definition(row, int(row[6]) + 1)
        accepted = check_item_create(
            item_id=item_id,
            definition_id=definition_id,
            owner_subject_id=owner_subject_id,
            possessor_subject_id=possessor_subject_id,
            created_by_event_id=created_by_event_id,
            is_fungible=is_fungible,
            quantity=quantity,
            definition_exists=row is not None,
            definition_may_mint=bool(row[9]) if row is not None else False,
            definition_type=row[2] if row is not None else "",
            location_type=location_type,
            location_ref=location_ref,
        )
        self._conn.execute(
            """
            INSERT INTO live_item_instance (
                item_id, definition_id, owner_subject_id, possessor_subject_id,
                created_by_event_id, is_fungible, quantity, definition_type,
                location_type, location_ref, lifecycle
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                accepted["item_id"],
                accepted["definition_id"],
                accepted["owner_subject_id"],
                accepted["possessor_subject_id"],
                accepted["created_by_event_id"],
                1 if accepted["is_fungible"] else 0,
                accepted["quantity"],
                accepted["definition_type"],
                accepted["location_type"],
                accepted["location_ref"],
                accepted["lifecycle"],
            ),
        )
        if counted is not None:
            self._conn.execute(
                """
                UPDATE live_item_definition
                SET active_count = ?
                WHERE definition_id = ?
                """,
                (counted["active_count"], counted["definition_id"]),
            )
        return accepted

    def change_lifecycle(
        self,
        *,
        item_id: str,
        to_state: str,
        authorized: bool,
        is_fungible_changed: bool,
        ordinary_transfer: bool,
    ) -> dict[str, object]:
        current = self._instance_row(item_id)
        accepted = check_item_lifecycle(
            item_id=item_id,
            from_state=current["lifecycle"],
            to_state=to_state,
            authorized=authorized,
            is_fungible_changed=is_fungible_changed,
            ordinary_transfer=ordinary_transfer,
        )
        counted = None
        was_active = current["lifecycle"] == "active"
        now_active = accepted["to_state"] == "active"
        if was_active != now_active:
            row = self._definition_row(current["definition_id"])
            if row is None:
                raise LiveInventoryError("missing")
            delta = 1 if now_active else -1
            counted = self._count_definition(row, int(row[6]) + delta)
        self._conn.execute(
            "UPDATE live_item_instance SET lifecycle = ? WHERE item_id = ?",
            (accepted["to_state"], accepted["item_id"]),
        )
        if counted is not None:
            self._conn.execute(
                """
                UPDATE live_item_definition
                SET active_count = ?
                WHERE definition_id = ?
                """,
                (counted["active_count"], counted["definition_id"]),
            )
        return accepted

    def change_location(
        self,
        *,
        item_id: str,
        to_location_type: str,
        location_ref: str,
        actor_is_owner: bool,
    ) -> dict[str, object]:
        current = self._instance_row(item_id)
        accepted = check_location_change(
            item_id=item_id,
            owner_subject_id=current["owner_subject_id"],
            to_location_type=to_location_type,
            location_ref=location_ref,
            owner_changed=False,
            lifecycle=current["lifecycle"],
            actor_is_owner=actor_is_owner,
        )
        self._conn.execute(
            """
            UPDATE live_item_instance
            SET location_type = ?, location_ref = ?
            WHERE item_id = ?
            """,
            (accepted["location_type"], accepted["location_ref"], accepted["item_id"]),
        )
        return accepted

    def _definition_row(self, definition_id: str):
        if type(definition_id) is not str:
            return None
        return self._conn.execute(
            """
            SELECT definition_id, name, definition_type, creator_ref, is_fungible,
                   definition_state, active_count, max_supply, forge_ref, may_mint
            FROM live_item_definition
            WHERE definition_id = ?
            """,
            (definition_id,),
        ).fetchone()

    def _count_definition(self, row, count: int) -> dict[str, object]:
        """Accept the next active count. A supply cap refusal writes nothing."""
        return check_definition(
            definition_id=row[0],
            name=row[1],
            definition_type=row[2],
            creator_ref=row[3],
            is_fungible=bool(row[4]),
            definition_state=row[5],
            active_count=count,
            max_supply=row[7],
            forge_ref=row[8],
        )

    def _instance_row(self, item_id: str) -> dict[str, str]:
        if type(item_id) is not str:
            raise LiveInventoryError("missing")
        row = self._conn.execute(
            """
            SELECT definition_id, owner_subject_id, lifecycle
            FROM live_item_instance
            WHERE item_id = ?
            """,
            (item_id,),
        ).fetchone()
        if row is None:
            raise LiveInventoryError("missing")
        return {
            "definition_id": row[0],
            "owner_subject_id": row[1],
            "lifecycle": row[2],
        }
