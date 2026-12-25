from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_movement_state as live  # noqa: E402
import sprawl_movement_state as movement  # noqa: E402


COLUMNS = [
    "node_id",
    "position_x_kind",
    "position_x_text",
    "position_y_kind",
    "position_y_text",
    "position_z_kind",
    "position_z_text",
    "room_open",
    "current_room_id",
    "moved_kind",
    "moved_text",
    "readable",
]

ROOM = (
    "node-1",
    "int",
    "1",
    "int",
    "2",
    "int",
    "3",
    0,
    "room-9",
    "text",
    "2026-10-06T00:00:00Z",
    1,
)
OPEN = (
    "node-1",
    "int",
    "0",
    "float",
    "0.0",
    "int",
    "0",
    1,
    "",
    "text",
    "2026-10-06T00:00:00Z",
    1,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-movement-state-")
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
        "node_id": "node-1",
        "position_x": 1,
        "position_y": 2,
        "position_z": 3,
        "current_room_id": "room-9",
        "last_movement_at": "2026-10-06T00:00:00Z",
        "derived_from_geometry": True,
        "ui_cached": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_movement_state(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT node_id,
                   position_x_kind, position_x_text,
                   position_y_kind, position_y_text,
                   position_z_kind, position_z_text,
                   room_open, current_room_id,
                   moved_kind, moved_text,
                   readable
            FROM live_movement_state
            ORDER BY node_id, room_open, current_room_id,
                     position_x_text, position_y_text, position_z_text,
                     moved_kind, moved_text
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except movement.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result["kind"] == "movement_state"
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "signature" not in result
    assert "balance" not in result


def _stays_off(dumped: str) -> None:
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "spatial_positions" not in dumped
    assert "ui_cached" not in dumped
    assert "derived_from_geometry" not in dumped


def test_a_reading_records_the_room_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert created["node_id"] == "node-1"
    assert created["position_x"] == 1
    assert created["position_y"] == 2
    assert created["position_z"] == 3
    assert created["current_room_id"] == "room-9"
    assert created["last_movement_at"] == "2026-10-06T00:00:00Z"
    assert _tables(conn) == ["live_movement_state"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_movement_state)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "signature" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "ui_cache", ui_cached=True)
    _refuses(conn, "not_authoritative", derived_from_geometry=False)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "id_missing", node_id="")
    _refuses(conn, "id_missing", position_x=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    opened = _store(
        conn,
        current_room_id=None,
        position_x=0,
        position_y=0.0,
        position_z=0,
    )
    _quiet(opened)
    assert opened["current_room_id"] is None
    assert opened["position_x"] == 0
    assert opened["position_y"] == 0.0
    assert opened["position_z"] == 0
    blank = _store(conn, current_room_id="")
    _quiet(blank)
    assert blank["current_room_id"] == ""
    counted = _store(conn, last_movement_at=7)
    _quiet(counted)
    assert counted["last_movement_at"] == 7
    fraction = _store(conn, last_movement_at=7.5)
    _quiet(fraction)
    assert fraction["last_movement_at"] == 7.5
    other = _store(conn, node_id="node-2", position_x=8)
    _quiet(other)
    assert other["node_id"] == "node-2"
    assert other["position_x"] == 8
    assert _rows(conn) == [
        (
            "node-1",
            "int",
            "1",
            "int",
            "2",
            "int",
            "3",
            0,
            "",
            "text",
            "2026-10-06T00:00:00Z",
            1,
        ),
        (
            "node-1",
            "int",
            "1",
            "int",
            "2",
            "int",
            "3",
            0,
            "room-9",
            "float",
            "7.5",
            1,
        ),
        (
            "node-1",
            "int",
            "1",
            "int",
            "2",
            "int",
            "3",
            0,
            "room-9",
            "int",
            "7",
            1,
        ),
        ROOM,
        OPEN,
        (
            "node-2",
            "int",
            "8",
            "int",
            "2",
            "int",
            "3",
            0,
            "room-9",
            "text",
            "2026-10-06T00:00:00Z",
            1,
        ),
    ]
    _stays_off(_dump(conn))


def test_a_refused_reading_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("id_missing", {"node_id": None}),
        ("id_missing", {"node_id": ""}),
        ("id_missing", {"position_x": None}),
        ("id_missing", {"position_y": None}),
        ("id_missing", {"position_z": ""}),
        ("id_missing", {"position_x": True}),
        ("id_missing", {"last_movement_at": None}),
        ("id_missing", {"last_movement_at": ""}),
        ("id_missing", {"last_movement_at": True}),
        ("id_missing", {"current_room_id": 4}),
        ("ui_cache", {"ui_cached": True}),
        ("not_authoritative", {"derived_from_geometry": False}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    assert "node-1" not in dumped
    _stays_off(dumped)

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "ui_cache", ui_cached=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "id_missing", node_id="")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_movement_state").fetchone()[0] == 0


def test_a_result_that_is_not_a_reading_writes_nothing() -> None:
    original = live.check_movement_state
    conn = _private()

    def not_a_number(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["position_x"] = "east"
        return result

    live.check_movement_state = not_a_number
    try:
        created = _store(conn)
    finally:
        live.check_movement_state = original
    assert created["position_x"] == "east"
    assert created["stored"] is False
    assert _tables(conn) == []

    def missing_room(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["current_room_id"]
        return result

    live.check_movement_state = missing_room
    try:
        created = _store(conn)
    finally:
        live.check_movement_state = original
    assert "current_room_id" not in created
    assert _tables(conn) == []

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "move_intent"
        return result

    live.check_movement_state = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_movement_state = original
    assert created["kind"] == "move_intent"
    assert _tables(conn) == []
    assert "node-1" not in _dump(conn)
    _stays_off(_dump(conn))


def test_a_flag_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_movement_state
    for field in ("readable", "stored", "holds_sol"):
        conn = _private()

        def not_a_bool(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = "yes"
            return result

        live.check_movement_state = not_a_bool
        try:
            created = _store(conn)
        finally:
            live.check_movement_state = original
        assert created[field] == "yes"
        assert _tables(conn) == []
        dumped = _dump(conn)
        assert "node-1" not in dumped
        _stays_off(dumped)


def test_a_stored_or_unreadable_claim_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_movement_state

    def claimed_stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_movement_state = claimed_stored
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_movement_state = original

    def claimed_hidden(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_movement_state = claimed_hidden
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_movement_state = original

    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_movement_state = claimed_stored
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [ROOM]
    finally:
        live.check_movement_state = original


def test_a_changed_readable_bit_leaves_the_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_movement_state (
            node_id,
            position_x_kind, position_x_text,
            position_y_kind, position_y_text,
            position_z_kind, position_z_text,
            room_open, current_room_id,
            moved_kind, moved_text,
            readable
        ) VALUES (
            'node-1', 'int', '1', 'int', '2', 'int', '3',
            0, 'room-9', 'text', '2026-10-06T00:00:00Z', 0
        )
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    _refuses(conn, "ui_cache", ui_cached=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    saved = (
        "node-1",
        "int",
        "1",
        "int",
        "2",
        "int",
        "3",
        0,
        "room-9",
        "text",
        "2026-10-06T00:00:00Z",
        0,
    )
    assert _rows(conn) == [saved]
    other = _store(conn, position_z=4)
    _quiet(other)
    assert _rows(conn) == [
        saved,
        (
            "node-1",
            "int",
            "1",
            "int",
            "2",
            "int",
            "4",
            0,
            "room-9",
            "text",
            "2026-10-06T00:00:00Z",
            1,
        ),
    ]
    _stays_off(_dump(conn))


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "ui_cache", ui_cached=True)
    assert "live_movement_state" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [ROOM]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_movement_state SET readable = 0",
        "DELETE FROM live_movement_state",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_movement_state_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_movement_state(conn, "node-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("movement")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_movement_state.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "sprawl_node_runtime" not in source
    assert "spatial_positions" not in source


def test_a_repeat_matches_when_the_connection_returns_rows() -> None:
    conn = _private()
    conn.row_factory = sqlite3.Row
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    assert again["current_room_id"] == "room-9"
    assert _dump(conn) == before
    assert conn.total_changes == changes
