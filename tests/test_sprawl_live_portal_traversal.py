from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_portal_traversal as live  # noqa: E402
import sprawl_portal_traversal as portal  # noqa: E402


COLUMNS = [
    "destination_room_id",
    "destination_anchor",
    "source_portal_id",
    "destination_portal_id",
    "source_open",
    "source_node_id",
    "destination_open",
    "destination_node_id",
    "cooldown_applied",
    "capacity_applied",
    "cross_node",
    "landing",
]

HERE = (
    "room-garden",
    "anchor-gate",
    "portal-hall",
    "portal-garden",
    1,
    "",
    1,
    "",
    0,
    0,
    0,
    "destination_portal",
)
COOL = (
    "room-garden",
    "anchor-gate",
    "portal-hall",
    "portal-garden",
    1,
    "",
    1,
    "",
    1,
    0,
    0,
    "destination_portal",
)
FULL = (
    "room-garden",
    "anchor-gate",
    "portal-hall",
    "portal-garden",
    1,
    "",
    1,
    "",
    1,
    1,
    0,
    "destination_portal",
)
CROSS = (
    "room-garden",
    "anchor-gate",
    "portal-hall",
    "portal-garden",
    0,
    "node-hall",
    0,
    "node-garden",
    0,
    0,
    1,
    "destination_portal",
)
SAME = (
    "room-garden",
    "anchor-gate",
    "portal-hall",
    "portal-garden",
    0,
    "node-hall",
    0,
    "node-hall",
    0,
    0,
    0,
    "destination_portal",
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-portal-traversal-")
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
        "both_ends_placed": True,
        "activation_state": "active",
        "access_allowed": True,
        "destination_blocked": False,
        "destination_room_id": "room-garden",
        "destination_anchor": "anchor-gate",
        "source_portal_id": "portal-hall",
        "destination_portal_id": "portal-garden",
        "source_node_id": None,
        "destination_node_id": None,
        "landing": "destination_portal",
        "same_node_only": False,
        "adjacency_only": False,
        "cooldown_applied": False,
        "capacity_applied": False,
        "fee_collected": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_portal_traversal(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT destination_room_id, destination_anchor,
                   source_portal_id, destination_portal_id,
                   source_open, source_node_id,
                   destination_open, destination_node_id,
                   cooldown_applied, capacity_applied,
                   cross_node, landing
            FROM live_portal_traversal
            ORDER BY destination_room_id, destination_anchor,
                     source_portal_id, destination_portal_id,
                     source_open, source_node_id,
                     destination_open, destination_node_id,
                     cooldown_applied, capacity_applied
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except portal.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result["kind"] == "portal_traversal"
    assert result["landing"] == "destination_portal"
    assert result["fee_collected"] is False
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "signature" not in result
    assert "balance" not in result
    assert "adjacency_only" not in result
    assert "same_node_only" not in result


def _stays_off(dumped: str) -> None:
    assert "adjacency" not in dumped
    assert "inactive" not in dumped
    assert "fee" not in dumped
    assert "same_node" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_movement_event" not in dumped
    assert "participant_positions" not in dumped


def test_a_traversal_records_the_landing_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn, adjacency_only=False)
    _quiet(created)
    assert created["destination_room_id"] == "room-garden"
    assert created["destination_anchor"] == "anchor-gate"
    assert created["source_portal_id"] == "portal-hall"
    assert created["destination_portal_id"] == "portal-garden"
    assert created["source_node_id"] is None
    assert created["destination_node_id"] is None
    assert created["cross_node"] is False
    assert created["cooldown_applied"] is False
    assert created["capacity_applied"] is False
    assert _tables(conn) == ["live_portal_traversal"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_portal_traversal)")]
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
    assert again["destination_portal_id"] == "portal-garden"
    assert again["cross_node"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "adjacency", adjacency_only=True)
    _refuses(conn, "ends_missing", both_ends_placed=False)
    _refuses(conn, "portal_inactive", activation_state="inactive")
    _refuses(conn, "portal_access_denied", access_allowed=False)
    _refuses(conn, "destination_blocked", destination_blocked=True)
    _refuses(conn, "id_missing", destination_room_id="")
    _refuses(conn, "id_missing", destination_anchor=None)
    _refuses(conn, "fee_collected", fee_collected=True)
    _refuses(conn, "same_node_only", same_node_only=True)
    _refuses(conn, "landing", landing="room_center")
    _refuses(conn, "node_missing", source_node_id="node-hall")
    _refuses(conn, "id_missing", destination_node_id="")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    cool = _store(conn, cooldown_applied=True)
    _quiet(cool)
    assert cool["cooldown_applied"] is True
    assert cool["capacity_applied"] is False
    full = _store(conn, cooldown_applied=True, capacity_applied=True)
    _quiet(full)
    assert full["capacity_applied"] is True
    cross = _store(
        conn,
        source_node_id="node-hall",
        destination_node_id="node-garden",
    )
    _quiet(cross)
    assert cross["cross_node"] is True
    assert cross["landing"] == "destination_portal"
    assert cross["source_node_id"] == "node-hall"
    assert cross["destination_node_id"] == "node-garden"
    same = _store(conn, source_node_id="node-hall", destination_node_id="node-hall")
    _quiet(same)
    assert same["cross_node"] is False
    again_cross = _store(
        conn,
        source_node_id="node-hall",
        destination_node_id="node-garden",
    )
    _quiet(again_cross)
    assert _rows(conn) == [CROSS, SAME, HERE, COOL, FULL]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "portal-garden" in dumped
    assert "node-garden" in dumped


def test_a_refused_traversal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("adjacency", {"adjacency_only": True}),
        ("ends_missing", {"both_ends_placed": False}),
        ("portal_inactive", {"activation_state": "inactive"}),
        ("portal_access_denied", {"access_allowed": False}),
        ("destination_blocked", {"destination_blocked": True}),
        ("id_missing", {"source_portal_id": ""}),
        ("id_missing", {"destination_portal_id": None}),
        ("fee_collected", {"fee_collected": True}),
        ("same_node_only", {"same_node_only": True}),
        ("landing", {"landing": "home"}),
        ("node_missing", {"destination_node_id": "node-garden"}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    assert "portal-garden" not in dumped
    _stays_off(dumped)

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "adjacency", adjacency_only=True)
    _refuses(conn, "fee_collected", fee_collected=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_portal_traversal").fetchone()[0] == 0


def test_a_result_that_is_not_a_traversal_writes_nothing() -> None:
    original = live.check_portal_traversal
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "movement_event"
        return result

    live.check_portal_traversal = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_portal_traversal = original
    assert created["kind"] == "movement_event"
    assert _tables(conn) == []

    def other_room(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["destination_room_id"] = 7
        return result

    live.check_portal_traversal = other_room
    try:
        created = _store(conn)
    finally:
        live.check_portal_traversal = original
    assert created["destination_room_id"] == 7
    assert created["stored"] is False
    assert _tables(conn) == []

    def blank_anchor(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["destination_anchor"] = ""
        return result

    live.check_portal_traversal = blank_anchor
    try:
        created = _store(conn)
    finally:
        live.check_portal_traversal = original
    assert created["destination_anchor"] == ""
    assert _tables(conn) == []
    assert "portal-garden" not in _dump(conn)


def test_a_node_that_is_not_text_writes_nothing() -> None:
    original = live.check_portal_traversal
    conn = _private()

    def not_text(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["source_node_id"] = 7
        result["destination_node_id"] = "node-garden"
        return result

    live.check_portal_traversal = not_text
    try:
        created = _store(
            conn,
            source_node_id="node-hall",
            destination_node_id="node-garden",
        )
    finally:
        live.check_portal_traversal = original
    assert created["source_node_id"] == 7
    assert created["stored"] is False
    assert _tables(conn) == []
    assert "node-garden" not in _dump(conn)


def test_a_flag_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_portal_traversal
    for field in ("cross_node", "cooldown_applied", "capacity_applied", "stored"):
        conn = _private()

        def not_a_bool(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = "yes"
            return result

        live.check_portal_traversal = not_a_bool
        try:
            created = _store(conn)
        finally:
            live.check_portal_traversal = original
        assert created[field] == "yes"
        assert _tables(conn) == []
        dumped = _dump(conn)
        assert "portal-garden" not in dumped
        _stays_off(dumped)

    def not_text_landing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["landing"] = 7
        return result

    conn = _private()
    live.check_portal_traversal = not_text_landing
    try:
        created = _store(conn)
    finally:
        live.check_portal_traversal = original
    assert created["landing"] == 7
    assert _tables(conn) == []


def test_a_stored_or_balance_claim_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_portal_traversal

    def claimed_stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_portal_traversal = claimed_stored
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_portal_traversal = original

    def claimed_fee(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["fee_collected"] = True
        return result

    live.check_portal_traversal = claimed_fee
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_portal_traversal = original

    def other_landing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["landing"] = "room_center"
        return result

    live.check_portal_traversal = other_landing
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_portal_traversal = original

    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_portal_traversal = claimed_stored
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [HERE]
    finally:
        live.check_portal_traversal = original


def test_a_different_cross_node_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_portal_traversal (
            destination_room_id, destination_anchor,
            source_portal_id, destination_portal_id,
            source_open, source_node_id,
            destination_open, destination_node_id,
            cooldown_applied, capacity_applied,
            cross_node, landing
        ) VALUES (
            'room-garden', 'anchor-gate',
            'portal-hall', 'portal-garden',
            1, '',
            1, '',
            0, 0,
            1, 'destination_portal'
        )
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    other = _store(conn, cooldown_applied=True)
    _quiet(other)
    assert other["cooldown_applied"] is True
    assert _rows(conn) == [
        (
            "room-garden",
            "anchor-gate",
            "portal-hall",
            "portal-garden",
            1,
            "",
            1,
            "",
            0,
            0,
            1,
            "destination_portal",
        ),
        COOL,
    ]


def test_a_different_landing_on_the_same_row_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_portal_traversal (
            destination_room_id, destination_anchor,
            source_portal_id, destination_portal_id,
            source_open, source_node_id,
            destination_open, destination_node_id,
            cooldown_applied, capacity_applied,
            cross_node, landing
        ) VALUES (
            'room-garden', 'anchor-gate',
            'portal-hall', 'portal-garden',
            1, '',
            1, '',
            0, 0,
            0, 'room_center'
        )
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn)[0][11] == "room_center"


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "adjacency", adjacency_only=True)
    assert "live_portal_traversal" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [HERE]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_portal_traversal SET cross_node = 1",
        "DELETE FROM live_portal_traversal",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_portal_traversal_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_portal_traversal(conn, True, "active")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("traversal")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_portal_traversal.py").read_text(encoding="utf-8")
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
    assert again["destination_portal_id"] == "portal-garden"
    assert _dump(conn) == before
    assert conn.total_changes == changes
