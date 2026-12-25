from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_room_resolution as live  # noqa: E402
import sprawl_room_resolution as resolution  # noqa: E402


COLUMNS = [
    "current_open",
    "current_room_id",
    "prior_open",
    "prior_room_id",
    "room_transition",
    "portal_traversal",
]

INSIDE = (0, "hall", 1, "", 0, 0)
OPEN = (1, "", 1, "", 0, 0)
STAY_PRIOR = (0, "hall", 0, "west", 0, 0)
ORDINARY = (0, "east", 0, "west", 1, 0)
PORTAL = (0, "east", 0, "west", 1, 1)
EMPTY_PRIOR = (0, "hall", 0, "", 0, 0)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-room-resolution-")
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
        "position_inside": True,
        "room_id": "hall",
        "prior_room_id": None,
        "transition": False,
        "transition_kind": "none",
        "overlap": False,
        "derived_from_geometry": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_room_resolution(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT current_open, current_room_id,
                   prior_open, prior_room_id,
                   room_transition, portal_traversal
            FROM live_room_resolution
            ORDER BY current_open, current_room_id,
                     prior_open, prior_room_id,
                     room_transition, portal_traversal
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except resolution.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result["kind"] == "room_resolution"
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "signature" not in result
    assert "balance" not in result
    assert "overlap" not in result
    assert "transition_kind" not in result


def _stays_off(dumped: str) -> None:
    assert "stale" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "overlap" not in dumped
    assert "ui_cache" not in dumped
    assert "live_movement_state" not in dumped
    assert "participant_positions" not in dumped


def test_a_resolution_records_the_room_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert created["current_room_id"] == "hall"
    assert created["prior_room_id"] is None
    assert created["room_transition"] is False
    assert created["portal_traversal"] is False
    assert _tables(conn) == ["live_room_resolution"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_room_resolution)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "signature" not in lowered
        assert "overlap" not in lowered
        assert "geometry" not in lowered
        assert "position" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, overlap=False, derived_from_geometry=True, transition_kind="none")
    _quiet(again)
    assert again["current_room_id"] == "hall"
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "overlap", overlap=True)
    _refuses(conn, "ui_cache", derived_from_geometry=False)
    _refuses(conn, "ui_cache", derived_from_geometry=None)
    _refuses(conn, "bad_transition", transition_kind="warp")
    _refuses(conn, "bad_transition", transition=False, transition_kind="ordinary")
    _refuses(conn, "bad_transition", transition=True, transition_kind="none", prior_room_id="west")
    _refuses(conn, "bad_transition", transition=True, transition_kind="ordinary", prior_room_id="hall")
    _refuses(conn, "bad_transition", transition="yes")
    _refuses(conn, "id_missing", room_id="")
    _refuses(conn, "id_missing", room_id=None)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    opened = _store(conn, position_inside=False, room_id="stale")
    _quiet(opened)
    assert opened["current_room_id"] is None
    assert opened["prior_room_id"] is None
    same_open = _store(conn, position_inside=False, room_id=None)
    _quiet(same_open)
    assert same_open["current_room_id"] is None
    ordinary = _store(
        conn,
        room_id="east",
        prior_room_id="west",
        transition=True,
        transition_kind="ordinary",
    )
    _quiet(ordinary)
    assert ordinary["current_room_id"] == "east"
    assert ordinary["prior_room_id"] == "west"
    assert ordinary["room_transition"] is True
    assert ordinary["portal_traversal"] is False
    portal = _store(
        conn,
        room_id="east",
        prior_room_id="west",
        transition=True,
        transition_kind="portal",
    )
    _quiet(portal)
    assert portal["portal_traversal"] is True
    same_portal = _store(
        conn,
        room_id="east",
        prior_room_id="west",
        transition=True,
        transition_kind="portal",
        overlap=False,
    )
    _quiet(same_portal)
    stayed = _store(conn, prior_room_id="west")
    _quiet(stayed)
    assert stayed["current_room_id"] == "hall"
    assert stayed["prior_room_id"] == "west"
    assert stayed["room_transition"] is False
    assert _rows(conn) == [ORDINARY, PORTAL, STAY_PRIOR, INSIDE, OPEN]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "hall" in dumped
    assert "east" in dumped


