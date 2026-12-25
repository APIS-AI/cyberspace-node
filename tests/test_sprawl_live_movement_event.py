from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_movement_event as live  # noqa: E402
import sprawl_movement_event as movement  # noqa: E402


COLUMNS = [
    "event_kind",
    "reason",
    "emitted",
    "compact",
]

MOVED = ("position_changed", "", 1, 1)
ROOM = ("room_transition", "", 1, 1)
PORTAL = ("portal_traversal", "", 1, 1)
SHUT = ("move_rejected", "door shut", 1, 1)
BLOCKED = ("move_rejected", "path blocked", 1, 1)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-movement-event-")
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
        "event_kind": "position_changed",
        "reason": None,
        "compact": True,
        "snapshot": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_movement_event(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT event_kind, reason, emitted, compact
            FROM live_movement_event
            ORDER BY event_kind, reason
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
    assert result["kind"] == "movement_event"
    assert result["emitted"] is True
    assert result["compact"] is True
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "signature" not in result
    assert "balance" not in result
    assert "snapshot" not in result


def _stays_off(dumped: str) -> None:
    assert "unused" not in dumped
    assert "snapshot" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_room_resolution" not in dumped
    assert "participant_positions" not in dumped


def test_an_event_records_the_kind_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn, reason="unused")
    _quiet(created)
    assert created["event_kind"] == "position_changed"
    assert "reason" not in created
    assert _tables(conn) == ["live_movement_event"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_movement_event)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "signature" not in lowered
        assert "snapshot" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, reason="unused", snapshot=False, compact=True)
    _quiet(again)
    assert again["event_kind"] == "position_changed"
    assert "reason" not in again
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "bad_event", event_kind="teleport")
    _refuses(conn, "bad_event", event_kind="")
    _refuses(conn, "bad_event", event_kind=None)
    _refuses(conn, "reason_missing", event_kind="move_rejected")
    _refuses(conn, "reason_missing", event_kind="move_rejected", reason="")
    _refuses(conn, "heavy_snapshot", snapshot=True)
    _refuses(conn, "not_compact", compact=False)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    room = _store(conn, event_kind="room_transition", reason="unused")
    _quiet(room)
    assert room["event_kind"] == "room_transition"
    assert "reason" not in room
    portal = _store(conn, event_kind="portal_traversal", reason="")
    _quiet(portal)
    assert portal["event_kind"] == "portal_traversal"
    assert "reason" not in portal
    shut = _store(conn, event_kind="move_rejected", reason="door shut")
    _quiet(shut)
    assert shut["event_kind"] == "move_rejected"
    assert shut["reason"] == "door shut"
    same_shut = _store(conn, event_kind="move_rejected", reason="door shut")
    _quiet(same_shut)
    assert same_shut["reason"] == "door shut"
    blocked = _store(conn, event_kind="move_rejected", reason="path blocked")
    _quiet(blocked)
    assert blocked["reason"] == "path blocked"
    assert _rows(conn) == [SHUT, BLOCKED, PORTAL, MOVED, ROOM]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "position_changed" in dumped
    assert "door shut" in dumped


