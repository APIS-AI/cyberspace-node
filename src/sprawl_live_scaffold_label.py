"""Store one live scaffold label after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A label is written only after check_scaffold_label accepts it.
This module does not copy those rules.
The check returns kind scaffold_label, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the scaffold conditioning row.
The table is live_scaffold_label.
This is not live_scaffold_conditioning.
This store does not call that store.
This store does not call the stage store.
The conditioning row is not replaced.
A checkpoint name and a latent size may be written down as labels.
They are not the scaffold contract.
The scaffold id stays when the name changes.
scaffold_id stays on the row and is the key.
A missing scaffold_id is history_rewrite.
An empty scaffold_id is history_rewrite.
A string subclass of that scaffold_id is history_rewrite.
checkpoint stays on the row and is the key.
It may be null.
A missing checkpoint is history_rewrite.
An empty checkpoint is history_rewrite.
A checkpoint whose type is not str, and is not null, is history_rewrite.
A string subclass of that checkpoint is history_rewrite.
Null compares with IS.
The same null checkpoint does not write again.
A named checkpoint is another row.
latent_width and latent_height stay on the row and are the key.
Each may be null.
A missing one of those is history_rewrite.
A value whose type is not int, and is not null, is history_rewrite.
A bool is not an int.
A value that is not positive is history_rewrite.
One side null and the other set is history_rewrite.
Both null is one row.
Both positive ints are another row.
Null compares with IS.
other_scaffold_id stays on the row and is the key.
It may be null.
A missing other_scaffold_id is history_rewrite.
An empty other_scaffold_id is history_rewrite.
An other_scaffold_id whose type is not str, and is not null, is history_rewrite.
A string subclass of that other_scaffold_id is history_rewrite.
A named other_scaffold_id that is not scaffold_id is history_rewrite.
Null compares with IS.
contract_name, contract_latent, changes_scaffold, measured, and runs stay on the row as false and are not the key.
A true one of those is history_rewrite.
A missing one still records as false.
Those five flags are not the key.
A different one of those for the same six is history_rewrite.
Uniqueness is node_id, scaffold_id, checkpoint, latent_width, latent_height, and other_scaffold_id.
The same six do not write again.
The check does not run the model.
This store does not run the model.
A missing kind still records as scaffold_label.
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
It does not run the model.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_scaffold_label import ObservationError, check_scaffold_label

_TABLE = "live_scaffold_label"
_KIND = "scaffold_label"
_FALSE = (
    "contract_name",
    "contract_latent",
    "changes_scaffold",
    "measured",
    "runs",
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
CREATE TABLE IF NOT EXISTS live_scaffold_label (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    scaffold_id TEXT NOT NULL,
    checkpoint TEXT,
    latent_width INTEGER,
    latent_height INTEGER,
    other_scaffold_id TEXT,
    contract_name INTEGER NOT NULL,
    contract_latent INTEGER NOT NULL,
    changes_scaffold INTEGER NOT NULL,
    measured INTEGER NOT NULL,
    runs INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_scaffold_label (
    kind,
    node_id,
    scaffold_id,
    checkpoint,
    latent_width,
    latent_height,
    other_scaffold_id,
    contract_name,
    contract_latent,
    changes_scaffold,
    measured,
    runs,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    scaffold_id,
    checkpoint,
    latent_width,
    latent_height,
    other_scaffold_id,
    contract_name,
    contract_latent,
    changes_scaffold,
    measured,
    runs,
    accepted,
    readable
FROM live_scaffold_label
WHERE node_id = ?
  AND scaffold_id = ?
  AND checkpoint IS ?
  AND latent_width IS ?
  AND latent_height IS ?
  AND other_scaffold_id IS ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_scaffold_label table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_scaffold_label_no_update",
        """
        CREATE TRIGGER live_scaffold_label_no_update
        BEFORE UPDATE ON live_scaffold_label
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_scaffold_label_no_delete",
        """
        CREATE TRIGGER live_scaffold_label_no_delete
        BEFORE DELETE ON live_scaffold_label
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


def _nullable_text(accepted: dict[str, object], field: str) -> str | None:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if value is None:
        return None
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _side(accepted: dict[str, object], field: str) -> int | None:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if value is None:
        return None
    if type(value) is not int or value <= 0:
        raise ObservationError("history_rewrite")
    return value


def _label_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    scaffold_id = _plain(accepted, "scaffold_id")
    checkpoint = _nullable_text(accepted, "checkpoint")
    width = _side(accepted, "latent_width")
    height = _side(accepted, "latent_height")
    if (width is None) != (height is None):
        raise ObservationError("history_rewrite")
    other = _nullable_text(accepted, "other_scaffold_id")
    if other is not None and other != scaffold_id:
        raise ObservationError("history_rewrite")
    flags = tuple(_false_bit(accepted, field) for field in _FALSE)
    return (
        kind,
        node_id,
        scaffold_id,
        checkpoint,
        width,
        height,
        other,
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
    return conn.execute(_READ, key[1:7]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_scaffold_label(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    scaffold_id: object,
    checkpoint: object = None,
    latent_width: object = None,
    latent_height: object = None,
    other_scaffold_id: object = None,
    contract_name: object = False,
    contract_latent: object = False,
    changes_scaffold: object = False,
    measured: object = False,
    runs: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted label. The same six do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_scaffold_label(
        node_id=node_id,
        scaffold_id=scaffold_id,
        checkpoint=checkpoint,
        latent_width=latent_width,
        latent_height=latent_height,
        other_scaffold_id=other_scaffold_id,
        contract_name=contract_name,
        contract_latent=contract_latent,
        changes_scaffold=changes_scaffold,
        measured=measured,
        runs=runs,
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
    key = _label_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
