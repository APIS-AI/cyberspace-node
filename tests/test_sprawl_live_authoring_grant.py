from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_authoring_grant as grants  # noqa: E402
import sprawl_live_authoring_grant as live  # noqa: E402


COLUMNS = [
    "action",
    "field",
    "retire",
    "geometry_changed",
    "moves_hold",
]

CREATE = ("room.create", "", "", 0, 0)
EDIT = ("room.edit", "move", "", 0, 0)
RETIRE = ("room.delete", "", "archive", 0, 0)
PLACE = ("portal.place", "", "", 0, 0)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-authoring-grant-")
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
        "action": "room.create",
        "permissions": ["room.create"],
        "field": None,
        "retire": None,
        "receiving_room_edit": False,
        "only_possession": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "moves_hold": False,
    }
    body.update(overrides)
    return live.store_authoring_grant(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT action, field, retire, geometry_changed, moves_hold
            FROM live_authoring_grant
            ORDER BY action, field, retire
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except grants.AuthoringError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result["stored"] is False
    assert result["geometry_changed"] is False
    assert result["moves_hold"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "signature" not in result
    assert "balance" not in result
    assert "permissions" not in result


def _stays_off(dumped: str) -> None:
    assert "author-possession-key" not in dumped
    assert "author-room-move" not in dumped
    assert "author-shape-bad" not in dumped
    assert "portal.create" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped


def test_a_grant_records_that_geometry_stays() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert created["action"] == "room.create"
    assert created["field"] is None
    assert created["retire"] is None
    assert _tables(conn) == ["live_authoring_grant"]
    assert "live_plugin_policy" not in _tables(conn)
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_authoring_grant)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "signature" not in lowered
        assert "permission" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    assert again["action"] == "room.create"
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(
        conn,
        "possession_insufficient",
        action="portal.place",
        permissions=["author-possession-key"],
        receiving_room_edit=True,
        only_possession=True,
    )
    _refuses(
        conn,
        "bad_action",
        action="author-room-move",
        permissions=["room.edit"],
    )
    _refuses(
        conn,
        "bad_field",
        action="room.edit",
        permissions=["room.edit"],
        field="author-shape-bad",
    )
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    edited = _store(
        conn,
        action="room.edit",
        permissions=["room.edit"],
        field="move",
    )
    _quiet(edited)
    assert edited["field"] == "move"
    assert edited["geometry_changed"] is False
    retired = _store(
        conn,
        action="room.delete",
        permissions=["room.delete"],
        retire="archive",
    )
    _quiet(retired)
    assert retired["retire"] == "archive"
    placed = _store(
        conn,
        action="portal.place",
        permissions=["portal.edit"],
        receiving_room_edit=True,
    )
    _quiet(placed)
    assert placed["action"] == "portal.place"
    assert placed["geometry_changed"] is False
    repeat_edit = _store(
        conn,
        action="room.edit",
        permissions=["room.edit"],
        field="move",
    )
    _quiet(repeat_edit)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "moves_hold", moves_hold=True)
    assert _rows(conn) == [PLACE, CREATE, RETIRE, EDIT]
    dumped = _dump(conn)
    assert "room.create" in dumped
    assert "portal.place" in dumped
    _stays_off(dumped)


