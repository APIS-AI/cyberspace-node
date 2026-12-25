"""Store one live request stream after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A stream is written only after check_request_stream accepts it.
This module does not copy those rules.
The row records the request id, the request state, and the outcome:
whether the stream is open, access is removed, the grant is one shot,
later events are blocked, the shot was authorized, and a plugin may create it.
Pending, accepted, declined, expired, and revoked each keep their own row.
An ongoing acceptance and a one-shot acceptance each keep their own row.
A revocation that still blocks later events and one that does not each
keep their own row.
The same request id and outcome do not write again.
A different plugin grant on that same row is history_rewrite and leaves the row.
The input toggle names stay off the row.
A missing request id is id_missing and writes nothing.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana and does not route SOL.
It does not open a stream.
"""

from __future__ import annotations

import sqlite3

from sprawl_request_stream import StreamError, check_request_stream

_TABLE = "live_request_stream"

_KEY = (
    "stream_open",
    "access_removed",
    "one_shot",
    "future_blocked",
    "authorized_once",
)
_FLAGS = _KEY + ("plugin_creates",)
_QUIET = (
    "stored",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "consent_bypassed",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_request_stream (
    request_id TEXT NOT NULL,
    request_state TEXT NOT NULL,
    stream_open INTEGER NOT NULL,
    access_removed INTEGER NOT NULL,
    one_shot INTEGER NOT NULL,
    future_blocked INTEGER NOT NULL,
    authorized_once INTEGER NOT NULL,
    plugin_creates INTEGER NOT NULL,
    PRIMARY KEY (
        request_id, request_state, stream_open, access_removed, one_shot,
        future_blocked, authorized_once
    )
)
"""

_INSERT = """
INSERT INTO live_request_stream (
    request_id, request_state, stream_open, access_removed, one_shot,
    future_blocked, authorized_once, plugin_creates
) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT request_id, request_state, stream_open, access_removed, one_shot,
       future_blocked, authorized_once, plugin_creates
FROM live_request_stream
WHERE request_id = ? AND request_state = ? AND stream_open = ?
  AND access_removed = ? AND one_shot = ? AND future_blocked = ?
  AND authorized_once = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_request_stream table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_request_stream_no_update",
        """
        CREATE TRIGGER live_request_stream_no_update
        BEFORE UPDATE ON live_request_stream
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_request_stream_no_delete",
        """
        CREATE TRIGGER live_request_stream_no_delete
        BEFORE DELETE ON live_request_stream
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


def _recordable(accepted: dict[str, object], request_state: object) -> bool:
    if accepted.get("kind") != "request_stream":
        return False
    state = accepted.get("request_state")
    if type(request_state) is not str or type(state) is not str or state != request_state:
        return False
    for name in _FLAGS + _QUIET:
        if type(accepted.get(name)) is not bool:
            return False
    return True


def _bits(accepted: dict[str, object]) -> tuple[int, int, int, int, int]:
    return (
        _bit(accepted["stream_open"]),  # type: ignore[arg-type]
        _bit(accepted["access_removed"]),  # type: ignore[arg-type]
        _bit(accepted["one_shot"]),  # type: ignore[arg-type]
        _bit(accepted["future_blocked"]),  # type: ignore[arg-type]
        _bit(accepted["authorized_once"]),  # type: ignore[arg-type]
    )


def _fetch(
    conn: sqlite3.Connection,
    request_id: str,
    request_state: str,
    bits: tuple[int, int, int, int, int],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(
        _READ,
        (request_id, request_state, bits[0], bits[1], bits[2], bits[3], bits[4]),
    ).fetchone()


def _same(
    row: tuple[object, ...],
    request_id: str,
    request_state: str,
    bits: tuple[int, int, int, int, int],
    plugin_creates: int,
) -> bool:
    return (
        row[0] == request_id
        and row[1] == request_state
        and row[2] == bits[0]
        and row[3] == bits[1]
        and row[4] == bits[2]
        and row[5] == bits[3]
        and row[6] == bits[4]
        and row[7] == plugin_creates
    )


def store_request_stream(
    conn: sqlite3.Connection,
    *,
    request_id: object = None,
    request_state: object = None,
    ongoing: object = False,
    stream_open: object = False,
    keep_open: object = False,
    new_request_accepted: object = False,
    plugin_bypass: object = False,
    fake_consent: object = False,
    dependency_access: object = False,
    hidden_channel: object = False,
    plugin_may_create: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one stream outcome. The same outcome does not write again."""
    accepted = check_request_stream(
        request_state=request_state,
        ongoing=ongoing,
        stream_open=stream_open,
        keep_open=keep_open,
        new_request_accepted=new_request_accepted,
        plugin_bypass=plugin_bypass,
        fake_consent=fake_consent,
        dependency_access=dependency_access,
        hidden_channel=hidden_channel,
        plugin_may_create=plugin_may_create,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    observed_id = _text(request_id)
    if observed_id is None:
        raise StreamError("id_missing")
    if not _recordable(accepted, request_state):
        return accepted
    if (
        accepted["stored"] is not False
        or accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
        or accepted["consent_bypassed"] is not False
    ):
        raise StreamError("history_rewrite")
    state = accepted["request_state"]
    bits = _bits(accepted)
    plugin_creates = _bit(accepted["plugin_creates"])  # type: ignore[arg-type]
    stored = _fetch(conn, observed_id, state, bits)  # type: ignore[arg-type]
    if stored is not None:
        if _same(stored, observed_id, state, bits, plugin_creates):  # type: ignore[arg-type]
            return accepted
        raise StreamError("history_rewrite")
    ensure_schema(conn)
    conn.execute(
        _INSERT,
        (
            observed_id,
            state,
            bits[0],
            bits[1],
            bits[2],
            bits[3],
            bits[4],
            plugin_creates,
        ),
    )
    return accepted
