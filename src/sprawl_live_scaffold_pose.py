"""Store one live scaffold pose after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A pose is written only after check_scaffold_pose accepts it.
This module does not copy those rules.
The check returns kind scaffold_pose, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the stream wire row.
The table is live_scaffold_pose.
This is not live_stream_wire.
This store does not call that store.
This store does not call the stored stream pull.
The positions wire is not replaced.
Chat prose stays on the HUD.
The prose text stays off the row.
prose_on_hud is true when the check returned prose.
True and false are both rows.
The text is not the key.
A different prose string for the same bit does not write again.
A rest pose is still and has no pose name.
A moving body is not at rest.
A named pose is not at rest.
Zero and 0.0 are both still.
still, rest, and scoped stay on the row and are not the key.
A different one of those for the same reading is history_rewrite.
still is true only when vx, vy, and vz are zero.
rest is true only when the body is still and pose_name is null.
scoped is true only when pose_name is set.
A named pose is nod, wave, lean, laugh, fold_arms, step_back, or gesture.
pose_name null has a null lifetime.
A lifetime without a name is history_rewrite.
A name without a lifetime is history_rewrite.
The three velocities and the lifetime are BLOB so an int and the same float
are different rows.
Uniqueness is node_id, participant_id, vx, vy, vz, pose_name, pose_lifetime,
and prose_on_hud.
The same eight do not write again.
reads_stored_pose, prose_into_model, prose_into_pose, and drives stay on the
row as false.
A true one is history_rewrite.
A missing one still records as false.
A missing kind still records as scaffold_pose.
A kind that is not that plain string is history_rewrite.
A string subclass of that kind is history_rewrite.
A stored bit whose type is not bool returns the result without a write.
stored true is history_rewrite.
A false closed flag still records the row and stays off it.
A non-bool joins that the check accepts still records, and joins stays false
on the return.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not join.
It does not drive the skeleton.
It does not store the prose.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import math
import sqlite3
import struct

from sprawl_scaffold_pose import ObservationError, check_scaffold_pose

_TABLE = "live_scaffold_pose"
_KIND = "scaffold_pose"
_POSES = frozenset(
    {"nod", "wave", "lean", "laugh", "fold_arms", "step_back", "gesture"}
)
_VELOCITY = ("vx", "vy", "vz")
_FIXED = (
    "reads_stored_pose",
    "prose_into_model",
    "prose_into_pose",
    "drives",
)
_OFF = (
    "joins",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "stored",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
    "closed",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_scaffold_pose (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    participant_id TEXT NOT NULL,
    vx BLOB NOT NULL,
    vy BLOB NOT NULL,
    vz BLOB NOT NULL,
    pose_name TEXT,
    pose_lifetime BLOB,
    prose_on_hud INTEGER NOT NULL,
    still INTEGER NOT NULL,
    rest INTEGER NOT NULL,
    scoped INTEGER NOT NULL,
    reads_stored_pose INTEGER NOT NULL,
    prose_into_model INTEGER NOT NULL,
    prose_into_pose INTEGER NOT NULL,
    drives INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_scaffold_pose (
    kind,
    node_id,
    participant_id,
    vx,
    vy,
    vz,
    pose_name,
    pose_lifetime,
    prose_on_hud,
    still,
    rest,
    scoped,
    reads_stored_pose,
    prose_into_model,
    prose_into_pose,
    drives,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    participant_id,
    vx,
    vy,
    vz,
    pose_name,
    pose_lifetime,
    prose_on_hud,
    still,
    rest,
    scoped,
    reads_stored_pose,
    prose_into_model,
    prose_into_pose,
    drives,
    accepted,
    readable
FROM live_scaffold_pose
WHERE node_id = ?
  AND participant_id = ?
  AND vx IS ?
  AND vy IS ?
  AND vz IS ?
  AND pose_name IS ?
  AND pose_lifetime IS ?
  AND prose_on_hud = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_scaffold_pose table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_scaffold_pose_no_update",
        """
        CREATE TRIGGER live_scaffold_pose_no_update
        BEFORE UPDATE ON live_scaffold_pose
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_scaffold_pose_no_delete",
        """
        CREATE TRIGGER live_scaffold_pose_no_delete
        BEFORE DELETE ON live_scaffold_pose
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


def _pack(value: object) -> bytes:
    if type(value) is int:
        return b"i" + str(value).encode("ascii")
    if type(value) is float and math.isfinite(value):
        return b"f" + struct.pack(">d", value)
    raise ObservationError("history_rewrite")


def _velocities(accepted: dict[str, object]) -> tuple[tuple[bytes, bytes, bytes], list[object]]:
    packed: list[bytes] = []
    raw: list[object] = []
    for name in _VELOCITY:
        if name not in accepted:
            raise ObservationError("history_rewrite")
        value = accepted[name]
        raw.append(value)
        packed.append(_pack(value))
    return (packed[0], packed[1], packed[2]), raw


def _pose_name(accepted: dict[str, object]) -> str | None:
    if "pose_name" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["pose_name"]
    if value is None:
        return None
    if type(value) is not str or value not in _POSES:
        raise ObservationError("history_rewrite")
    return value


def _lifetime(accepted: dict[str, object], name: str | None) -> bytes | None:
    if "pose_lifetime" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["pose_lifetime"]
    if name is None:
        if value is not None:
            raise ObservationError("history_rewrite")
        return None
    if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
        raise ObservationError("history_rewrite")
    return _pack(value)


def _prose(accepted: dict[str, object]) -> str | None:
    if "prose" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["prose"]
    if value is None:
        return None
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _pose_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    participant_id = _plain(accepted, "participant_id")
    packed, raw = _velocities(accepted)
    name = _pose_name(accepted)
    lifetime = _lifetime(accepted, name)
    prose = _prose(accepted)
    if "still" not in accepted or type(accepted["still"]) is not bool:
        raise ObservationError("history_rewrite")
    still = raw[0] == 0 and raw[1] == 0 and raw[2] == 0
    if accepted["still"] is not still:
        raise ObservationError("history_rewrite")
    if "rest" not in accepted or type(accepted["rest"]) is not bool:
        raise ObservationError("history_rewrite")
    rest = still and name is None
    if accepted["rest"] is not rest:
        raise ObservationError("history_rewrite")
    if "scoped" not in accepted or type(accepted["scoped"]) is not bool:
        raise ObservationError("history_rewrite")
    scoped = name is not None
    if accepted["scoped"] is not scoped:
        raise ObservationError("history_rewrite")
    if "prose_on_hud" not in accepted or type(accepted["prose_on_hud"]) is not bool:
        raise ObservationError("history_rewrite")
    on_hud = prose is not None
    if accepted["prose_on_hud"] is not on_hud:
        raise ObservationError("history_rewrite")
    fixed = tuple(_false_bit(accepted, field) for field in _FIXED)
    return (
        kind,
        node_id,
        participant_id,
        *packed,
        name,
        lifetime,
        1 if on_hud else 0,
        1 if still else 0,
        1 if rest else 0,
        1 if scoped else 0,
        *fixed,
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(
        _READ,
        (key[1], key[2], key[3], key[4], key[5], key[6], key[7], key[8]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_scaffold_pose(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    participant_id: object,
    vx: object,
    vy: object,
    vz: object,
    prose: object = None,
    pose_name: object = None,
    pose_lifetime: object = None,
    scoped: object = False,
    reads_stored_pose: object = False,
    prose_into_model: object = False,
    prose_into_pose: object = False,
    drives: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted pose. The same eight do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_scaffold_pose(
        node_id=node_id,
        participant_id=participant_id,
        vx=vx,
        vy=vy,
        vz=vz,
        prose=prose,
        pose_name=pose_name,
        pose_lifetime=pose_lifetime,
        scoped=scoped,
        reads_stored_pose=reads_stored_pose,
        prose_into_model=prose_into_model,
        prose_into_pose=prose_into_pose,
        drives=drives,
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
    key = _pose_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