def test_a_refused_grant_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("bad_action", {"action": "author-room-move", "permissions": ["room.edit"]}),
        ("bad_action", {"action": ""}),
        ("bad_field", {"action": "room.edit", "permissions": ["room.edit"], "field": "author-shape-bad"}),
        ("needs_room_edit", {"action": "portal.place", "permissions": ["portal.create"], "receiving_room_edit": False}),
        (
            "possession_insufficient",
            {
                "action": "portal.place",
                "permissions": ["author-possession-key"],
                "receiving_room_edit": True,
                "only_possession": True,
            },
        ),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
        ("moves_hold", {"moves_hold": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    assert "room.create" not in dumped
    _stays_off(dumped)

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "possession_insufficient", action="portal.place", permissions=["author-possession-key"], receiving_room_edit=True, only_possession=True)
    _refuses(conn, "bad_action", action="author-room-move", permissions=["room.edit"])
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "moves_hold", moves_hold=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_authoring_grant").fetchone()[0] == 0


def test_a_different_geometry_or_hold_fact_leaves_the_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_authoring_grant (
            action, field, retire, geometry_changed, moves_hold
        ) VALUES ('room.create', '', '', 1, 0)
        """
    )
    conn.execute(
        """
        INSERT INTO live_authoring_grant (
            action, field, retire, geometry_changed, moves_hold
        ) VALUES ('room.edit', 'move', '', 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    _refuses(
        conn,
        "history_rewrite",
        action="room.edit",
        permissions=["room.edit"],
        field="move",
    )
    _refuses(
        conn,
        "possession_insufficient",
        action="portal.place",
        permissions=["author-possession-key"],
        receiving_room_edit=True,
        only_possession=True,
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [
        ("room.create", "", "", 1, 0),
        ("room.edit", "move", "", 0, 1),
    ]
    other = _store(
        conn,
        action="room.delete",
        permissions=["room.delete"],
        retire="complete",
    )
    _quiet(other)
    assert other["retire"] == "complete"
    assert _rows(conn) == [
        ("room.create", "", "", 1, 0),
        ("room.delete", "", "complete", 0, 0),
        ("room.edit", "move", "", 0, 1),
    ]
    _stays_off(_dump(conn))


def test_a_flag_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_authoring_grant
    for field in ("geometry_changed", "moves_hold", "stored"):
        conn = _private()

        def not_a_bool(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = "yes"
            return result

        live.check_authoring_grant = not_a_bool
        try:
            created = _store(conn)
        finally:
            live.check_authoring_grant = original
        assert created[field] == "yes"
        assert created["stored"] is False or field == "stored"
        assert _tables(conn) == []
        dumped = _dump(conn)
        assert "room.create" not in dumped
        _stays_off(dumped)


def test_a_recorded_string_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_authoring_grant
    conn = _private()

    def not_text(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["action"] = 7
        return result

    live.check_authoring_grant = not_text
    try:
        created = _store(conn)
    finally:
        live.check_authoring_grant = original
    assert created["action"] == 7
    assert created["stored"] is False
    assert _tables(conn) == []

    conn = _private()

    def bad_field(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["field"] = "author-shape-bad"
        return result

    live.check_authoring_grant = bad_field
    try:
        created = _store(conn, action="room.edit", permissions=["room.edit"], field="move")
    finally:
        live.check_authoring_grant = original
    assert created["field"] == "author-shape-bad"
    assert _tables(conn) == []
    assert "author-shape-bad" not in _dump(conn)


def test_a_changed_geometry_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_authoring_grant

    def changed(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["geometry_changed"] = True
        return result

    live.check_authoring_grant = changed
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_authoring_grant = original

    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_authoring_grant = changed
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [CREATE]
    finally:
        live.check_authoring_grant = original


def test_a_moved_hold_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_authoring_grant

    def moved(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["moves_hold"] = True
        return result

    live.check_authoring_grant = moved
    try:
        _refuses(conn, "history_rewrite", action="room.edit", permissions=["room.edit"], field="resize")
        assert _tables(conn) == []
    finally:
        live.check_authoring_grant = original

    kept = _store(conn, action="room.edit", permissions=["room.edit"], field="resize")
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_authoring_grant = moved
    try:
        _refuses(conn, "history_rewrite", action="room.edit", permissions=["room.edit"], field="resize")
        assert _dump(conn) == before
        assert conn.total_changes == changes
    finally:
        live.check_authoring_grant = original


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(
        conn,
        "bad_action",
        action="author-room-move",
        permissions=["room.edit"],
    )
    assert "live_authoring_grant" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [CREATE]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_authoring_grant SET geometry_changed = 1",
        "DELETE FROM live_authoring_grant",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_authoring_grant_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_authoring_grant(conn, "room.create")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("authoring")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_authoring_grant.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
