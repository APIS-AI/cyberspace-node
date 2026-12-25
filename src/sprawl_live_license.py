"""Store one live license after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A license is written only after check_license accepts it.
This module does not copy those rules.
A license is a rights contract. It is not an attachment, a control grant,
or ownership. Execute does not imply detach.
A license can be stored while the good is not attached.
Expired, revoked, and suspended records stay readable.
The same license does not write again.
A different record for that id is history_rewrite and leaves the row.
The table is append-only.
A royalty is not a debit of a server balance.
No lamport, balance, or fee column.
This module does not call Solana.
"""

from __future__ import annotations

import json
import sqlite3

from sprawl_license import LicenseError, check_license

_TABLE = "live_license"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_license (
    license_id TEXT PRIMARY KEY,
    attached_good_id TEXT NOT NULL,
    licensor_subject_id TEXT NOT NULL,
    licensee_subject_id TEXT NOT NULL,
    scopes TEXT NOT NULL,
    transfer_behavior TEXT NOT NULL,
    license_state TEXT NOT NULL,
    attached INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_license (
    license_id, attached_good_id, licensor_subject_id, licensee_subject_id,
    scopes, transfer_behavior, license_state, attached
) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT license_id, attached_good_id, licensor_subject_id, licensee_subject_id,
       scopes, transfer_behavior, license_state, attached
FROM live_license
WHERE license_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_license table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_license_no_update",
        """
        CREATE TRIGGER live_license_no_update
        BEFORE UPDATE ON live_license
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_license_no_delete",
        """
        CREATE TRIGGER live_license_no_delete
        BEFORE DELETE ON live_license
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


def _scopes(raw: object) -> list[str]:
    if type(raw) is not str or raw == "":
        return []
    loaded = json.loads(raw)
    if type(loaded) is not list:
        return []
    return loaded


def _encoded(scopes: object) -> str:
    if type(scopes) is not list:
        return "[]"
    return json.dumps(scopes, separators=(",", ":"))


def _bit(value: object) -> int:
    if value is True:
        return 1
    return 0


def _fetch(conn: sqlite3.Connection, license_id: object) -> tuple[object, ...] | None:
    if type(license_id) is not str or license_id == "":
        return None
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (license_id,)).fetchone()


def _same(row: tuple[object, ...], accepted: dict[str, object]) -> bool:
    return (
        row[0] == accepted["license_id"]
        and row[1] == accepted["attached_good_id"]
        and row[2] == accepted["licensor_subject_id"]
        and row[3] == accepted["licensee_subject_id"]
        and _scopes(row[4]) == accepted["scopes"]
        and row[5] == accepted["transfer_behavior"]
        and row[6] == accepted["license_state"]
        and row[7] == _bit(accepted["attached"])
    )


def store_license(
    conn: sqlite3.Connection,
    *,
    license_id: str,
    attached_good_id: str,
    licensor_subject_id: str,
    licensee_subject_id: str,
    scopes: list[str],
    transfer_behavior: str,
    license_state: str,
    attached: bool,
    is_attachment: bool = False,
    is_control_grant: bool = False,
    is_ownership: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
) -> dict[str, object]:
    """Store one license. The same license does not write again."""
    accepted = check_license(
        license_id=license_id,
        attached_good_id=attached_good_id,
        licensor_subject_id=licensor_subject_id,
        licensee_subject_id=licensee_subject_id,
        scopes=scopes,
        transfer_behavior=transfer_behavior,
        license_state=license_state,
        is_attachment=is_attachment,
        is_control_grant=is_control_grant,
        is_ownership=is_ownership,
        attached=attached,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
    )
    stored = _fetch(conn, accepted["license_id"])
    if stored is not None:
        if _same(stored, accepted):
            return accepted
        raise LicenseError("history_rewrite")
    ensure_schema(conn)
    conn.execute(
        _INSERT,
        (
            accepted["license_id"],
            accepted["attached_good_id"],
            accepted["licensor_subject_id"],
            accepted["licensee_subject_id"],
            _encoded(accepted["scopes"]),
            accepted["transfer_behavior"],
            accepted["license_state"],
            _bit(accepted["attached"]),
        ),
    )
    return accepted
