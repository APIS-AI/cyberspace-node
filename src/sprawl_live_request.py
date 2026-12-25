"""Store one live consent request after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A request is written only after check_request accepts it.
This module does not copy those rules.
The row records the request id, the kind, the sender, the recipient,
the subject kind, the subject ref, and the state.
Pending, accepted, declined, expired, and revoked each keep their own row.
The payload summary stays off the row.
The same request id and state do not write again.
A changed party on that same row is history_rewrite and leaves the row.
A payment, a power the role already granted, and an ordinary public act
write nothing.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana and does not route SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_request import RequestError, check_request

_TABLE = "live_request"
_STATES = frozenset({"pending", "accepted", "declined", "expired", "revoked"})
_SUBJECTS = frozenset({"group", "identity", "room", "plugin", "position", "stream"})

_CREATE = """
CREATE TABLE IF NOT EXISTS live_request (
    request_id TEXT NOT NULL,
    request_kind TEXT NOT NULL,
    sender_identity_id TEXT NOT NULL,
    recipient_identity_id TEXT NOT NULL,
    subject_kind TEXT NOT NULL,
    subject_ref TEXT NOT NULL,
    request_state TEXT NOT NULL,
    PRIMARY KEY (request_id, request_state)
)
"""

_INSERT = """
INSERT INTO live_request (
    request_id, request_kind, sender_identity_id, recipient_identity_id,
    subject_kind, subject_ref, request_state
) VALUES (?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT request_id, request_kind, sender_identity_id, recipient_identity_id,
       subject_kind, subject_ref, request_state
FROM live_request
WHERE request_id = ? AND request_state = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_request table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_request_no_update",
        """
        CREATE TRIGGER live_request_no_update
        BEFORE UPDATE ON live_request
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_request_no_delete",
        """
        CREATE TRIGGER live_request_no_delete
        BEFORE DELETE ON live_request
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


def _fetch(
    conn: sqlite3.Connection,
    request_id: str,
    request_state: str,
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (request_id, request_state)).fetchone()


def _same(
    row: tuple[object, ...],
    request_id: str,
    request_kind: str,
    sender_identity_id: str,
    recipient_identity_id: str,
    subject_kind: str,
    subject_ref: str,
    request_state: str,
) -> bool:
    return (
        row[0] == request_id
        and row[1] == request_kind
        and row[2] == sender_identity_id
        and row[3] == recipient_identity_id
        and row[4] == subject_kind
        and row[5] == subject_ref
        and row[6] == request_state
    )


def store_request(
    conn: sqlite3.Connection,
    *,
    request_id: object = None,
    request_kind: object = None,
    sender_identity_id: object = None,
    recipient_identity_id: object = None,
    subject_kind: object = None,
    subject_ref: object = None,
    request_state: object = "pending",
    payload_summary: object = "",
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
    collects_fee: object = False,
    governance_already: object = False,
    ordinary_public: object = False,
) -> dict[str, object]:
    """Store one request. The same request id and state do not write again."""
    accepted = check_request(
        request_id=request_id,
        request_kind=request_kind,
        sender_identity_id=sender_identity_id,
        recipient_identity_id=recipient_identity_id,
        subject_kind=subject_kind,
        subject_ref=subject_ref,
        request_state=request_state,  # type: ignore[arg-type]
        payload_summary=payload_summary,  # type: ignore[arg-type]
        holds_sol=holds_sol,  # type: ignore[arg-type]
        writes_balance=writes_balance,  # type: ignore[arg-type]
        routes_sol=routes_sol,  # type: ignore[arg-type]
        collects_fee=collects_fee,  # type: ignore[arg-type]
        governance_already=governance_already,  # type: ignore[arg-type]
        ordinary_public=ordinary_public,  # type: ignore[arg-type]
    )
    observed_id = _text(accepted["request_id"])
    observed_kind = _text(accepted["request_kind"])
    observed_sender = _text(accepted["sender_identity_id"])
    observed_recipient = _text(accepted["recipient_identity_id"])
    observed_subject = _text(accepted["subject_kind"])
    observed_ref = _text(accepted["subject_ref"])
    observed_state = _text(accepted["request_state"])
    if (
        observed_id is None
        or observed_kind is None
        or observed_kind == "payment"
        or observed_sender is None
        or observed_recipient is None
        or observed_subject not in _SUBJECTS
        or observed_ref is None
        or observed_state not in _STATES
        or type(accepted["stored"]) is not bool
        or type(accepted["holds_sol"]) is not bool
        or type(accepted["writes_balance"]) is not bool
        or type(accepted["routes_sol"]) is not bool
        or type(accepted["collects_fee"]) is not bool
    ):
        return accepted
    if (
        accepted["stored"] is not False
        or accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
        or accepted["collects_fee"] is not False
    ):
        raise RequestError("history_rewrite")
    stored = _fetch(conn, observed_id, observed_state)
    if stored is not None:
        if _same(
            stored,
            observed_id,
            observed_kind,
            observed_sender,
            observed_recipient,
            observed_subject,
            observed_ref,
            observed_state,
        ):
            return accepted
        raise RequestError("history_rewrite")
    ensure_schema(conn)
    conn.execute(
        _INSERT,
        (
            observed_id,
            observed_kind,
            observed_sender,
            observed_recipient,
            observed_subject,
            observed_ref,
            observed_state,
        ),
    )
    return accepted
