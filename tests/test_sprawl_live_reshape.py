from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_reshape as live  # noqa: E402
import sprawl_parcel_entry as entry  # noqa: E402


COLUMNS = [
    "x",
    "y",
    "z",
    "contained",
    "listed_by_node",
]

CELLS = ((0, 0, 0), (1, 0, 0), (7, 8, 9))
POINT = (0, 0, 0)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-reshape-")
    return sqlite3.connect(Path(directory) / "live.sqlite")


def _dump(conn: sqlite3.Connection) -> str:
    return "\n".join(conn.iterdump())


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        name
        for (name,) in conn.execute(
            """
            SELECT name FROM sqlite_master
            WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
            ORDER BY name
            """
        )
    ]


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "cells": CELLS,
        "teleport_point": POINT,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_reshape(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT x, y, z, contained, listed_by_node
            FROM live_reshape
            ORDER BY x, y, z
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except entry.ParcelEntryError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_a_kept_point_stores_one_row_and_not_the_cells() -> None:
    conn = _private()
    created = _store(conn)
    assert created["point"] is POINT
    assert created["teleport_point"] is POINT
    assert created["stored"] is False
    assert created["listed_by_node"] is False
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert created["routes_sol"] is False
    assert _tables(conn) == ["live_reshape"]
    assert "live_teleport" not in _tables(conn)
    assert "live_parcel" not in _tables(conn)
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_reshape)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "cell" not in lowered
    dumped = _dump(conn)
    assert "7,8,9" not in dumped
    assert "(7, 8, 9)" not in dumped
    before = dumped
    changes = conn.total_changes
    again = _store(
        conn,
        cells=((0, 0, 0), (2, 2, 2)),
        teleport_point={"x": 0, "y": 0, "z": 0},
    )
    assert again["point"] == {"x": 0, "y": 0, "z": 0}
    assert again["teleport_point"] == {"x": 0, "y": 0, "z": 0}
    assert again["stored"] is False
    assert again["listed_by_node"] is False
    assert _dump(conn) == before
    assert "(2, 2, 2)" not in _dump(conn)
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_reshape").fetchone()[0] == 1
    assert _rows(conn) == [(0, 0, 0, 1, 0)]


def test_a_point_outside_the_new_cells_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("teleport_outside", {"teleport_point": (9, 9, 9)}),
        ("teleport_outside", {"cells": ((1, 0, 0),)}),
        ("teleport_outside", {"cells": "parcel"}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    assert "9, 9, 9" not in _dump(conn)
    assert "(9, 9, 9)" not in _dump(conn)

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "teleport_outside", teleport_point=(9, 9, 9))
    _refuses(conn, "teleport_outside", cells=((1, 0, 0),))
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_reshape").fetchone()[0] == 0


def test_a_different_containment_leaves_the_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_reshape (
            x, y, z, contained, listed_by_node
        ) VALUES
            (0, 0, 0, 0, 0),
            (3, 0, 0, 1, 1),
            (5, 0, 0, 1, 0)
        """
    )
    cells = (
        (0, 0, 0),
        (1, 0, 0),
        (3, 0, 0),
        (5, 0, 0),
    )
    before = _dump(conn)
    changes = conn.total_changes
    for point in ((0, 0, 0), (3, 0, 0)):
        _refuses(conn, "history_rewrite", cells=cells, teleport_point=point)
    _refuses(conn, "holds_sol", cells=cells, teleport_point=(1, 0, 0), holds_sol=True)
    _refuses(conn, "teleport_outside", cells=cells, teleport_point=(9, 9, 9))
    assert _dump(conn) == before
    assert conn.total_changes == changes
    same = _store(conn, cells=cells, teleport_point={"x": 5, "y": 0, "z": 0})
    assert same["point"] == {"x": 5, "y": 0, "z": 0}
    assert same["teleport_point"] == {"x": 5, "y": 0, "z": 0}
    assert same["stored"] is False
    assert same["listed_by_node"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    other = _store(conn, cells=cells, teleport_point=(1, 0, 0))
    assert other["point"] == (1, 0, 0)
    assert other["teleport_point"] == (1, 0, 0)
    assert other["stored"] is False
    assert other["listed_by_node"] is False
    assert _rows(conn) == [
        (0, 0, 0, 0, 0),
        (1, 0, 0, 1, 0),
        (3, 0, 0, 1, 1),
        (5, 0, 0, 1, 0),
    ]


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "teleport_outside", teleport_point=(9, 9, 9))
    assert "live_reshape" not in _tables(conn)
    kept = _store(conn)
    assert kept["point"] is POINT
    assert kept["teleport_point"] is POINT
    assert kept["stored"] is False
    assert kept["listed_by_node"] is False
    other = _store(conn, teleport_point=[1, 0, 0])
    assert other["point"] == [1, 0, 0]
    assert other["teleport_point"] == [1, 0, 0]
    assert other["stored"] is False
    assert _rows(conn) == [
        (0, 0, 0, 1, 0),
        (1, 0, 0, 1, 0),
    ]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_reshape SET contained = 0",
        "UPDATE live_reshape SET listed_by_node = 1",
        "DELETE FROM live_reshape",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_reshape_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_reshape(conn, CELLS, POINT)  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("reshape")
    assert _tables(conn) == []


def test_the_store_does_not_keep_cells_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_reshape.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "DELETE FROM live_" not in source
    assert "sprawl_parcel_geometry" not in source
    assert "check_teleport" not in source
    assert "check_public_entry" not in source
    assert "import sprawl_live_teleport" not in source
    assert "CREATE TABLE IF NOT EXISTS live_teleport" not in source
    assert "CREATE TABLE IF NOT EXISTS live_parcel" not in source
