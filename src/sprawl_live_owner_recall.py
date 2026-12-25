"""Store one live owner recall after check_owner_recall accepts it."""

from __future__ import annotations

import sqlite3

from sprawl_owner_recall import OwnerRecallError, check_owner_recall

_NAMED_BLOCKERS = frozenset({"custody", "escrow", "lease", "wrap", "quarantine"})

_CREATE = """
CREATE TABLE IF NOT EXISTS live_owner_recall (
    asset_ref TEXT PRIMARY KEY,
    owner_subject_id TEXT NOT NULL,
    possessor_subject_id TEXT NOT NULL,
    location_ref TEXT NOT NULL,
    blocker_kind TEXT NOT NULL,
    blocker_id TEXT NOT NULL,
    block_ends_at TEXT,
    recall_blocked INTEGER NOT NULL
)
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.execute(_CREATE)


def _recall_flag(value: object) -> int:
    if value is True:
        return 1
    return 0


def _read_row(
    conn: sqlite3.Connection, asset_ref: str
) -> tuple[object, ...] | None:
    exists = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_owner_recall'
        """
    ).fetchone()
    if exists is None:
        return None
    return conn.execute(
        """
        SELECT owner_subject_id, possessor_subject_id, location_ref,
               blocker_kind, blocker_id, block_ends_at, recall_blocked
        FROM live_owner_recall
        WHERE asset_ref = ?
        """,
        (asset_ref,),
    ).fetchone()


def _predict(
    *,
    owner_subject_id: str,
    possessor_subject_id: str,
    owner_location_ref: str,
    blocker_kind: str,
    blocker_id: str,
    block_ends_at: object,
) -> dict[str, object] | None:
    if blocker_kind == "":
        return {
            "possessor_subject_id": owner_subject_id,
            "location_ref": owner_location_ref,
            "blocker_kind": "",
            "blocker_id": "",
            "block_ends_at": None,
            "recall_blocked": False,
        }
    if (
        blocker_kind in _NAMED_BLOCKERS
        and type(blocker_id) is str
        and blocker_id != ""
    ):
        return {
            "possessor_subject_id": possessor_subject_id,
            "location_ref": "",
            "blocker_kind": blocker_kind,
            "blocker_id": blocker_id,
            "block_ends_at": block_ends_at,
            "recall_blocked": True,
        }
    return None


def _is_repeat(row: tuple[object, ...], predicted: dict[str, object]) -> bool:
    if row[1] != predicted["possessor_subject_id"]:
        return False
    if row[2] != predicted["location_ref"]:
        return False
    if row[3] != predicted["blocker_kind"]:
        return False
    if row[4] != predicted["blocker_id"]:
        return False
    if row[5] != predicted["block_ends_at"]:
        return False
    blocked = predicted["recall_blocked"]
    if blocked is True:
        return row[6] == 1
    if blocked is False:
        return row[6] == 0
    return False


def _accepted_values(
    accepted: dict[str, object],
) -> tuple[object, object, object, object, object, int]:
    return (
        accepted["possessor_subject_id"],
        accepted["location_ref"],
        accepted["blocker_kind"],
        accepted["blocker_id"],
        accepted["block_ends_at"],
        _recall_flag(accepted["recall_blocked"]),
    )


def store_recall(
    conn: sqlite3.Connection,
    *,
    asset_ref: str,
    owner_subject_id: str,
    possessor_subject_id: str,
    owner_location_ref: str,
    blocker_kind: str,
    blocker_id: str,
    block_ends_at: object,
    owner_changed: bool = False,
    item_deleted: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
) -> dict[str, object]:
    row = _read_row(conn, asset_ref)
    if row is not None:
        stored_owner = row[0]
        if owner_subject_id != stored_owner:
            raise OwnerRecallError("owner_mismatch")
        predicted = _predict(
            owner_subject_id=owner_subject_id,
            possessor_subject_id=possessor_subject_id,
            owner_location_ref=owner_location_ref,
            blocker_kind=blocker_kind,
            blocker_id=blocker_id,
            block_ends_at=block_ends_at,
        )
        if predicted is not None and _is_repeat(row, predicted):
            raise OwnerRecallError("status_mismatch")
    else:
        stored_owner = None

    accepted = check_owner_recall(
        asset_ref=asset_ref,
        owner_subject_id=owner_subject_id,
        possessor_subject_id=possessor_subject_id,
        owner_location_ref=owner_location_ref,
        blocker_kind=blocker_kind,
        blocker_id=blocker_id,
        block_ends_at=block_ends_at,
        owner_changed=owner_changed,
        item_deleted=item_deleted,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
    )
    values = _accepted_values(accepted)
    if row is None:
        ensure_schema(conn)
        conn.execute(
            """
            INSERT INTO live_owner_recall (
                asset_ref, owner_subject_id, possessor_subject_id, location_ref,
                blocker_kind, blocker_id, block_ends_at, recall_blocked
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (asset_ref, accepted["owner_subject_id"], *values),
        )
        return accepted

    updated = conn.execute(
        """
        UPDATE live_owner_recall
        SET possessor_subject_id = ?,
            location_ref = ?,
            blocker_kind = ?,
            blocker_id = ?,
            block_ends_at = ?,
            recall_blocked = ?
        WHERE asset_ref = ? AND owner_subject_id = ?
        """,
        (*values, asset_ref, stored_owner),
    )
    if updated.rowcount != 1:
        raise OwnerRecallError("recall_missing")
    return accepted
