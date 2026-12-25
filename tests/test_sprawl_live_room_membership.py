from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_room_membership as live  # noqa: E402
import sprawl_room_membership as membership  # noqa: E402


COLUMNS = ["room_id", "home_fallback", "outside_room", "ejected"]

NODE_MIN = [0, 0, 0]
NODE_MAX = [10, 10, 10]

WEST = {"room_id": "member-west", "min": [0, 0, 0], "max": [2, 2, 2]}
EAST = {"room_id": "member-east", "min": [2, 0, 0], "max": [4, 2, 2]}
OVERLAP = {"room_id": "member-overlap", "min": [1, 0, 0], "max": [3, 2, 2]}

WEST_ROW = ('"member-west"', 0, 0, 0)
EAST_ROW = ('"member-east"', 0, 0, 0)
OUTSIDE_ROW = ("null", 0, 1, 0)
HOME_ROW = ("null", 1, 0, 0)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-room-membership-")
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
        "point": [1, 1, 1],
        "rooms": [WEST, EAST],
        "node_min": NODE_MIN,
        "node_max": NODE_MAX,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_room_membership(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT room_id, home_fallback, outside_room, ejected
            FROM live_room_membership
            ORDER BY room_id, home_fallback, outside_room, ejected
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


def _placed(result: dict[str, object], room_id: str | None, *, home: bool, outside: bool) -> None:
    assert result["room_id"] == room_id
    assert result["home_fallback"] is home
    assert result["outside_room"] is outside
    assert result["ejected"] is False
    assert result["stored"] is False
    assert result["owner_moved"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "point" not in result
    assert "min" not in result
    assert "max" not in result
    assert "rooms" not in result
    assert "node_min" not in result
    assert "node_max" not in result


def _geometry_stays_off(dumped: str) -> None:
    assert "[1, 1, 1]" not in dumped
    assert "[2, 1, 1]" not in dumped
    assert "[5, 1, 1]" not in dumped
    assert "[-1, 1, 1]" not in dumped
    assert "10, 10, 10" not in dumped
    assert "member-overlap" not in dumped


def test_a_point_in_one_room_records_that_room() -> None:
    conn = _private()
    created = _store(conn)
    _placed(created, "member-west", home=False, outside=False)
    assert _tables(conn) == ["live_room_membership"]
    assert "live_room_authoring" not in _tables(conn)
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_room_membership)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "point" not in lowered
        assert "min" not in lowered
        assert "max" not in lowered
        assert "cuboid" not in lowered
        assert "geometry" not in lowered
        assert "node" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, point=[0, 0, 0])
    _placed(again, "member-west", home=False, outside=False)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    face = _store(conn, point=[2, 1, 1])
    _placed(face, "member-east", home=False, outside=False)
    assert _rows(conn) == [EAST_ROW, WEST_ROW]
    dumped = _dump(conn)
    assert '"member-west"' in dumped
    assert '"member-east"' in dumped
    _geometry_stays_off(dumped)


def test_open_space_and_home_are_separate_rows() -> None:
    conn = _private()
    opened = _store(conn, point=[5, 1, 1])
    _placed(opened, None, home=False, outside=True)
    assert _rows(conn) == [OUTSIDE_ROW]
    before = _dump(conn)
    changes = conn.total_changes
    empty = _store(conn, point=[0, 0, 0], rooms=[])
    _placed(empty, None, home=False, outside=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    home = _store(conn, point=[-1, 1, 1])
    _placed(home, None, home=True, outside=False)
    edge = _store(conn, point=[10, 1, 1])
    _placed(edge, None, home=True, outside=False)
    assert _rows(conn) == [OUTSIDE_ROW, HOME_ROW]
    dumped = _dump(conn)
    _geometry_stays_off(dumped)
    assert "member-west" not in dumped
    assert "member-east" not in dumped


def test_a_refused_membership_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("ambiguous", {"rooms": [WEST, OVERLAP]}),
        ("bad_room", {"point": "member-unstored"}),
        ("bad_room", {"point": None}),
        ("bad_room", {"point": [1, 1]}),
        ("bad_room", {"point": [1, "a", 1]}),
        ("bad_room", {"rooms": "member-unstored"}),
        ("bad_room", {"rooms": None}),
        ("bad_room", {"rooms": {"room_id": "member-unstored"}}),
        ("bad_room", {"rooms": [{"min": [0, 0, 0], "max": [1, 1, 1]}]}),
        (
            "bad_room",
            {"rooms": [{"room_id": "", "min": [0, 0, 0], "max": [1, 1, 1]}]},
        ),
        (
            "bad_room",
            {"rooms": [{"room_id": "member-flat", "min": [0, 0, 0], "max": [1, 1, 0]}]},
        ),
        ("bad_room", {"node_min": None}),
        ("bad_room", {"node_max": [10, 10]}),
        ("bad_room", {"node_min": [0, 0, 0], "node_max": [10, 10, 0]}),
        ("bad_room", {"node_min": [10, 0, 0], "node_max": [0, 10, 10]}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True, "point": [5, 1, 1]}),
        ("routes_sol", {"routes_sol": True, "point": [-1, 1, 1]}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    assert "member-unstored" not in dumped
    assert "member-flat" not in dumped
    assert "member-overlap" not in dumped
    assert "member-west" not in dumped

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "ambiguous", rooms=[WEST, OVERLAP])
    _refuses(conn, "bad_room", point="member-unstored")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert "member-unstored" not in _dump(conn)
    assert conn.total_changes == changes
    assert (
        conn.execute("SELECT COUNT(*) FROM live_room_membership").fetchone()[0] == 0
    )