def test_a_reason_on_a_card_that_is_not_a_rejection_stays_off_the_row() -> None:
    conn = _private()
    room = _store(conn, event_kind="room_transition", reason="unused")
    _quiet(room)
    assert "reason" not in room
    portal = _store(conn, event_kind="portal_traversal", reason="")
    _quiet(portal)
    assert "reason" not in portal
    assert _rows(conn) == [PORTAL, ROOM]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_refused_event_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("bad_event", {"event_kind": "teleport"}),
        ("bad_event", {"event_kind": ""}),
        ("bad_event", {"event_kind": None}),
        ("reason_missing", {"event_kind": "move_rejected", "reason": None}),
        ("reason_missing", {"event_kind": "move_rejected", "reason": ""}),
        ("heavy_snapshot", {"snapshot": True}),
        ("not_compact", {"compact": False}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    assert "position_changed" not in dumped
    _stays_off(dumped)

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_event", event_kind="teleport")
    _refuses(conn, "heavy_snapshot", snapshot=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_movement_event").fetchone()[0] == 0


def test_a_result_that_is_not_an_event_writes_nothing() -> None:
    original = live.check_movement_event
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "room_resolution"
        return result

    live.check_movement_event = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_movement_event = original
    assert created["kind"] == "room_resolution"
    assert _tables(conn) == []

    def other_event(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["event_kind"] = 7
        return result

    live.check_movement_event = other_event
    try:
        created = _store(conn)
    finally:
        live.check_movement_event = original
    assert created["event_kind"] == 7
    assert created["stored"] is False
    assert _tables(conn) == []

    def extra_reason(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["reason"] = "unused"
        return result

    live.check_movement_event = extra_reason
    try:
        created = _store(conn)
    finally:
        live.check_movement_event = original
    assert created["reason"] == "unused"
    assert _tables(conn) == []
    assert "unused" not in _dump(conn)
    assert "position_changed" not in _dump(conn)


def test_a_rejection_reason_that_is_not_text_writes_nothing() -> None:
    original = live.check_movement_event
    conn = _private()

    def not_text(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["reason"] = 7
        return result

    live.check_movement_event = not_text
    try:
        created = _store(conn, event_kind="move_rejected", reason="door shut")
    finally:
        live.check_movement_event = original
    assert created["reason"] == 7
    assert created["stored"] is False
    assert _tables(conn) == []
    assert "door shut" not in _dump(conn)


def test_a_flag_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_movement_event
    for field in ("emitted", "compact", "stored"):
        conn = _private()

        def not_a_bool(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = "yes"
            return result

        live.check_movement_event = not_a_bool
        try:
            created = _store(conn)
        finally:
            live.check_movement_event = original
        assert created[field] == "yes"
        assert _tables(conn) == []
        dumped = _dump(conn)
        assert "position_changed" not in dumped
        _stays_off(dumped)


def test_a_stored_or_balance_claim_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_movement_event

    def claimed_stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_movement_event = claimed_stored
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_movement_event = original

    def claimed_balance(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_movement_event = claimed_balance
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_movement_event = original

    def not_emitted(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["emitted"] = False
        return result

    live.check_movement_event = not_emitted
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_movement_event = original

    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_movement_event = claimed_stored
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [MOVED]
    finally:
        live.check_movement_event = original


def test_a_different_emitted_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_movement_event (
            event_kind, reason, emitted, compact
        ) VALUES ('position_changed', '', 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("position_changed", "", 0, 1)]
    other = _store(conn, event_kind="room_transition")
    _quiet(other)
    assert _rows(conn) == [
        ("position_changed", "", 0, 1),
        ROOM,
    ]


def test_a_different_reason_keeps_its_own_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_movement_event (
            event_kind, reason, emitted, compact
        ) VALUES ('move_rejected', 'older', 1, 1)
        """
    )
    created = _store(conn, event_kind="move_rejected", reason="door shut")
    _quiet(created)
    assert created["reason"] == "door shut"
    assert _rows(conn) == [
        SHUT,
        ("move_rejected", "older", 1, 1),
    ]
    again = _store(conn, event_kind="move_rejected", reason="door shut")
    _quiet(again)
    assert _rows(conn) == [
        SHUT,
        ("move_rejected", "older", 1, 1),
    ]


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "heavy_snapshot", snapshot=True)
    assert "live_movement_event" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [MOVED]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_movement_event SET compact = 0",
        "DELETE FROM live_movement_event",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_movement_event_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_movement_event(conn, "position_changed")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("event")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_movement_event.py").read_text(encoding="utf-8")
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
    assert again["event_kind"] == "position_changed"
    assert _dump(conn) == before
    assert conn.total_changes == changes
