"""Store one live parcel audio observation after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An observation is written only after check_parcel_audio accepts it.
This module does not copy those rules.
The row records the source, whether sound leaves and enters, and whether
an occupant hears it.
A soundproofed parcel stays quiet toward its neighbors.
An occupant hears the local source.
The stream URL is not stored and is not fetched.
The same source does not write again.
A different bleed or hearing for that source is history_rewrite and leaves the row.
The table is append-only.
No lamport, balance, or fee column.
This module does not call Solana.
"""

from __future__ import annotations

import sqlite3

from sprawl_parcel_access import ParcelAccessError, check_parcel_audio

_TABLE = "live_parcel_audio"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_parcel_audio (
    source TEXT PRIMARY KEY,
    emits_to_adjacent INTEGER NOT NULL,
    inherits_from_adjacent INTEGER NOT NULL,
    occupant_hears INTEGER NOT NULL,
    fetched INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_parcel_audio (
    source, emits_to_adjacent, inherits_from_adjacent, occupant_hears, fetched
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT source, emits_to_adjacent, inherits_from_adjacent, occupant_hears, fetched
FROM live_parcel_audio
WHERE source = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_parcel_audio table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_parcel_audio_no_update",
        """
        CREATE TRIGGER live_parcel_audio_no_update
        BEFORE UPDATE ON live_parcel_audio
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_parcel_audio_no_delete",
        """
        CREATE TRIGGER live_parcel_audio_no_delete
        BEFORE DELETE ON live_parcel_audio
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


def _bit(value: object) -> int:
    if value is True:
        return 1
    return 0


def _fetch(conn: sqlite3.Connection, source: object) -> tuple[object, ...] | None:
    if source is None or source == "":
        return None
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (source,)).fetchone()


def _same(
    row: tuple[object, ...],
    source: object,
    accepted: dict[str, object],
) -> bool:
    return (
        row[0] == source
        and row[1] == _bit(accepted["emits_to_adjacent"])
        and row[2] == _bit(accepted["inherits_from_adjacent"])
        and row[3] == _bit(accepted["occupant_hears"])
        and row[4] == _bit(accepted["fetched"])
    )


def store_parcel_audio(
    conn: sqlite3.Connection,
    *,
    soundproofed: object,
    occupant: object,
    source: str,
    sound_stream_url: object = None,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Store one observation. The same source does not write again."""
    accepted = check_parcel_audio(
        soundproofed=soundproofed,
        occupant=occupant,
        source=source,
        sound_stream_url=sound_stream_url,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    stored = _fetch(conn, source)
    if stored is not None:
        if _same(stored, source, accepted):
            return accepted
        raise ParcelAccessError("history_rewrite")
    ensure_schema(conn)
    conn.execute(
        _INSERT,
        (
            source,
            _bit(accepted["emits_to_adjacent"]),
            _bit(accepted["inherits_from_adjacent"]),
            _bit(accepted["occupant_hears"]),
            _bit(accepted["fetched"]),
        ),
    )
    return accepted
