from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_wall_segment as live  # noqa: E402
import sprawl_wall_segment as walls  # noqa: E402


COLUMNS = [
    "wall_id",
    "parcel_id",
    "cell_face",
    "phantom",
    "visible",
    "sealed",
    "collision",
    "traversal_blocked",
    "logical_wall",
    "visible_object",
    "attachment_count",
    "point_present",
    "attached_object_id",
]

KEPT = ("wall-1", "parcel-1", "y+", 0, 0, 0, 1, 0, 1, 0, 1, 1, "")


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-wall-segment-")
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
        "wall_id": "wall-1",
        "parcel_id": "parcel-1",
        "cell_face": "y+",
        "phantom": False,
        "visible": False,
        "sealed": False,
        "attachment_points": None,
        "attached_object_id": None,
        "transparency": None,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_wall_segment(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT wall_id, parcel_id, cell_face, phantom, visible, sealed,
                   collision, traversal_blocked, logical_wall, visible_object,
                   attachment_count, point_present, attached_object_id
            FROM live_wall_segment
            ORDER BY wall_id
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except walls.WallSegmentError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_a_logical_wall_stores_one_row_and_not_the_point() -> None:
    conn = _private()
    created = _store(conn)
    assert created["collision"] is True
    assert created["traversal_blocked"] is False
    assert created["logical_wall"] is True
    assert created["visible_object"] is False
    assert created["attachment_count"] == 1
    assert created["attachment_point"] == "point"
    assert created["attached_object_id"] is None
    assert created["stored"] is False
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert created["routes_sol"] is False
    assert "transparency" not in created
    assert _tables(conn) == ["live_wall_segment"]
    assert "live_public_entry" not in _tables(conn)
    assert "live_reshape" not in _tables(conn)
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_wall_segment)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert name != "attachment_point"
        assert "transparency" not in name
    before = _dump(conn)
    changes = conn.total_changes
    supplied = [{"name": "stud"}]
    again = _store(conn, attachment_points=supplied)
    assert again["attachment_point"] == {"name": "stud"}
    assert again["attachment_point"] is not supplied[0]
    assert again["attachment_count"] == 1
    assert again["collision"] is True
    assert again["visible_object"] is False
    assert again["stored"] is False
    supplied[0]["name"] = "changed"
    assert again["attachment_point"] == {"name": "stud"}
    dumped = _dump(conn)
    assert dumped == before
    assert "stud" not in dumped
    assert "changed" not in dumped
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_wall_segment").fetchone()[0] == 1
    assert _rows(conn) == [KEPT]


def test_a_refused_segment_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("id_missing", {"wall_id": ""}),
        ("id_missing", {"wall_id": None}),
        ("id_missing", {"parcel_id": ""}),
        ("id_missing", {"attached_object_id": ""}),
        ("bad_face", {"cell_face": "up"}),
        ("bad_face", {"cell_face": ""}),
        (
            "transparency_flag",
            {"transparency": "unstored-transparency", "wall_id": "wall-glass"},
        ),
        (
            "extra_attachment",
            {"attachment_points": [{"name": "stud"}, {"name": "other"}]},
        ),
        (
            "attachment_count",
            {"attachment_points": [], "attached_object_id": "obj-missing"},
        ),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    try:
        _store(conn, phantom=1)  # type: ignore[arg-type]
    except TypeError as exc:
        assert str(exc) == "flag"
    else:
        raise AssertionError("flag")
    dumped = _dump(conn)
    assert "stud" not in dumped
    assert "unstored-transparency" not in dumped
    assert "obj-missing" not in dumped
    assert "wall-glass" not in dumped

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_face", cell_face="up")
    _refuses(
        conn,
        "transparency_flag",
        transparency="unstored-transparency",
        wall_id="wall-glass",
    )
    _refuses(
        conn,
        "extra_attachment",
        attachment_points=[{"name": "stud"}, {"name": "other"}],
    )
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert "stud" not in _dump(conn)
    assert "unstored-transparency" not in _dump(conn)
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_wall_segment").fetchone()[0] == 0


