"""Store one live scaffold conditioning after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A conditioning is written only after check_scaffold_conditioning accepts it.
This module does not copy those rules.
The check returns kind scaffold_conditioning, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the scaffold stage row.
The table is live_scaffold_conditioning.
This is not live_scaffold_stage.
This store does not call that store.
This store does not call the cache store.
The stage row is not replaced.
A room message stays speech.
It does not enter the model.
participant_id and message_id stay on the row and are the key.
A missing one of those is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
pose_name stays on the row and is the key.
It may be null.
A missing pose_name is history_rewrite.
An empty pose name is history_rewrite.
A pose name whose type is not str, and is not null, is history_rewrite.
A string subclass of that pose name is history_rewrite.
Null compares with IS, the same way a null ttl compares.
The same null pose does not write again.
A named pose is another row.
speech stays on the row as true and is not the key.
A missing speech still records as true.
False speech, or a speech that is not a bool, is history_rewrite.
conditions, carries_text, writes_kv, requires_encoder, and encodes stay on the row as false and are not the key.
A true one of those is history_rewrite.
A missing one still records as false.
A codebook and a decay stay off the row.
A planted one of those is history_rewrite.
A null one of those still records the row and stays off it.
Those five flags are not the key.
A different one of those for the same four is history_rewrite.
Uniqueness is node_id, participant_id, message_id, and pose_name.
The same four do not write again.
The check does not encode.
This store does not encode.
A missing kind still records as scaffold_conditioning.
A kind that is not that plain string is history_rewrite.
A string subclass of that kind is history_rewrite.
A stored bit whose type is not bool returns the result without a write.
stored true is history_rewrite.
A false closed flag still records the row and stays off it.
A true stores flag is history_rewrite.
A false stores flag still records the row and stays off it.
A non-bool joins that the check accepts still records, and joins stays false on the return.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not join.
It does not encode.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_scaffold_conditioning import (
    ObservationError,
    check_scaffold_conditioning,
)

_TABLE = "live_scaffold_conditioning"
_KIND = "scaffold_conditioning"
_FALSE = (
    "conditions",
    "carries_text",
    "writes_kv",
    "requires_encoder",
    "encodes",
)
_OFF_CARD = (
    "codebook",
    "decay",
)
_OFF = (
    "joins",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "stored",
    "stores",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
    "closed",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_scaffold_conditioning (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    participant_id TEXT NOT NULL,
    message_id TEXT NOT NULL,
    pose_name TEXT,
    speech INTEGER NOT NULL,
    conditions INTEGER NOT NULL,
    carries_text INTEGER NOT NULL,
    writes_kv INTEGER NOT NULL,
    requires_encoder INTEGER NOT NULL,
    encodes INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_scaffold_conditioning (
    kind,
    node_id,
    participant_id,
    message_id,
    pose_name,
    speech,
    conditions,
    carries_text,
    writes_kv,
    requires_encoder,
    encodes,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    participant_id,
    message_id,
    pose_name,
    speech,
    conditions,
    carries_text,
    writes_kv,
    requires_encoder,
    encodes,
    accepted,
    readable
FROM live_scaffold_conditioning
WHERE node_id = ?
  AND participant_id = ?
  AND message_id = ?
  AND pose_name IS ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_scaffold_conditioning table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_scaffold_conditioning_no_update",
        """
        CREATE TRIGGER live_scaffold_conditioning_no_update
        BEFORE UPDATE ON live_scaffold_conditioning
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_scaffold_conditioning_no_delete",
        """
        CREATE TRIGGER live_scaffold_conditioning_no_delete
        BEFORE DELETE ON live_scaffold_conditioning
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


def _no_balance(accepted: dict[str, object]) -> None:
    for name in _OFF:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _off_card(accepted: dict[str, object]) -> None:
    for name in _OFF_CARD:
        if name in accepted and accepted[name] is not None:
            raise ObservationError("history_rewrite")


def _row_kind(accepted: dict[str, object]) -> str:
    if "kind" not in accepted:
        return _KIND
    value = accepted["kind"]
    if type(value) is not str or value != _KIND:
        raise ObservationError("history_rewrite")
    return _KIND


def _bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 1
    value = accepted[field]
    if type(value) is not bool or value is not True:
        raise ObservationError("history_rewrite")
    return 1


def _false_bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 0
    value = accepted[field]
    if type(value) is not bool or value is not False:
        raise ObservationError("history_rewrite")
    return 0


def _plain(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _pose(accepted: dict[str, object]) -> str | None:
    if "pose_name" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["pose_name"]
    if value is None:
        return None
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _conditioning_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    participant_id = _plain(accepted, "participant_id")
    message_id = _plain(accepted, "message_id")
    pose_name = _pose(accepted)
    speech = _bit(accepted, "speech")
    _off_card(accepted)
    flags = tuple(_false_bit(accepted, field) for field in _FALSE)
    return (
        kind,
        node_id,
        participant_id,
        message_id,
        pose_name,
        speech,
        *flags,
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:5]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_scaffold_conditioning(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    participant_id: object,
    message_id: object,
    pose_name: object = None,
    carries_text: object = False,
    writes_kv: object = False,
    codebook: object = None,
    decay: object = None,
    requires_encoder: object = False,
    encodes: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted conditioning. The same four do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_scaffold_conditioning(
        node_id=node_id,
        participant_id=participant_id,
        message_id=message_id,
        pose_name=pose_name,
        carries_text=carries_text,
        writes_kv=writes_kv,
        codebook=codebook,
        decay=decay,
        requires_encoder=requires_encoder,
        encodes=encodes,
        joins=joins,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _conditioning_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
