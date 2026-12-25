from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_parcel_delete as live  # noqa: E402
import sprawl_parcel_objects as parcel_objects  # noqa: E402


COLUMNS = [
    "object_count",
    "would_delete",
]

KEPT = (0, 1)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-parcel-delete-")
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
        "object_count": 0,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_parcel_delete(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT object_count, would_delete
            FROM live_parcel_delete
            ORDER BY object_count
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except parcel_objects.ParcelObjectError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_an_empty_parcel_stores_one_row_and_not_a_balance() -> None:
    conn = _private()
    created = _store(conn)
    assert created["would_delete"] is True
    assert created["stored"] is False
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert created["routes_sol"] is False
    assert created["destroyed"] is False
    assert created["orphaned"] is False
    assert _tables(conn) == ["live_parcel_delete"]
    assert "live_object_node" not in _tables(conn)
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_parcel_delete)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    assert again["would_delete"] is True
    assert again["stored"] is False
    assert again["writes_balance"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_parcel_delete").fetchone()[0] == 1
    assert _rows(conn) == [KEPT]


def test_a_refused_delete_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("objects_remain", {"object_count": 2}),
        ("objects_remain", {"object_count": 1}),
        ("holds_sol", {"holds_sol": True, "object_count": "unstored-count"}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
        ("holds_sol", {"holds_sol": 1}),
        ("writes_balance", {"writes_balance": "yes"}),
        ("routes_sol", {"routes_sol": None}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    assert "unstored-count" not in dumped
    assert "yes" not in dumped

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "objects_remain", object_count=2)
    _refuses(conn, "holds_sol", holds_sol=True, object_count="unstored-count")
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert "unstored-count" not in _dump(conn)
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_parcel_delete").fetchone()[0] == 0


def test_each_empty_count_is_its_own_row() -> None:
    conn = _private()
    skipped = _store(conn, object_count=0.0)
    assert skipped["would_delete"] is True
    assert skipped["stored"] is False
    assert skipped["holds_sol"] is False
    assert _tables(conn) == []
    empty = _store(conn)
    assert empty["would_delete"] is True
    assert empty["stored"] is False
    assert empty["writes_balance"] is False
    negative = _store(conn, object_count=-1)
    assert negative["would_delete"] is True
    assert negative["stored"] is False
    again_skipped = _store(conn, object_count=0.0)
    assert again_skipped["would_delete"] is True
    assert again_skipped["stored"] is False
    false_count = _store(conn, object_count=False)
    assert false_count["would_delete"] is True
    assert false_count["stored"] is False
    assert "unstored-count" not in _dump(conn)
    assert _rows(conn) == [
        (-1, 1),
        KEPT,
    ]
    again = _store(conn, object_count=0)
    assert again["would_delete"] is True
    assert again["stored"] is False
    assert conn.execute("SELECT COUNT(*) FROM live_parcel_delete").fetchone()[0] == 2


def test_a_different_fact_leaves_the_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_parcel_delete (
            object_count, would_delete
        ) VALUES
            (0, 0),
            (-1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    _refuses(conn, "objects_remain", object_count=2)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    same = _store(conn, object_count=-1)
    assert same["would_delete"] is True
    assert same["stored"] is False
    assert same["writes_balance"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    other = _store(conn, object_count=-2)
    assert other["would_delete"] is True
    assert other["stored"] is False
    assert _rows(conn) == [
        (-2, 1),
        (-1, 1),
        (0, 0),
    ]


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "objects_remain", object_count=2)
    assert "live_parcel_delete" not in _tables(conn)
    kept = _store(conn)
    assert kept["would_delete"] is True
    assert kept["stored"] is False
    other = _store(conn, object_count=-1)
    assert other["would_delete"] is True
    assert _rows(conn) == [
        (-1, 1),
        KEPT,
    ]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_parcel_delete SET would_delete = 0",
        "DELETE FROM live_parcel_delete",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_parcel_delete_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_parcel_delete(conn, 0)  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("parcel_delete")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_parcel_delete.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "DELETE FROM live_" not in source
    assert "sprawl_live_object_node" not in source
    assert "check_object_node" not in source
    assert "import sprawl_live_object_node" not in source
    assert "CREATE TABLE IF NOT EXISTS live_object_node" not in source
    assert "objects_remain" not in source
    assert "balance INTEGER" not in source
    assert "fee INTEGER" not in source
    assert "writes_balance INTEGER" not in source