def test_phantom_sealed_and_bare_walls_are_separate_rows() -> None:
    conn = _private()
    phantom = _store(
        conn,
        wall_id="wall-phantom",
        cell_face="x-",
        phantom=True,
    )
    assert phantom["phantom"] is True
    assert phantom["collision"] is False
    assert phantom["traversal_blocked"] is False
    assert phantom["logical_wall"] is True
    assert phantom["visible_object"] is False
    assert phantom["stored"] is False
    sealed = _store(
        conn,
        wall_id="wall-sealed",
        cell_face="z+",
        sealed=True,
        visible=True,
        attachment_points=[{"name": "stud"}],
        attached_object_id="obj-1",
    )
    assert sealed["sealed"] is True
    assert sealed["visible"] is True
    assert sealed["collision"] is True
    assert sealed["traversal_blocked"] is True
    assert sealed["visible_object"] is False
    assert sealed["logical_wall"] is True
    assert sealed["attachment_count"] == 1
    assert sealed["attached_object_id"] == "obj-1"
    assert sealed["stored"] is False
    bare = _store(conn, wall_id="wall-bare", attachment_points=[])
    assert bare["attachment_count"] == 0
    assert bare["attachment_point"] is None
    assert bare["attached_object_id"] is None
    assert bare["collision"] is True
    assert bare["visible_object"] is False
    missing = _store(conn, wall_id="wall-empty-point", attachment_points=[None])
    assert missing["attachment_count"] == 1
    assert missing["attachment_point"] is None
    assert missing["collision"] is True
    kept = _store(conn)
    assert kept["collision"] is True
    assert kept["attachment_point"] == "point"
    assert _rows(conn) == [
        ("wall-1", "parcel-1", "y+", 0, 0, 0, 1, 0, 1, 0, 1, 1, ""),
        ("wall-bare", "parcel-1", "y+", 0, 0, 0, 1, 0, 1, 0, 0, 0, ""),
        ("wall-empty-point", "parcel-1", "y+", 0, 0, 0, 1, 0, 1, 0, 1, 0, ""),
        ("wall-phantom", "parcel-1", "x-", 1, 0, 0, 0, 0, 1, 0, 1, 1, ""),
        (
            "wall-sealed",
            "parcel-1",
            "z+",
            0,
            1,
            1,
            1,
            1,
            1,
            0,
            1,
            1,
            "obj-1",
        ),
    ]
    dumped = _dump(conn)
    assert "stud" not in dumped
    assert "obj-1" in dumped


def test_a_different_fact_leaves_the_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_wall_segment (
            wall_id, parcel_id, cell_face, phantom, visible, sealed, collision,
            traversal_blocked, logical_wall, visible_object, attachment_count,
            point_present, attached_object_id
        ) VALUES
            ('wall-1', 'parcel-1', 'y+', 0, 0, 1, 1, 1, 1, 0, 1, 1, ''),
            ('wall-side', 'parcel-1', 'y+', 0, 0, 0, 1, 0, 1, 1, 1, 1, ''),
            ('wall-kept', 'parcel-1', 'y+', 0, 0, 0, 1, 0, 1, 0, 1, 1, '')
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    _refuses(conn, "history_rewrite", wall_id="wall-side")
    _refuses(conn, "history_rewrite", wall_id="wall-kept", parcel_id="parcel-2")
    _refuses(conn, "history_rewrite", wall_id="wall-kept", attachment_points=[])
    _refuses(
        conn,
        "holds_sol",
        wall_id="wall-fresh",
        holds_sol=True,
    )
    _refuses(
        conn,
        "transparency_flag",
        wall_id="wall-glass",
        transparency="unstored-transparency",
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    same = _store(
        conn,
        wall_id="wall-kept",
        attachment_points=[{"name": "stud"}],
    )
    assert same["collision"] is True
    assert same["visible_object"] is False
    assert same["attachment_point"] == {"name": "stud"}
    assert same["stored"] is False
    assert _dump(conn) == before
    assert "stud" not in _dump(conn)
    assert conn.total_changes == changes
    other = _store(conn, wall_id="wall-open", cell_face="z-")
    assert other["cell_face"] == "z-"
    assert other["collision"] is True
    assert other["traversal_blocked"] is False
    assert other["stored"] is False
    assert _rows(conn) == [
        ("wall-1", "parcel-1", "y+", 0, 0, 1, 1, 1, 1, 0, 1, 1, ""),
        ("wall-kept", "parcel-1", "y+", 0, 0, 0, 1, 0, 1, 0, 1, 1, ""),
        ("wall-open", "parcel-1", "z-", 0, 0, 0, 1, 0, 1, 0, 1, 1, ""),
        ("wall-side", "parcel-1", "y+", 0, 0, 0, 1, 0, 1, 1, 1, 1, ""),
    ]


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "bad_face", cell_face="up")
    assert "live_wall_segment" not in _tables(conn)
    kept = _store(conn)
    assert kept["collision"] is True
    assert kept["visible_object"] is False
    assert kept["stored"] is False
    other = _store(conn, wall_id="wall-phantom", cell_face="x-", phantom=True)
    assert other["collision"] is False
    assert other["traversal_blocked"] is False
    assert _rows(conn) == [
        KEPT,
        ("wall-phantom", "parcel-1", "x-", 1, 0, 0, 0, 0, 1, 0, 1, 1, ""),
    ]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_wall_segment SET sealed = 1",
        "UPDATE live_wall_segment SET collision = 0",
        "DELETE FROM live_wall_segment",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_wall_segment_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_wall_segment(conn, "wall-1", "parcel-1", "y+")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("wall_segment")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_point_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_wall_segment.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "DELETE FROM live_" not in source
    assert "sprawl_parcel_entry" not in source
    assert "check_public_entry" not in source
    assert "check_reshape" not in source
    assert "import sprawl_live_public_entry" not in source
    assert "import sprawl_live_reshape" not in source
    assert "CREATE TABLE IF NOT EXISTS live_public_entry" not in source
    assert "CREATE TABLE IF NOT EXISTS live_reshape" not in source
    assert "attachment_point TEXT" not in source
    assert "transparency TEXT" not in source
    assert "_FACES" not in source
