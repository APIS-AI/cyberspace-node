"""Store one live scaffold profile after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A profile is written only after check_scaffold_profile accepts it.
This module does not copy those rules.
The check returns kind scaffold_profile, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the scaffold frame row.
The table is live_scaffold_profile.
This is not live_scaffold_frame.
This store does not call that store.
This store does not call the handoff store.
The frame row is not replaced.
The scaffold stays on.
scaffold_on stays on the row as true and is not the key.
A false scaffold_on is history_rewrite.
A missing scaffold_on still records as true.
Paint is optional.
paint_required stays on the row as false and is not the key.
A true paint_required is history_rewrite.
A missing paint_required still records as false.
A machine with no GPU still shows the room.
One GPU may present the paint.
Two cards are not required.
requires_two stays on the row as false and is not the key.
A true requires_two is history_rewrite.
A missing requires_two still records as false.
gpu_count is an integer at least zero.
Zero and a larger count are different rows.
presented is scaffold or neural.
When gpu_count is zero, presented is scaffold.
A neural presentation with no GPU is history_rewrite.
A VRAM figure, a frame rate, and a swap time are unmeasured.
unmeasured stays on the row as true and is not the key.
A false unmeasured is history_rewrite.
A missing unmeasured still records as true.
A true contract for one of those figures is history_rewrite.
A false contract stays off the row.
The renderer sits beside the client.
installed, beside_client, and measured stay on the row as true.
A false one of those is history_rewrite.
A missing one still records as true.
A sandbox home stays on the row as false.
A true in_sandbox is history_rewrite.
A missing in_sandbox still records as false.
A crash, a timeout, a VRAM ceiling, a heavy shard, or a missing shard
presents the scaffold.
evicted is null, crash, timeout, vram, heavy, or missing.
When evicted is set, presented is scaffold.
A neural presentation after an eviction is history_rewrite.
Painting stays on the row as false.
A true paints is history_rewrite.
A missing paints still records as false.
scaffold_on, paint_required, requires_two, unmeasured, installed,
beside_client, in_sandbox, measured, and paints are not the key.
A different one of those for the same five is history_rewrite.
Uniqueness is node_id, viewer_id, gpu_count, presented, and evicted.
The same five do not write again.
A missing kind still records as scaffold_profile.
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
It does not paint.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_scaffold_profile import ObservationError, check_scaffold_profile

_TABLE = "live_scaffold_profile"
_KIND = "scaffold_profile"
_EVICTIONS = frozenset({"crash", "timeout", "vram", "heavy", "missing"})
_PRESENTED = frozenset({"scaffold", "neural"})
_TRUE = (
    "scaffold_on",
    "unmeasured",
    "installed",
    "beside_client",
    "measured",
)
_FALSE = (
    "paint_required",
    "requires_two",
    "in_sandbox",
    "paints",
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
    "contract_vram",
    "contract_fps",
    "contract_swap",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_scaffold_profile (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    viewer_id TEXT NOT NULL,
    gpu_count INTEGER NOT NULL,
    presented TEXT NOT NULL,
    evicted TEXT,
    scaffold_on INTEGER NOT NULL,
    paint_required INTEGER NOT NULL,
    requires_two INTEGER NOT NULL,
    unmeasured INTEGER NOT NULL,
    installed INTEGER NOT NULL,
    beside_client INTEGER NOT NULL,
    in_sandbox INTEGER NOT NULL,
    measured INTEGER NOT NULL,
    paints INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_scaffold_profile (
    kind,
    node_id,
    viewer_id,
    gpu_count,
    presented,
    evicted,
    scaffold_on,
    paint_required,
    requires_two,
    unmeasured,
    installed,
    beside_client,
    in_sandbox,
    measured,
    paints,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    viewer_id,
    gpu_count,
    presented,
    evicted,
    scaffold_on,
    paint_required,
    requires_two,
    unmeasured,
    installed,
    beside_client,
    in_sandbox,
    measured,
    paints,
    accepted,
    readable
FROM live_scaffold_profile
WHERE node_id = ?
  AND viewer_id = ?
  AND gpu_count = ?
  AND presented = ?
  AND evicted IS ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_scaffold_profile table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_scaffold_profile_no_update",
        """
        CREATE TRIGGER live_scaffold_profile_no_update
        BEFORE UPDATE ON live_scaffold_profile
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_scaffold_profile_no_delete",
        """
        CREATE TRIGGER live_scaffold_profile_no_delete
        BEFORE DELETE ON live_scaffold_profile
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


def _gpu(accepted: dict[str, object]) -> int:
    if "gpu_count" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["gpu_count"]
    if type(value) is not int or value < 0:
        raise ObservationError("history_rewrite")
    return value


def _presented(accepted: dict[str, object]) -> str:
    if "presented" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["presented"]
    if type(value) is not str or value not in _PRESENTED:
        raise ObservationError("history_rewrite")
    return value


def _evicted(accepted: dict[str, object]) -> str | None:
    if "evicted" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["evicted"]
    if value is None:
        return None
    if type(value) is not str or value not in _EVICTIONS:
        raise ObservationError("history_rewrite")
    return value


def _profile_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    viewer_id = _plain(accepted, "viewer_id")
    gpu_count = _gpu(accepted)
    presented = _presented(accepted)
    evicted = _evicted(accepted)
    if gpu_count == 0 and presented != "scaffold":
        raise ObservationError("history_rewrite")
    if evicted is not None and presented != "scaffold":
        raise ObservationError("history_rewrite")
    on = tuple(_bit(accepted, field) for field in _TRUE)
    off = tuple(_false_bit(accepted, field) for field in _FALSE)
    return (
        kind,
        node_id,
        viewer_id,
        gpu_count,
        presented,
        evicted,
        on[0],
        off[0],
        off[1],
        on[1],
        on[2],
        on[3],
        off[2],
        on[4],
        off[3],
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:6]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_scaffold_profile(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    viewer_id: object,
    gpu_count: object,
    presented: object,
    installed: object,
    beside_client: object,
    measured: object,
    scaffold_on: object = True,
    paint_required: object = False,
    requires_two: object = False,
    contract_vram: object = False,
    contract_fps: object = False,
    contract_swap: object = False,
    in_sandbox: object = False,
    evicted: object = None,
    paints: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted profile. The same five do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_scaffold_profile(
        node_id=node_id,
        viewer_id=viewer_id,
        gpu_count=gpu_count,
        presented=presented,
        installed=installed,
        beside_client=beside_client,
        measured=measured,
        scaffold_on=scaffold_on,
        paint_required=paint_required,
        requires_two=requires_two,
        contract_vram=contract_vram,
        contract_fps=contract_fps,
        contract_swap=contract_swap,
        in_sandbox=in_sandbox,
        evicted=evicted,
        paints=paints,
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
    key = _profile_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
