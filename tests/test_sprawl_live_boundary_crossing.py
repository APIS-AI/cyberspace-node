from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_boundary_crossing as live  # noqa: E402
import sprawl_room_membership as membership  # noqa: E402


COLUMNS = ["boundary_mode", "traversable"]

PASSABLE_ROW = ("passable", 1)
PORTAL_ROW = ("portal", 1)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-boundary-crossing-")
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
        "boundary_mode": "passable",
        "portal_valid": False,
        "adjacency_only": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_boundary_crossing(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT boundary_mode, traversable
            FROM live_boundary_crossing
            ORDER BY boundary_mode, traversable
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except membership.RoomMembershipError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _crossed(result: dict[str, object]) -> None:
    assert result["traversable"] is True
    assert result["stored"] is False
    assert result["owner_moved"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "boundary_mode" not in result
    assert "portal_valid" not in result
    assert "adjacency_only" not in result


def _closed_stays_off(dumped: str) -> None:
    assert "visible_non_colliding" not in dumped
    assert "invisible_colliding" not in dumped
    assert "portal_valid" not in dumped
    assert "adjacency" not in dumped
    assert "solid" not in dumped


def test_a_passable_side_records_the_mode() -> None:
    conn = _private()
    created = _store(conn)
    _crossed(created)
    assert _tables(conn) == ["live_boundary_crossing"]
    assert "live_room_membership" not in _tables(conn)
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_boundary_crossing)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "portal" not in lowered
        assert "adjacency" not in lowered
        assert "owner" not in lowered
        assert "target" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, adjacency_only=True)
    _crossed(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    portal = _store(conn, boundary_mode="portal", portal_valid=True)
    _crossed(portal)
    assert _rows(conn) == [PASSABLE_ROW, PORTAL_ROW]
    dumped = _dump(conn)
    assert "passable" in dumped
    assert "portal" in dumped
    _closed_stays_off(dumped)


def test_a_refused_crossing_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("not_traversable", {"boundary_mode": "solid"}),
        ("not_traversable", {"boundary_mode": "visible_non_colliding"}),
        ("not_traversable", {"boundary_mode": "invisible_colliding"}),
        ("not_traversable", {"boundary_mode": "portal"}),
        ("not_traversable", {"boundary_mode": "portal", "portal_valid": False}),
        (
            "not_traversable",
            {
                "boundary_mode": "portal",
                "portal_valid": True,
                "adjacency_only": True,
            },
        ),
        ("bad_boundary", {"boundary_mode": "open"}),
        ("bad_boundary", {"boundary_mode": ""}),
        ("bad_boundary", {"boundary_mode": None}),
        ("bad_boundary", {"boundary_mode": 7}),
        ("holds_sol", {"holds_sol": True}),
        (
            "writes_balance",
            {"writes_balance": True, "boundary_mode": "portal", "portal_valid": True},
        ),
        (
            "routes_sol",
            {"routes_sol": True, "boundary_mode": "passable", "adjacency_only": True},
        ),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    assert "passable" not in dumped
    assert "portal" not in dumped
    _closed_stays_off(dumped)

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "not_traversable", boundary_mode="solid")
    _refuses(
        conn,
        "not_traversable",
        boundary_mode="portal",
        portal_valid=True,
        adjacency_only=True,
    )
    _refuses(conn, "bad_boundary", boundary_mode="open")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert "solid" not in _dump(conn)
    assert conn.total_changes == changes
    assert (
        conn.execute("SELECT COUNT(*) FROM live_boundary_crossing").fetchone()[0] == 0
    )


def test_a_different_traversable_fact_leaves_the_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_boundary_crossing (
            boundary_mode, traversable
        ) VALUES ('passable', 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    _refuses(conn, "history_rewrite", adjacency_only=True)
    _refuses(conn, "not_traversable", boundary_mode="solid")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "bad_boundary", boundary_mode="open")
    assert _dump(conn) == before
    assert "solid" not in _dump(conn)
    assert "portal" not in _dump(conn)
    assert conn.total_changes == changes
    assert _rows(conn) == [("passable", 0)]
    portal = _store(conn, boundary_mode="portal", portal_valid=True)
    _crossed(portal)
    assert _rows(conn) == [("passable", 0), PORTAL_ROW]


def test_a_flag_that_is_not_a_bool_writes_nothing() -> None:
    conn = _private()
    original = live.check_boundary_crossing

    def not_a_bool(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["traversable"] = "yes"
        return result

    live.check_boundary_crossing = not_a_bool
    try:
        created = _store(conn)
    finally:
        live.check_boundary_crossing = original
    assert created["traversable"] == "yes"
    assert created["stored"] is False
    assert created["owner_moved"] is False
    assert _tables(conn) == []
    dumped = _dump(conn)
    assert "passable" not in dumped
    assert "portal" not in dumped


def test_a_mode_that_is_not_a_string_writes_nothing() -> None:
    conn = _private()
    original = live.check_boundary_crossing

    def accept(**kwargs: object) -> dict[str, object]:
        return original(boundary_mode="passable")

    live.check_boundary_crossing = accept
    try:
        created = _store(conn, boundary_mode=7)
    finally:
        live.check_boundary_crossing = original
    assert created["traversable"] is True
    assert created["stored"] is False
    assert _tables(conn) == []
    assert "passable" not in _dump(conn)


def test_a_closed_crossing_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_boundary_crossing

    def closed(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["traversable"] = False
        return result

    live.check_boundary_crossing = closed
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_boundary_crossing = original

    kept = _store(conn)
    _crossed(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_boundary_crossing = closed
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [PASSABLE_ROW]
        _closed_stays_off(_dump(conn))
    finally:
        live.check_boundary_crossing = original


def test_a_moved_owner_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_boundary_crossing

    def moved(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["owner_moved"] = True
        return result

    live.check_boundary_crossing = moved
    try:
        _refuses(conn, "history_rewrite", boundary_mode="portal", portal_valid=True)
        assert _tables(conn) == []
    finally:
        live.check_boundary_crossing = original

    kept = _store(conn, boundary_mode="portal", portal_valid=True)
    _crossed(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_boundary_crossing = moved
    try:
        _refuses(conn, "history_rewrite", boundary_mode="portal", portal_valid=True)
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [PORTAL_ROW]
    finally:
        live.check_boundary_crossing = original


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "not_traversable", boundary_mode="solid")
    assert "live_boundary_crossing" not in _tables(conn)
    kept = _store(conn)
    _crossed(kept)
    assert _rows(conn) == [PASSABLE_ROW]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_boundary_crossing SET traversable = 0",
        "DELETE FROM live_boundary_crossing",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_boundary_crossing_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_boundary_crossing(conn, "passable")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("boundary_crossing")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_boundary_crossing.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "DELETE FROM live_" not in source
    assert "sprawl_live_room_membership" not in source
    assert "check_room_membership" not in source
    assert "check_room_authoring" not in source
    assert "not_traversable" not in source
    assert "bad_boundary" not in source
    assert "balance INTEGER" not in source
    assert "fee INTEGER" not in source
    assert "writes_balance INTEGER" not in source
    assert "lamports" not in source
    assert "portal_valid INTEGER" not in source
    assert "adjacency INTEGER" not in source
    assert "owner_moved INTEGER" not in source
    body = source.split("CREATE TABLE", 1)[1].split("INSERT INTO", 1)[0]
    assert "portal_valid" not in body
    assert "adjacency" not in body
    assert "owner" not in body
    assert "target" not in body