def test_an_empty_prior_room_is_not_an_absent_prior_room() -> None:
    conn = _private()
    named = _store(conn, prior_room_id="")
    _quiet(named)
    assert named["prior_room_id"] == ""
    assert named["current_room_id"] == "hall"
    absent = _store(conn, prior_room_id=None)
    _quiet(absent)
    assert absent["prior_room_id"] is None
    assert _rows(conn) == [EMPTY_PRIOR, INSIDE]


def test_a_discarded_room_name_stays_off_the_row() -> None:
    conn = _private()
    opened = _store(conn, position_inside=False, room_id="stale", prior_room_id="west")
    _quiet(opened)
    assert opened["current_room_id"] is None
    assert opened["prior_room_id"] == "west"
    assert "stale" not in _dump(conn)
    assert _rows(conn) == [(1, "", 0, "west", 0, 0)]


def test_a_refused_resolution_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("overlap", {"overlap": True}),
        ("ui_cache", {"derived_from_geometry": False}),
        ("bad_transition", {"transition_kind": "warp"}),
        ("bad_transition", {"transition": True, "transition_kind": "none", "prior_room_id": "west"}),
        ("bad_transition", {"transition": True, "transition_kind": "portal", "prior_room_id": "hall"}),
        ("id_missing", {"room_id": ""}),
        ("id_missing", {"room_id": None}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    assert "hall" not in dumped
    _stays_off(dumped)

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "overlap", overlap=True)
    _refuses(conn, "ui_cache", derived_from_geometry=False)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_room_resolution").fetchone()[0] == 0


def test_a_prior_room_that_is_not_text_writes_nothing() -> None:
    conn = _private()
    for bad in (7, True, 1.5):
        created = _store(conn, prior_room_id=bad)
        _quiet(created)
        assert created["current_room_id"] == "hall"
        assert created["prior_room_id"] == bad
        assert _tables(conn) == []
    dumped = _dump(conn)
    assert "hall" not in dumped
    _stays_off(dumped)


def test_a_result_that_is_not_a_resolution_writes_nothing() -> None:
    original = live.check_room_resolution
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "movement_state"
        return result

    live.check_room_resolution = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_room_resolution = original
    assert created["kind"] == "movement_state"
    assert _tables(conn) == []

    def other_room(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["current_room_id"] = 7
        return result

    live.check_room_resolution = other_room
    try:
        created = _store(conn)
    finally:
        live.check_room_resolution = original
    assert created["current_room_id"] == 7
    assert created["stored"] is False
    assert _tables(conn) == []
    assert "hall" not in _dump(conn)


def test_a_flag_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_room_resolution
    for field in ("room_transition", "portal_traversal", "stored"):
        conn = _private()

        def not_a_bool(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = "yes"
            return result

        live.check_room_resolution = not_a_bool
        try:
            created = _store(conn)
        finally:
            live.check_room_resolution = original
        assert created[field] == "yes"
        assert _tables(conn) == []
        dumped = _dump(conn)
        assert "hall" not in dumped
        _stays_off(dumped)


def test_a_stored_or_balance_claim_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_room_resolution

    def claimed_stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_room_resolution = claimed_stored
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_room_resolution = original

    def claimed_balance(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_room_resolution = claimed_balance
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_room_resolution = original

    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_room_resolution = claimed_stored
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [INSIDE]
    finally:
        live.check_room_resolution = original


def test_a_different_resolution_keeps_its_own_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_room_resolution (
            current_open, current_room_id,
            prior_open, prior_room_id,
            room_transition, portal_traversal
        ) VALUES (0, 'hall', 1, '', 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    created = _store(conn)
    _quiet(created)
    assert _dump(conn) != before
    assert conn.total_changes == changes + 1
    planted = (0, "hall", 1, "", 0, 1)
    assert _rows(conn) == [INSIDE, planted]
    again = _store(conn)
    _quiet(again)
    assert _rows(conn) == [INSIDE, planted]
    _stays_off(_dump(conn))


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "overlap", overlap=True)
    assert "live_room_resolution" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [INSIDE]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_room_resolution SET portal_traversal = 1",
        "DELETE FROM live_room_resolution",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_room_resolution_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_room_resolution(conn, True)  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("resolution")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_room_resolution.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "sprawl_node_runtime" not in source
    assert "participant_positions" not in source


def test_a_repeat_matches_when_the_connection_returns_rows() -> None:
    conn = _private()
    conn.row_factory = sqlite3.Row
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    assert again["current_room_id"] == "hall"
    assert _dump(conn) == before
    assert conn.total_changes == changes
