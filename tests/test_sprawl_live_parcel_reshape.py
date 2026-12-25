from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_parcel_reshape as live  # noqa: E402
import sprawl_parcel_mutation as mutation  # noqa: E402


COLUMNS = [
    "action",
    "allowed",
]

KEPT = ("delete", 1)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-parcel-reshape-")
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
        "rental_active": False,
        "action": "delete",
        "lamports": None,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_parcel_reshape(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT action, allowed
            FROM live_parcel_reshape
            ORDER BY action
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except mutation.ParcelMutationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_a_reshape_records_the_action_and_that_it_was_allowed() -> None:
    conn = _private()
    created = _store(conn)
    assert created["action"] == "delete"
    assert created["allowed"] is True
    assert created["settles_hold"] is False
    assert created["stored"] is False
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert created["routes_sol"] is False
    assert _tables(conn) == ["live_parcel_reshape"]
    assert "live_reshape" not in _tables(conn)
    assert "live_access_change" not in _tables(conn)
    names = [
        row[1] for row in conn.execute("PRAGMA table_info(live_parcel_reshape)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "rental" not in lowered
        assert "settle" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, rental_active=False, action="delete")
    assert again["action"] == "delete"
    assert again["allowed"] is True
    assert again["settles_hold"] is False
    assert again["stored"] is False
    assert again["writes_balance"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_parcel_reshape").fetchone()[0] == 1
    assert _rows(conn) == [KEPT]
    dumped = _dump(conn)
    assert "rental_active" not in dumped
    assert "settles_hold" not in dumped


def test_a_refused_reshape_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("rented_locked", {"rental_active": True, "action": "delete"}),
        ("rented_locked", {"rental_active": True, "action": "move"}),
        ("rented_locked", {"rental_active": True, "action": "resize"}),
        ("bad_action", {"action": "paint"}),
        ("bad_action", {"action": ""}),
        ("bad_action", {"action": "unstored-spin"}),
        ("bad_action", {"action": 7}),
        ("bad_action", {"rental_active": "yes"}),
        ("bad_action", {"rental_active": 1}),
        ("holds_sol", {"holds_sol": True, "action": "unstored-hold"}),
        ("holds_sol", {"lamports": 0}),
        ("holds_sol", {"holds_sol": 1}),
        ("writes_balance", {"writes_balance": True}),
        ("writes_balance", {"writes_balance": "yes"}),
        ("routes_sol", {"routes_sol": True}),
        ("routes_sol", {"routes_sol": None}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    assert "unstored-spin" not in dumped
    assert "unstored-hold" not in dumped
    assert "paint" not in dumped
    assert "yes" not in dumped

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "rented_locked", rental_active=True, action="delete")
    _refuses(conn, "bad_action", action="unstored-spin")
    _refuses(conn, "holds_sol", holds_sol=True, action="unstored-hold")
    _refuses(conn, "holds_sol", lamports=0)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert "unstored-spin" not in _dump(conn)
    assert "unstored-hold" not in _dump(conn)
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_parcel_reshape").fetchone()[0] == 0


def test_each_action_is_its_own_row() -> None:
    conn = _private()
    deleted = _store(conn)
    assert deleted["action"] == "delete"
    assert deleted["allowed"] is True
    assert deleted["settles_hold"] is False
    assert deleted["stored"] is False
    moved = _store(conn, action="move")
    assert moved["action"] == "move"
    assert moved["allowed"] is True
    assert moved["settles_hold"] is False
    assert moved["stored"] is False
    assert moved["writes_balance"] is False
    resized = _store(conn, action="resize")
    assert resized["action"] == "resize"
    assert resized["allowed"] is True
    assert resized["settles_hold"] is False
    assert resized["stored"] is False
    again = _store(conn, action="move")
    assert again["action"] == "move"
    assert again["allowed"] is True
    assert again["settles_hold"] is False
    assert again["stored"] is False
    _refuses(conn, "rented_locked", rental_active=True, action="move")
    assert _rows(conn) == [
        ("delete", 1),
        ("move", 1),
        ("resize", 1),
    ]
    dumped = _dump(conn)
    assert "rental_active" not in dumped
    assert "settles_hold" not in dumped
    assert conn.execute("SELECT COUNT(*) FROM live_parcel_reshape").fetchone()[0] == 3


def test_a_different_fact_leaves_the_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_parcel_reshape (
            action, allowed
        ) VALUES
            ('delete', 0),
            ('move', 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    _refuses(conn, "rented_locked", rental_active=True, action="delete")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "bad_action", action="unstored-spin")
    assert _dump(conn) == before
    assert "unstored-spin" not in _dump(conn)
    assert conn.total_changes == changes
    same = _store(conn, action="move")
    assert same["action"] == "move"
    assert same["allowed"] is True
    assert same["settles_hold"] is False
    assert same["stored"] is False
    assert same["writes_balance"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    other = _store(conn, action="resize")
    assert other["action"] == "resize"
    assert other["allowed"] is True
    assert other["settles_hold"] is False
    assert other["stored"] is False
    assert _rows(conn) == [
        ("delete", 0),
        ("move", 1),
        ("resize", 1),
    ]


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "rented_locked", rental_active=True, action="delete")
    assert "live_parcel_reshape" not in _tables(conn)
    kept = _store(conn)
    assert kept["action"] == "delete"
    assert kept["allowed"] is True
    assert kept["settles_hold"] is False
    assert kept["stored"] is False
    other = _store(conn, action="move")
    assert other["action"] == "move"
    assert other["allowed"] is True
    assert _rows(conn) == [
        KEPT,
        ("move", 1),
    ]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_parcel_reshape SET allowed = 0",
        "DELETE FROM live_parcel_reshape",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_parcel_reshape_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_parcel_reshape(conn, False, "delete")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("parcel_reshape")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_parcel_reshape.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "DELETE FROM live_" not in source
    assert "sprawl_live_access_change" not in source
    assert "check_access_change" not in source
    assert "import sprawl_live_access_change" not in source
    assert "CREATE TABLE IF NOT EXISTS live_access_change" not in source
    assert "sprawl_live_reshape" not in source
    assert "import sprawl_live_reshape" not in source
    assert "from sprawl_parcel_entry" not in source
    assert "CREATE TABLE IF NOT EXISTS live_reshape" not in source
    assert "check_room_under_rental" not in source
    assert "listed_by_node" not in source
    assert "rented_locked" not in source
    assert "bad_action" not in source
    assert "balance INTEGER" not in source
    assert "fee INTEGER" not in source
    assert "writes_balance INTEGER" not in source
    assert "rental_active INTEGER" not in source
    assert "settles_hold INTEGER" not in source
    assert "lamports INTEGER" not in source
