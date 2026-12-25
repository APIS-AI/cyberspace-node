from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_move_intent as live  # noqa: E402
import sprawl_move_intent as intent  # noqa: E402


COLUMNS = [
    "form",
    "axis_x_kind",
    "axis_x_text",
    "axis_y_kind",
    "axis_y_text",
    "axis_z_kind",
    "axis_z_text",
    "accepted",
    "position_updated",
]

DELTA = ("delta", "int", "1", "int", "0", "int", "-2", 1, 1)
ABSOLUTE = ("absolute", "int", "4", "int", "5", "int", "6", 1, 1)
ZERO = ("delta", "int", "0", "int", "0", "int", "0", 1, 1)
FLOAT_STEP = ("delta", "float", "1.0", "int", "0", "int", "-2", 1, 1)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-move-intent-")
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
        "form": "delta",
        "dx": 1,
        "dy": 0,
        "dz": -2,
        "inside_node": True,
        "blocked": False,
        "boundary_allowed": True,
        "portal_state": None,
        "room_allowed": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_move_intent(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT form,
                   axis_x_kind, axis_x_text,
                   axis_y_kind, axis_y_text,
                   axis_z_kind, axis_z_text,
                   accepted, position_updated
            FROM live_move_intent
            ORDER BY form, axis_x_kind, axis_x_text,
                     axis_y_kind, axis_y_text,
                     axis_z_kind, axis_z_text
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except intent.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result["kind"] == "move_intent"
    assert result["accepted"] is True
    assert result["position_updated"] is True
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "signature" not in result
    assert "balance" not in result
    assert "dx" not in result
    assert "target_x" not in result


def _stays_off(dumped: str) -> None:
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "participant_positions" not in dumped
    assert "live_movement_state" not in dumped
    assert "portal_state" not in dumped


def test_a_delta_records_the_axes_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert created["form"] == "delta"
    assert _tables(conn) == ["live_move_intent"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_move_intent)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "signature" not in lowered
        assert "portal" not in lowered
        assert "room" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, target_x=9, target_y=9, target_z=9, portal_state=None)
    _quiet(again)
    assert again["form"] == "delta"
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "intent_missing", form="relative")
    _refuses(conn, "intent_missing", dx=None)
    _refuses(conn, "out_of_bounds", inside_node=False)
    _refuses(conn, "blocked_geometry", blocked=True)
    _refuses(conn, "boundary_denied", boundary_allowed=False)
    _refuses(conn, "portal_denied", portal_state="inactive")
    _refuses(conn, "room_denied", room_allowed=False)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    absolute = _store(conn, form="absolute", target_x=4, target_y=5, target_z=6)
    _quiet(absolute)
    assert absolute["form"] == "absolute"
    same_absolute = _store(
        conn,
        form="absolute",
        target_x=4,
        target_y=5,
        target_z=6,
        dx=8,
        dy=8,
        dz=8,
        portal_state="open",
    )
    _quiet(same_absolute)
    assert same_absolute["form"] == "absolute"
    zero = _store(conn, dx=0, dy=0, dz=0)
    _quiet(zero)
    assert zero["form"] == "delta"
    stepped = _store(conn, dx=1.0)
    _quiet(stepped)
    assert stepped["form"] == "delta"
    assert _rows(conn) == [ABSOLUTE, FLOAT_STEP, ZERO, DELTA]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "delta" in dumped
    assert "absolute" in dumped


def test_a_refused_intent_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("intent_missing", {"form": "relative"}),
        ("intent_missing", {"form": ""}),
        ("intent_missing", {"dx": None}),
        ("intent_missing", {"form": "absolute"}),
        ("out_of_bounds", {"inside_node": False}),
        ("blocked_geometry", {"blocked": True}),
        ("boundary_denied", {"boundary_allowed": False}),
        ("portal_denied", {"portal_state": "incomplete"}),
        ("portal_denied", {"portal_state": "inaccessible"}),
        ("room_denied", {"room_allowed": False}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    assert "delta" not in dumped
    _stays_off(dumped)

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "intent_missing", form="relative")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "blocked_geometry", blocked=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_move_intent").fetchone()[0] == 0


def test_a_component_that_is_not_a_number_writes_nothing() -> None:
    conn = _private()
    for bad in ("1", True, 1j):
        created = _store(conn, dx=bad)
        _quiet(created)
        assert created["form"] == "delta"
        assert _tables(conn) == []
    absolute = _store(conn, form="absolute", target_x="4", target_y=5, target_z=6)
    _quiet(absolute)
    assert absolute["form"] == "absolute"
    assert _tables(conn) == []
    dumped = _dump(conn)
    assert "delta" not in dumped
    _stays_off(dumped)


def test_a_result_that_is_not_an_intent_writes_nothing() -> None:
    original = live.check_move_intent
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "movement_state"
        return result

    live.check_move_intent = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_move_intent = original
    assert created["kind"] == "movement_state"
    assert _tables(conn) == []

    def other_form(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["form"] = "slide"
        return result

    live.check_move_intent = other_form
    try:
        created = _store(conn)
    finally:
        live.check_move_intent = original
    assert created["form"] == "slide"
    assert created["accepted"] is True
    assert _tables(conn) == []
    assert "delta" not in _dump(conn)


def test_a_flag_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_move_intent
    for field in ("accepted", "position_updated", "stored"):
        conn = _private()

        def not_a_bool(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = "yes"
            return result

        live.check_move_intent = not_a_bool
        try:
            created = _store(conn)
        finally:
            live.check_move_intent = original
        assert created[field] == "yes"
        assert _tables(conn) == []
        dumped = _dump(conn)
        assert "delta" not in dumped
        _stays_off(dumped)


def test_a_stored_or_unmoved_claim_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_move_intent

    def claimed_stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_move_intent = claimed_stored
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_move_intent = original

    def claimed_still(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["position_updated"] = False
        return result

    live.check_move_intent = claimed_still
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_move_intent = original

    def claimed_refused(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepted"] = False
        return result

    live.check_move_intent = claimed_refused
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_move_intent = original

    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_move_intent = claimed_stored
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [DELTA]
    finally:
        live.check_move_intent = original


def test_a_changed_position_bit_leaves_the_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_move_intent (
            form,
            axis_x_kind, axis_x_text,
            axis_y_kind, axis_y_text,
            axis_z_kind, axis_z_text,
            accepted, position_updated
        ) VALUES (
            'delta', 'int', '1', 'int', '0', 'int', '-2', 1, 0
        )
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    _refuses(conn, "blocked_geometry", blocked=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    saved = ("delta", "int", "1", "int", "0", "int", "-2", 1, 0)
    assert _rows(conn) == [saved]
    other = _store(conn, form="absolute", target_x=4, target_y=5, target_z=6)
    _quiet(other)
    assert other["form"] == "absolute"
    assert _rows(conn) == [ABSOLUTE, saved]
    _stays_off(_dump(conn))


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "blocked_geometry", blocked=True)
    assert "live_move_intent" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [DELTA]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_move_intent SET position_updated = 0",
        "DELETE FROM live_move_intent",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_move_intent_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_move_intent(conn, "delta")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("intent")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_move_intent.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "sprawl_node_runtime" not in source
    assert "participant_positions" not in source
    assert "movement_transition" not in source


def test_a_repeat_matches_when_the_connection_returns_rows() -> None:
    conn = _private()
    conn.row_factory = sqlite3.Row
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    assert again["form"] == "delta"
    assert _dump(conn) == before
    assert conn.total_changes == changes
