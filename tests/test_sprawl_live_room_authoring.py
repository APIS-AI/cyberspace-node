from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_room_authoring as live  # noqa: E402
import sprawl_room_membership as membership  # noqa: E402


COLUMNS = ["stored", "owner_moved"]

KEPT = (0, 0)

WEST = {"room_id": "author-west", "min": [0, 0, 0], "max": [4, 4, 4]}
EAST = {"room_id": "author-east", "min": [4, 0, 0], "max": [8, 4, 4]}
OVERLAP = {"room_id": "author-overlap", "min": [1, 0, 0], "max": [5, 4, 4]}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-room-authoring-")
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
        "rooms": [WEST, EAST],
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_room_authoring(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT stored, owner_moved
            FROM live_room_authoring
            ORDER BY stored, owner_moved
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


def _quiet(result: dict[str, object]) -> None:
    assert result["stored"] is False
    assert result["owner_moved"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "room_id" not in result
    assert "min" not in result
    assert "max" not in result


def test_a_shared_face_records_that_nothing_was_stored() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_room_authoring"]
    assert "live_parcel_boundary_edit" not in _tables(conn)
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_room_authoring)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "room" not in lowered
        assert "min" not in lowered
        assert "max" not in lowered
        assert "cuboid" not in lowered
        assert "geometry" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert (
        conn.execute("SELECT COUNT(*) FROM live_room_authoring").fetchone()[0] == 1
    )
    assert _rows(conn) == [KEPT]
    dumped = _dump(conn)
    assert "author-west" not in dumped
    assert "author-east" not in dumped
    assert "author-overlap" not in dumped


def test_another_valid_layout_does_not_write_again() -> None:
    conn = _private()
    opened = _store(conn, rooms=[])
    _quiet(opened)
    assert _rows(conn) == [KEPT]
    before = _dump(conn)
    changes = conn.total_changes
    single = _store(conn, rooms=[WEST])
    _quiet(single)
    floated = {
        "room_id": "author-float",
        "min": [0.0, 0.0, 0.0],
        "max": [2.5, 2.5, 2.5],
    }
    neighbor = {
        "room_id": "author-neighbor",
        "min": [2.5, 0.0, 0.0],
        "max": [5.0, 2.5, 2.5],
    }
    shared = _store(conn, rooms=[floated, neighbor])
    _quiet(shared)
    _refuses(conn, "overlap", rooms=[WEST, OVERLAP])
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [KEPT]
    dumped = _dump(conn)
    assert "author-west" not in dumped
    assert "author-float" not in dumped
    assert "author-neighbor" not in dumped
    assert "2.5" not in dumped


def test_a_refused_authoring_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("overlap", {"rooms": [WEST, OVERLAP]}),
        ("bad_room", {"rooms": "author-unstored"}),
        ("bad_room", {"rooms": None}),
        ("bad_room", {"rooms": {"room_id": "author-unstored"}}),
        (
            "bad_room",
            {"rooms": [{"min": [0, 0, 0], "max": [1, 1, 1]}]},
        ),
        (
            "bad_room",
            {"rooms": [{"room_id": "", "min": [0, 0, 0], "max": [1, 1, 1]}]},
        ),
        (
            "bad_room",
            {"rooms": [{"room_id": "author-flat", "min": [0, 0, 0], "max": [1, 1, 0]}]},
        ),
        (
            "bad_room",
            {
                "rooms": [
                    {"room_id": "author-backwards", "min": [2, 0, 0], "max": [1, 1, 1]}
                ]
            },
        ),
        ("holds_sol", {"holds_sol": True, "rooms": []}),
        ("writes_balance", {"writes_balance": True, "rooms": [WEST]}),
        ("routes_sol", {"routes_sol": True, "rooms": [WEST, EAST]}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    assert "author-unstored" not in dumped
    assert "author-flat" not in dumped
    assert "author-backwards" not in dumped
    assert "author-overlap" not in dumped

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "overlap", rooms=[WEST, OVERLAP])
    _refuses(conn, "bad_room", rooms="author-unstored")
    _refuses(conn, "holds_sol", holds_sol=True, rooms=[])
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert "author-unstored" not in _dump(conn)
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_room_authoring").fetchone()[0] == 0


def test_a_different_fact_leaves_the_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_room_authoring (stored, owner_moved) VALUES
            (1, 0),
            (0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    _refuses(conn, "history_rewrite", rooms=[])
    _refuses(conn, "history_rewrite", rooms=[WEST])
    _refuses(conn, "overlap", rooms=[WEST, OVERLAP])
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "bad_room", rooms="author-unstored")
    assert _dump(conn) == before
    assert "author-unstored" not in _dump(conn)
    assert "author-west" not in _dump(conn)
    assert conn.total_changes == changes
    assert _rows(conn) == [(0, 1), (1, 0)]


def test_a_flag_that_is_not_a_bool_writes_nothing() -> None:
    conn = _private()
    original = live.check_room_authoring

    def not_a_bool(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "no"
        return result

    live.check_room_authoring = not_a_bool
    try:
        created = _store(conn, rooms=[])
    finally:
        live.check_room_authoring = original
    assert created["stored"] == "no"
    assert created["owner_moved"] is False
    assert _tables(conn) == []
    dumped = _dump(conn)
    assert "author-west" not in dumped
    assert "author-east" not in dumped


def test_a_moved_owner_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_room_authoring

    def moved(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["owner_moved"] = True
        return result

    live.check_room_authoring = moved
    try:
        _refuses(conn, "history_rewrite", rooms=[])
        assert _tables(conn) == []
    finally:
        live.check_room_authoring = original

    kept = _store(conn, rooms=[WEST])
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_room_authoring = moved
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [KEPT]
        assert "author-west" not in _dump(conn)
    finally:
        live.check_room_authoring = original


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "overlap", rooms=[WEST, OVERLAP])
    assert "live_room_authoring" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [KEPT]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_room_authoring SET owner_moved = 1",
        "DELETE FROM live_room_authoring",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_room_authoring_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_room_authoring(conn, [WEST, EAST])  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("room_authoring")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_room_authoring.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "DELETE FROM live_" not in source
    assert "sprawl_live_parcel_boundary_edit" not in source
    assert "check_parcel_boundary_edit" not in source
    assert "check_room_membership" not in source
    assert "check_boundary_crossing" not in source
    assert "bad_room" not in source
    assert "balance INTEGER" not in source
    assert "fee INTEGER" not in source
    assert "writes_balance INTEGER" not in source
    assert "room_id" not in source
    assert "lamports" not in source
    assert "listed_by_node" not in source
