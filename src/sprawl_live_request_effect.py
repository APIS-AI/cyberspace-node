"""Store one live request effect after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An effect is written only after check_request_effect accepts it.
This module does not copy those rules.
The row records the request id, the kind, the request state, the effect,
and the membership outcome.
Pending, accepted, declined, expired, and revoked each keep their own row.
A different effect on that same request and state keeps its own row.
The same request id, state, and effect do not write again.
A different outcome on that same row is history_rewrite and leaves the row.
The row does not record a role. Assigning one is history_rewrite.
The input membership state and the toggle names stay off the row.
A missing request id is id_missing and writes nothing.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana and does not route SOL.
It does not write a membership row.
"""

from __future__ import annotations

import sqlite3

from sprawl_request_effect import (
    EFFECTS,
    MEMBERSHIP_STATES,
    REQUEST_KIND,
    REQUEST_STATES,
    RequestEffectError,
    check_request_effect,
)

_TABLE = "live_request_effect"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_request_effect (
    request_id TEXT NOT NULL,
    request_kind TEXT NOT NULL,
    request_state TEXT NOT NULL,
    effect TEXT NOT NULL,
    membership_state_after TEXT NOT NULL,
    pending_grant INTEGER NOT NULL,
    active INTEGER NOT NULL,
    durable INTEGER NOT NULL,
    whitelist_removed INTEGER NOT NULL,
    pending_whitelist_after INTEGER NOT NULL,
    ongoing INTEGER NOT NULL,
    PRIMARY KEY (request_id, request_state, effect)
)
"""

_INSERT = """
INSERT INTO live_request_effect (
    request_id, request_kind, request_state, effect, membership_state_after,
    pending_grant, active, durable, whitelist_removed, pending_whitelist_after,
    ongoing
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT request_id, request_kind, request_state, effect, membership_state_after,
       pending_grant, active, durable, whitelist_removed, pending_whitelist_after,
       ongoing
FROM live_request_effect
WHERE request_id = ? AND request_state = ? AND effect = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_request_effect table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_request_effect_no_update",
        """
        CREATE TRIGGER live_request_effect_no_update
        BEFORE UPDATE ON live_request_effect
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_request_effect_no_delete",
        """
        CREATE TRIGGER live_request_effect_no_delete
        BEFORE DELETE ON live_request_effect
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
    if type(value) is str and value != "":
        return value
    return None


def _bit(value: bool) -> int:
    return 1 if value else 0


def _fetch(
    conn: sqlite3.Connection,
    request_id: str,
    request_state: str,
    effect: str,
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (request_id, request_state, effect)).fetchone()


def _same(
    row: tuple[object, ...],
    request_id: str,
    request_kind: str,
    request_state: str,
    effect: str,
    membership_state_after: str,
    pending_grant: int,
    active: int,
    durable: int,
    whitelist_removed: int,
    pending_whitelist_after: int,
    ongoing: int,
) -> bool:
    return (
        row[0] == request_id
        and row[1] == request_kind
        and row[2] == request_state
        and row[3] == effect
        and row[4] == membership_state_after
        and row[5] == pending_grant
        and row[6] == active
        and row[7] == durable
        and row[8] == whitelist_removed
        and row[9] == pending_whitelist_after
        and row[10] == ongoing
    )


def store_request_effect(
    conn: sqlite3.Connection,
    *,
    request_id: object = None,
    request_kind: object = None,
    request_state: object = None,
    membership_state: object = None,
    effect: object = None,
    leave_invited: object = False,
    pending_whitelist: object = False,
    durable_from_pending: object = False,
    assign_role: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one effect. The same request id, state, and effect do not write again."""
    accepted = check_request_effect(
        request_kind=request_kind,  # type: ignore[arg-type]
        request_state=request_state,  # type: ignore[arg-type]
        membership_state=membership_state,  # type: ignore[arg-type]
        effect=effect,  # type: ignore[arg-type]
        leave_invited=leave_invited,  # type: ignore[arg-type]
        pending_whitelist=pending_whitelist,  # type: ignore[arg-type]
        durable_from_pending=durable_from_pending,  # type: ignore[arg-type]
        assign_role=assign_role,  # type: ignore[arg-type]
        holds_sol=holds_sol,  # type: ignore[arg-type]
        writes_balance=writes_balance,  # type: ignore[arg-type]
        routes_sol=routes_sol,  # type: ignore[arg-type]
    )
    observed_id = _text(request_id)
    if observed_id is None:
        raise RequestEffectError("id_missing")
    observed_kind = request_kind if request_kind == REQUEST_KIND else None
    observed_state = request_state if type(request_state) is str else None
    observed_effect = effect if type(effect) is str else None
    after = accepted.get("membership_state_after")
    pending_grant = accepted.get("pending_grant")
    active = accepted.get("active")
    durable = accepted.get("durable")
    whitelist_removed = accepted.get("whitelist_removed")
    pending_whitelist_after = accepted.get("pending_whitelist_after")
    ongoing = accepted.get("ongoing")
    role_assigned = accepted.get("role_assigned")
    if (
        observed_kind is None
        or observed_state not in REQUEST_STATES
        or observed_effect not in EFFECTS
        or accepted.get("kind") != "request_effect"
        or type(after) is not str
        or after not in MEMBERSHIP_STATES
        or type(pending_grant) is not bool
        or type(active) is not bool
        or type(durable) is not bool
        or type(whitelist_removed) is not bool
        or type(pending_whitelist_after) is not bool
        or type(ongoing) is not bool
        or type(role_assigned) is not bool
        or type(accepted.get("stored")) is not bool
        or type(accepted.get("holds_sol")) is not bool
        or type(accepted.get("writes_balance")) is not bool
        or type(accepted.get("routes_sol")) is not bool
    ):
        return accepted
    if (
        accepted["stored"] is not False
        or accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
        or role_assigned is not False
    ):
        raise RequestEffectError("history_rewrite")
    stored_pending = _bit(pending_grant)
    stored_active = _bit(active)
    stored_durable = _bit(durable)
    stored_removed = _bit(whitelist_removed)
    stored_whitelist = _bit(pending_whitelist_after)
    stored_ongoing = _bit(ongoing)
    stored = _fetch(conn, observed_id, observed_state, observed_effect)
    if stored is not None:
        if _same(
            stored,
            observed_id,
            observed_kind,
            observed_state,
            observed_effect,
            after,
            stored_pending,
            stored_active,
            stored_durable,
            stored_removed,
            stored_whitelist,
            stored_ongoing,
        ):
            return accepted
        raise RequestEffectError("history_rewrite")
    ensure_schema(conn)
    conn.execute(
        _INSERT,
        (
            observed_id,
            observed_kind,
            observed_state,
            observed_effect,
            after,
            stored_pending,
            stored_active,
            stored_durable,
            stored_removed,
            stored_whitelist,
            stored_ongoing,
        ),
    )
    return accepted
