"""Store one live authoring grant after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A grant is written only after check_authoring_grant accepts it.
This module does not copy those rules.
The row records the action, the field, the retire value, that geometry
did not change, and that a rent hold did not move.
Room topology uses room.create, room.edit, and room.delete.
Portal topology uses portal.create, portal.edit, and portal.delete.
Placing a portal end also needs room.edit in the room that receives it.
A title is not this row. The permission list stays off the row.
The same action, field, and retire value do not write again.
A different geometry or hold fact is history_rewrite and leaves the row.
An action that is not a str is not stored.
A field or a retire value that is not a str is not stored.
An action outside the authoring keys is not stored.
A flag that is not a bool is not stored.
A changed geometry, a moved hold, or a stored grant is history_rewrite
and writes nothing.
The table is append-only.
No lamport, balance, or fee column.
This module does not call Solana and does not route SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_authoring_grant import AuthoringError, check_authoring_grant

_TABLE = "live_authoring_grant"
_ACTIONS = frozenset(
    {
        "room.create",
        "room.edit",
        "room.delete",
        "portal.create",
        "portal.edit",
        "portal.delete",
        "portal.place",
    }
)
_FIELDS = frozenset({"move", "resize", "bounds", "chat_binding", "map_visibility"})
_RETIRE = frozenset({"archive", "complete"})

_CREATE = """
CREATE TABLE IF NOT EXISTS live_authoring_grant (
    action TEXT NOT NULL,
    field TEXT NOT NULL,
    retire TEXT NOT NULL,
    geometry_changed INTEGER NOT NULL,
    moves_hold INTEGER NOT NULL,
    PRIMARY KEY (action, field, retire)
)
"""

_INSERT = """
INSERT INTO live_authoring_grant (
    action, field, retire, geometry_changed, moves_hold
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT action, field, retire, geometry_changed, moves_hold
FROM live_authoring_grant
WHERE action = ? AND field = ? AND retire = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_authoring_grant table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_authoring_grant_no_update",
        """
        CREATE TRIGGER live_authoring_grant_no_update
        BEFORE UPDATE ON live_authoring_grant
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_authoring_grant_no_delete",
        """
        CREATE TRIGGER live_authoring_grant_no_delete
        BEFORE DELETE ON live_authoring_grant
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


def _blank(value: object) -> str | None:
    if value is None:
        return ""
    if type(value) is str:
        return value
    return None


def _fetch(
    conn: sqlite3.Connection,
    action: str,
    field: str,
    retire: str,
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (action, field, retire)).fetchone()


def _same(
    row: tuple[object, ...],
    action: str,
    field: str,
    retire: str,
) -> bool:
    return (
        row[0] == action
        and row[1] == field
        and row[2] == retire
        and row[3] == 0
        and row[4] == 0
    )


def store_authoring_grant(
    conn: sqlite3.Connection,
    *,
    action: object = None,
    permissions: object = None,
    field: object = None,
    retire: object = None,
    receiving_room_edit: object = False,
    only_possession: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
    moves_hold: object = False,
) -> dict[str, object]:
    """Store one grant. The same action, field, and retire value do not write again."""
    accepted = check_authoring_grant(
        action=action,  # type: ignore[arg-type]
        permissions=permissions,  # type: ignore[arg-type]
        field=field,  # type: ignore[arg-type]
        retire=retire,  # type: ignore[arg-type]
        receiving_room_edit=receiving_room_edit,  # type: ignore[arg-type]
        only_possession=only_possession,  # type: ignore[arg-type]
        holds_sol=holds_sol,  # type: ignore[arg-type]
        writes_balance=writes_balance,  # type: ignore[arg-type]
        routes_sol=routes_sol,  # type: ignore[arg-type]
        moves_hold=moves_hold,  # type: ignore[arg-type]
    )
    observed_action = _text(accepted["action"])
    observed_field = _blank(accepted["field"])
    observed_retire = _blank(accepted["retire"])
    geometry_changed = accepted["geometry_changed"]
    hold_moved = accepted["moves_hold"]
    if (
        observed_action not in _ACTIONS
        or observed_field is None
        or observed_retire is None
        or (observed_field != "" and observed_field not in _FIELDS)
        or (observed_retire != "" and observed_retire not in _RETIRE)
        or type(geometry_changed) is not bool
        or type(hold_moved) is not bool
        or type(accepted["stored"]) is not bool
        or type(accepted["holds_sol"]) is not bool
        or type(accepted["writes_balance"]) is not bool
        or type(accepted["routes_sol"]) is not bool
    ):
        return accepted
    if accepted["stored"] is not False:
        raise AuthoringError("history_rewrite")
    if geometry_changed is not False or hold_moved is not False:
        raise AuthoringError("history_rewrite")
    if (
        accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
    ):
        raise AuthoringError("history_rewrite")
    stored = _fetch(conn, observed_action, observed_field, observed_retire)
    if stored is not None:
        if _same(stored, observed_action, observed_field, observed_retire):
            return accepted
        raise AuthoringError("history_rewrite")
    ensure_schema(conn)
    conn.execute(
        _INSERT,
        (
            observed_action,
            observed_field,
            observed_retire,
            0,
            0,
        ),
    )
    return accepted