def test_a_different_ejected_fact_leaves_the_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_room_membership (
            room_id, home_fallback, outside_room, ejected
        ) VALUES ('"member-west"', 0, 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    _refuses(conn, "history_rewrite", point=[0, 1, 1])
    _refuses(conn, "ambiguous", rooms=[WEST, OVERLAP])
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "bad_room", point="member-unstored")
    assert _dump(conn) == before
    assert "member-unstored" not in _dump(conn)
    assert "member-overlap" not in _dump(conn)
    assert conn.total_changes == changes
    assert _rows(conn) == [('"member-west"', 0, 0, 1)]


def test_a_flag_that_is_not_a_bool_writes_nothing() -> None:
    conn = _private()
    original = live.check_room_membership

    def not_a_bool(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["home_fallback"] = "no"
        return result

    live.check_room_membership = not_a_bool
    try:
        created = _store(conn)
    finally:
        live.check_room_membership = original
    assert created["home_fallback"] == "no"
    assert created["room_id"] == "member-west"
    assert created["ejected"] is False
    assert _tables(conn) == []
    dumped = _dump(conn)
    assert "member-west" not in dumped
    assert "member-east" not in dumped


def test_a_room_id_that_is_not_a_string_writes_nothing() -> None:
    conn = _private()
    original = live.check_room_membership

    def not_a_string(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["room_id"] = 7
        return result

    live.check_room_membership = not_a_string
    try:
        created = _store(conn)
    finally:
        live.check_room_membership = original
    assert created["room_id"] == 7
    assert created["ejected"] is False
    assert _tables(conn) == []
    assert "member-west" not in _dump(conn)


def test_an_ejection_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_room_membership

    def ejected(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["ejected"] = True
        return result

    live.check_room_membership = ejected
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_room_membership = original

    kept = _store(conn)
    _placed(kept, "member-west", home=False, outside=False)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_room_membership = ejected
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [WEST_ROW]
        _geometry_stays_off(_dump(conn))
    finally:
        live.check_room_membership = original


def test_a_moved_owner_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_room_membership

    def moved(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["owner_moved"] = True
        return result

    live.check_room_membership = moved
    try:
        _refuses(conn, "history_rewrite", point=[5, 1, 1])
        assert _tables(conn) == []
    finally:
        live.check_room_membership = original

    kept = _store(conn, point=[5, 1, 1])
    _placed(kept, None, home=False, outside=True)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_room_membership = moved
    try:
        _refuses(conn, "history_rewrite", point=[5, 1, 1])
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [OUTSIDE_ROW]
    finally:
        live.check_room_membership = original


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "ambiguous", rooms=[WEST, OVERLAP])
    assert "live_room_membership" not in _tables(conn)
    kept = _store(conn)
    _placed(kept, "member-west", home=False, outside=False)
    assert _rows(conn) == [WEST_ROW]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_room_membership SET ejected = 1",
        "DELETE FROM live_room_membership",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_room_membership_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_room_membership(conn, [1, 1, 1], [WEST, EAST])  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("room_membership")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_room_membership.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "DELETE FROM live_" not in source
    assert "sprawl_live_room_authoring" not in source
    assert "check_room_authoring" not in source
    assert "check_boundary_crossing" not in source
    assert "bad_room" not in source
    assert "ambiguous" not in source
    assert "balance INTEGER" not in source
    assert "fee INTEGER" not in source
    assert "writes_balance INTEGER" not in source
    assert "lamports" not in source
    assert "point TEXT" not in source
    assert "min INTEGER" not in source
    assert "max INTEGER" not in source
    body = source.split("CREATE TABLE", 1)[1].split("INSERT INTO", 1)[0]
    assert "point" not in body
    assert "min" not in body
    assert "max" not in body
    assert "cuboid" not in body
    assert "node" not in body
