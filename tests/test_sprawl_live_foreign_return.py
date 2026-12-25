from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_foreign_return as live  # noqa: E402
import sprawl_parcel_objects as parcel_objects  # noqa: E402


COLUMNS = [
    "return_key",
    "returned",
    "used_return_key",
]

KEPT = ("parcel.return_object_to_owner", 1, 1)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-foreign-return-")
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
        "has_return_key": True,
        "actor_is_group_owner": False,
        "has_room_edit": False,
        "actor_is_node_owner": False,
        "has_group_admin": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_foreign_return(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT return_key, returned, used_return_key
            FROM live_foreign_return
            ORDER BY return_key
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


def test_a_foreign_return_records_one_row_and_not_a_balance() -> None:
    conn = _private()
    created = _store(conn)
    assert created["returned"] is True
    assert created["return_key"] == "parcel.return_object_to_owner"
    assert created["used_return_key"] is True
    assert created["stored"] is False
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert created["routes_sol"] is False
    assert created["destroyed"] is False
    assert created["orphaned"] is False
    assert _tables(conn) == ["live_foreign_return"]
    assert "live_owner_pickup" not in _tables(conn)
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_foreign_return)")]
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
    again = _store(
        conn,
        actor_is_group_owner=True,
        has_room_edit=True,
        actor_is_node_owner=True,
        has_group_admin=True,
    )
    assert again["returned"] is True
    assert again["return_key"] == "parcel.return_object_to_owner"
    assert again["used_return_key"] is True
    assert again["stored"] is False
    assert again["writes_balance"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_foreign_return").fetchone()[0] == 1
    assert _rows(conn) == [KEPT]


def test_a_refused_return_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("missing_key", {"has_return_key": False}),
        ("missing_key", {"has_return_key": False, "actor_is_group_owner": True}),
        ("missing_key", {"has_return_key": False, "has_group_admin": True}),
        ("missing_key", {"has_return_key": False, "has_room_edit": True}),
        ("missing_key", {"has_return_key": False, "actor_is_node_owner": True}),
        (
            "missing_key",
            {
                "has_return_key": False,
                "actor_is_node_owner": "Unstored Owner",
            },
        ),
        ("missing_key", {"has_return_key": 1}),
        ("missing_key", {"has_return_key": "yes"}),
        ("missing_key", {"has_return_key": None}),
        ("holds_sol", {"holds_sol": True}),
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
    assert "Unstored Owner" not in dumped
    assert "yes" not in dumped

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "missing_key", has_return_key=False, actor_is_group_owner=True)
    _refuses(conn, "missing_key", has_return_key=False, has_room_edit=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert "Unstored Owner" not in _dump(conn)
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_foreign_return").fetchone()[0] == 0


def test_roles_stay_off_the_row() -> None:
    conn = _private()
    titled = _store(conn, actor_is_group_owner="Unstored Role")
    assert titled["returned"] is True
    assert titled["return_key"] == "parcel.return_object_to_owner"
    assert titled["used_return_key"] is True
    assert titled["stored"] is False
    assert "Unstored Role" not in _dump(conn)
    for flags in (
        {"actor_is_group_owner": True},
        {"has_group_admin": True},
        {"has_room_edit": True},
        {"actor_is_node_owner": True},
        {
            "actor_is_group_owner": True,
            "has_room_edit": True,
            "actor_is_node_owner": True,
            "has_group_admin": True,
        },
        {
            "actor_is_group_owner": False,
            "has_room_edit": False,
            "actor_is_node_owner": False,
            "has_group_admin": False,
        },
    ):
        seen = _store(conn, **flags)
        assert seen["returned"] is True
        assert seen["return_key"] == "parcel.return_object_to_owner"
        assert seen["used_return_key"] is True
        assert seen["stored"] is False
        assert seen["writes_balance"] is False
    assert _rows(conn) == [KEPT]
    assert conn.execute("SELECT COUNT(*) FROM live_foreign_return").fetchone()[0] == 1


def test_a_different_fact_leaves_the_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_foreign_return (
            return_key, returned, used_return_key
        ) VALUES
            ('parcel.return_object_to_owner', 0, 1),
            ('other.key', 1, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    _refuses(conn, "missing_key", has_return_key=False, actor_is_group_owner=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [
        ("other.key", 1, 0),
        ("parcel.return_object_to_owner", 0, 1),
    ]

    fresh = _private()
    live.ensure_schema(fresh)
    fresh.execute(
        """
        INSERT INTO live_foreign_return (
            return_key, returned, used_return_key
        ) VALUES ('parcel.return_object_to_owner', 1, 1)
        """
    )
    before_fresh = _dump(fresh)
    changes_fresh = fresh.total_changes
    same = _store(fresh, actor_is_node_owner=True, has_group_admin=True)
    assert same["returned"] is True
    assert same["return_key"] == "parcel.return_object_to_owner"
    assert same["used_return_key"] is True
    assert same["stored"] is False
    assert same["writes_balance"] is False
    assert _dump(fresh) == before_fresh
    assert fresh.total_changes == changes_fresh


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "missing_key", has_return_key=False, actor_is_node_owner=True)
    assert "live_foreign_return" not in _tables(conn)
    kept = _store(conn)
    assert kept["returned"] is True
    assert kept["return_key"] == "parcel.return_object_to_owner"
    assert kept["used_return_key"] is True
    assert kept["stored"] is False
    assert _rows(conn) == [KEPT]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_foreign_return SET returned = 0",
        "DELETE FROM live_foreign_return",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_foreign_return_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_foreign_return(conn, True)  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("foreign_return")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_foreign_return.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "DELETE FROM live_" not in source
    assert "sprawl_live_owner_pickup" not in source
    assert "check_owner_pickup" not in source
    assert "import sprawl_live_owner_pickup" not in source
    assert "CREATE TABLE IF NOT EXISTS live_owner_pickup" not in source
    assert "wall_locked" not in source
    assert "not_owner" not in source
    assert "missing_renter" not in source
    assert "returned_object_ids" not in source
    assert "check_rental_end_objects" not in source
    assert "balance INTEGER" not in source
    assert "fee INTEGER" not in source
    assert "writes_balance INTEGER" not in source
    assert "actor_is_group_owner INTEGER" not in source
    assert "has_room_edit INTEGER" not in source
    assert "actor_is_node_owner INTEGER" not in source
    assert "has_group_admin INTEGER" not in source
