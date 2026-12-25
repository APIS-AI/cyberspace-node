from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_teleport as live  # noqa: E402
import sprawl_parcel_entry as entry  # noqa: E402


COLUMNS = [
    "x",
    "y",
    "z",
    "access_before_point",
    "user_admitted",
    "on_occupied",
    "landed",
    "listed_by_node",
]

CELLS = ((0, 0, 0), (1, 0, 0), (7, 8, 9))
POINT = (0, 0, 0)


class _Unread:
    def __getitem__(self, key: object) -> object:
        raise AssertionError(key)

    def __eq__(self, other: object) -> bool:
        raise AssertionError("eq")

    def __iter__(self):
        raise AssertionError("iter")


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-teleport-")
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
        "point": POINT,
        "access_checked": True,
        "user_admitted": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_teleport(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT x, y, z, access_before_point, user_admitted, on_occupied,
                   landed, listed_by_node
            FROM live_teleport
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


def test_an_admitted_landing_stores_one_row_and_not_the_cells() -> None:
    conn = _private()
    created = _store(conn)
    assert created["point"] is POINT
    assert created["resolved"] is True
    assert created["stored"] is False
    assert created["listed_by_node"] is False
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert created["routes_sol"] is False
    assert _tables(conn) == ["live_teleport"]
    assert "live_parcel" not in _tables(conn)
    assert "live_parcel_audio" not in _tables(conn)
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_teleport)")]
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
        point={"x": 0, "y": 0, "z": 0},
    )
    assert again["point"] == {"x": 0, "y": 0, "z": 0}
    assert again["resolved"] is True
    assert again["stored"] is False
    assert again["listed_by_node"] is False
    assert _dump(conn) == before
    assert "(2, 2, 2)" not in _dump(conn)
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_teleport").fetchone()[0] == 1
    assert _rows(conn) == [(0, 0, 0, 1, 1, 1, 1, 0)]


def test_access_is_required_before_the_point_is_read() -> None:
    conn = _private()
    unread = _Unread()
    _refuses(conn, "access_first", point=unread, access_checked=False)
    _refuses(conn, "access_denied", point=unread, user_admitted=False)
    assert _tables(conn) == []
    assert "40" not in _dump(conn)


def test_a_refused_landing_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("access_first", {"access_checked": False, "point": (40, 41, 42)}),
        ("access_first", {"access_checked": 1}),
        ("access_denied", {"user_admitted": False}),
        ("access_denied", {"user_admitted": 1}),
        ("outside_parcel", {"point": (9, 9, 9)}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    assert "40" not in _dump(conn)
    assert "41" not in _dump(conn)
    assert "42" not in _dump(conn)

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "access_first", access_checked=False, point=(40, 41, 42))
    _refuses(conn, "access_denied", user_admitted=False)
    _refuses(conn, "outside_parcel", point=(9, 9, 9))
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert "40" not in _dump(conn)
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_teleport").fetchone()[0] == 0


def test_a_different_access_or_occupancy_leaves_the_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_teleport (
            x, y, z, access_before_point, user_admitted, on_occupied,
            landed, listed_by_node
        ) VALUES
            (0, 0, 0, 0, 1, 1, 1, 0),
            (3, 0, 0, 1, 1, 0, 1, 0),
            (4, 0, 0, 1, 0, 1, 1, 0),
            (6, 0, 0, 1, 1, 1, 0, 0),
            (8, 0, 0, 1, 1, 1, 1, 1),
            (5, 0, 0, 1, 1, 1, 1, 0)
        """
    )
    cells = (
        (0, 0, 0),
        (1, 0, 0),
        (3, 0, 0),
        (4, 0, 0),
        (5, 0, 0),
        (6, 0, 0),
        (8, 0, 0),
    )
    before = _dump(conn)
    changes = conn.total_changes
    for point in ((0, 0, 0), (3, 0, 0), (4, 0, 0), (6, 0, 0), (8, 0, 0)):
        _refuses(conn, "history_rewrite", cells=cells, point=point)
    _refuses(conn, "holds_sol", cells=cells, point=(1, 0, 0), holds_sol=True)
    _refuses(conn, "outside_parcel", cells=cells, point=(9, 9, 9))
    assert _dump(conn) == before
    assert conn.total_changes == changes
    same = _store(conn, cells=cells, point={"x": 5, "y": 0, "z": 0})
    assert same["resolved"] is True
    assert same["stored"] is False
    assert same["listed_by_node"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    other = _store(conn, cells=cells, point=(1, 0, 0))
    assert other["point"] == (1, 0, 0)
    assert other["resolved"] is True
    assert other["stored"] is False
    assert other["listed_by_node"] is False
    assert _rows(conn) == [
        (0, 0, 0, 0, 1, 1, 1, 0),
        (1, 0, 0, 1, 1, 1, 1, 0),
        (3, 0, 0, 1, 1, 0, 1, 0),
        (4, 0, 0, 1, 0, 1, 1, 0),
        (5, 0, 0, 1, 1, 1, 1, 0),
        (6, 0, 0, 1, 1, 1, 0, 0),
        (8, 0, 0, 1, 1, 1, 1, 1),
    ]


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "access_first", access_checked=False, point=(40, 41, 42))
    assert "live_teleport" not in _tables(conn)
    landed = _store(conn)
    assert landed["resolved"] is True
    assert landed["stored"] is False
    assert landed["listed_by_node"] is False
    other = _store(conn, point=[1, 0, 0])
    assert other["point"] == [1, 0, 0]
    assert other["resolved"] is True
    assert _rows(conn) == [
        (0, 0, 0, 1, 1, 1, 1, 0),
        (1, 0, 0, 1, 1, 1, 1, 0),
    ]
    kept = _rows(conn)
    for sql in (
        "UPDATE live_teleport SET landed = 0",
        "UPDATE live_teleport SET listed_by_node = 1",
        "UPDATE live_teleport SET on_occupied = 0",
        "DELETE FROM live_teleport",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == kept


def test_store_teleport_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_teleport(conn, CELLS, POINT, True, True)  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("teleport")
    assert _tables(conn) == []


def test_the_store_does_not_keep_cells_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_teleport.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "DELETE FROM live_" not in source
    assert "sprawl_parcel_geometry" not in source
    assert "check_reshape" not in source
    assert "check_public_entry" not in source
    assert "check_parcel_access" not in source
    assert "import sprawl_live_parcel" not in source
    assert "CREATE TABLE IF NOT EXISTS live_parcel" not in source
