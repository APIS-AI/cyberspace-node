from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_owner_pickup as live  # noqa: E402
import sprawl_parcel_objects as parcel_objects  # noqa: E402


COLUMNS = [
    "object_kind",
    "walls_locked",
    "recovered",
    "used_return_key",
]

KEPT = ("chair", 0, 1, 0)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-owner-pickup-")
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
        "actor_owns": True,
        "object_kind": "chair",
        "walls_locked": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_owner_pickup(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT object_kind, walls_locked, recovered, used_return_key
            FROM live_owner_pickup
            ORDER BY object_kind, walls_locked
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


def test_an_owner_recovers_one_row_and_not_a_balance() -> None:
    conn = _private()
    created = _store(conn)
    assert created["recovered"] is True
    assert created["used_return_key"] is False
    assert created["stored"] is False
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert created["routes_sol"] is False
    assert created["destroyed"] is False
    assert created["orphaned"] is False
    assert _tables(conn) == ["live_owner_pickup"]
    assert "live_parcel_delete" not in _tables(conn)
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_owner_pickup)")]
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
    assert again["recovered"] is True
    assert again["used_return_key"] is False
    assert again["stored"] is False
    assert again["writes_balance"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_owner_pickup").fetchone()[0] == 1
    assert _rows(conn) == [KEPT]


def test_a_refused_pickup_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("wall_locked", {"object_kind": "wall", "walls_locked": True}),
        (
            "wall_locked",
            {
                "actor_owns": False,
                "object_kind": "wall",
                "walls_locked": True,
            },
        ),
        ("not_owner", {"actor_owns": False, "object_kind": "unstored-kind"}),
        ("holds_sol", {"holds_sol": True, "object_kind": "unstored-kind"}),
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
    assert "unstored-kind" not in dumped
    assert "yes" not in dumped

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "wall_locked", object_kind="wall", walls_locked=True)
    _refuses(conn, "not_owner", actor_owns=False, object_kind="unstored-kind")
    _refuses(conn, "holds_sol", holds_sol=True, object_kind="unstored-kind")
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert "unstored-kind" not in _dump(conn)
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_owner_pickup").fetchone()[0] == 0


def test_each_kind_and_lock_is_its_own_row() -> None:
    conn = _private()
    skipped_kind = _store(conn, object_kind=None)
    assert skipped_kind["recovered"] is True
    assert skipped_kind["used_return_key"] is False
    assert skipped_kind["stored"] is False
    assert _tables(conn) == []
    skipped_lock = _store(conn, walls_locked="unstored-lock")
    assert skipped_lock["recovered"] is True
    assert skipped_lock["stored"] is False
    assert skipped_lock["holds_sol"] is False
    chair = _store(conn)
    assert chair["recovered"] is True
    assert chair["used_return_key"] is False
    assert chair["writes_balance"] is False
    locked_chair = _store(conn, walls_locked=True)
    assert locked_chair["recovered"] is True
    assert locked_chair["used_return_key"] is False
    assert locked_chair["stored"] is False
    wall = _store(conn, object_kind="wall", walls_locked=False)
    assert wall["recovered"] is True
    assert wall["used_return_key"] is False
    again_skipped = _store(conn, object_kind=None)
    assert again_skipped["recovered"] is True
    assert again_skipped["stored"] is False
    assert "unstored-lock" not in _dump(conn)
    assert _rows(conn) == [
        KEPT,
        ("chair", 1, 1, 0),
        ("wall", 0, 1, 0),
    ]
    again = _store(conn, object_kind="chair", walls_locked=False)
    assert again["recovered"] is True
    assert again["stored"] is False
    assert conn.execute("SELECT COUNT(*) FROM live_owner_pickup").fetchone()[0] == 3


def test_a_different_fact_leaves_the_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_owner_pickup (
            object_kind, walls_locked, recovered, used_return_key
        ) VALUES
            ('chair', 0, 0, 0),
            ('chair', 1, 1, 1),
            ('wall', 0, 1, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    _refuses(conn, "history_rewrite", object_kind="chair", walls_locked=True)
    _refuses(conn, "wall_locked", object_kind="wall", walls_locked=True)
    _refuses(conn, "not_owner", actor_owns=False)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    same = _store(conn, object_kind="wall", walls_locked=False)
    assert same["recovered"] is True
    assert same["used_return_key"] is False
    assert same["stored"] is False
    assert same["writes_balance"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    other = _store(conn, object_kind="table", walls_locked=False)
    assert other["recovered"] is True
    assert other["used_return_key"] is False
    assert other["stored"] is False
    assert _rows(conn) == [
        ("chair", 0, 0, 0),
        ("chair", 1, 1, 1),
        ("table", 0, 1, 0),
        ("wall", 0, 1, 0),
    ]


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "wall_locked", object_kind="wall", walls_locked=True)
    assert "live_owner_pickup" not in _tables(conn)
    kept = _store(conn)
    assert kept["recovered"] is True
    assert kept["used_return_key"] is False
    assert kept["stored"] is False
    other = _store(conn, object_kind="wall", walls_locked=False)
    assert other["recovered"] is True
    assert other["used_return_key"] is False
    assert _rows(conn) == [
        KEPT,
        ("wall", 0, 1, 0),
    ]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_owner_pickup SET recovered = 0",
        "DELETE FROM live_owner_pickup",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_owner_pickup_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_owner_pickup(conn, True, "chair", False)  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("owner_pickup")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_owner_pickup.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "DELETE FROM live_" not in source
    assert "sprawl_live_parcel_delete" not in source
    assert "check_parcel_delete" not in source
    assert "import sprawl_live_parcel_delete" not in source
    assert "CREATE TABLE IF NOT EXISTS live_parcel_delete" not in source
    assert "wall_locked" not in source
    assert "not_owner" not in source
    assert "parcel.return_object_to_owner" not in source
    assert "balance INTEGER" not in source
    assert "fee INTEGER" not in source
    assert "writes_balance INTEGER" not in source
