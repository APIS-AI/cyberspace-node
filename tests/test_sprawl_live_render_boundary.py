"""A render boundary is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_ghost_boundary as boundary  # noqa: E402
import sprawl_live_render_boundary as live  # noqa: E402


COLUMNS = [
    "renderer_defined",
    "readable",
]

PLAIN = (0, 1)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-render-boundary-")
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
        "defines_video": False,
        "defines_asset_format": False,
        "defines_weights": False,
        "defines_camera": False,
        "defines_animation": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_render_boundary(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT renderer_defined, readable
            FROM live_render_boundary
            ORDER BY renderer_defined
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except boundary.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result["kind"] == "render_boundary"
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["renderer_defined"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "defines_video" not in result
    assert "defines_asset_format" not in result
    assert "defines_weights" not in result
    assert "defines_camera" not in result
    assert "defines_animation" not in result
    assert "signature" not in result
    assert "balance" not in result


def _stays_off(dumped: str) -> None:
    assert "video" not in dumped
    assert "camera" not in dumped
    assert "animation" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_ghost_freshness" not in dumped
    assert "participant_positions" not in dumped


def test_a_boundary_records_no_renderer_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_render_boundary"]
    names = [
        row[1] for row in conn.execute("PRAGMA table_info(live_render_boundary)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "signature" not in lowered
        assert "video" not in lowered
        assert "camera" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, defines_camera=False, defines_animation=False)
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    for flag in (
        "defines_video",
        "defines_asset_format",
        "defines_weights",
        "defines_camera",
        "defines_animation",
    ):
        _refuses(conn, "renderer", **{flag: True})
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PLAIN]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_render_boundary" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("renderer", {"defines_video": True}),
        ("renderer", {"defines_asset_format": True}),
        ("renderer", {"defines_weights": True}),
        ("renderer", {"defines_camera": True}),
        ("renderer", {"defines_animation": True}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "renderer", defines_video=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_render_boundary").fetchone()[0] == 0


def test_a_result_that_is_not_a_boundary_writes_nothing() -> None:
    original = live.check_render_boundary
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "relay_carry"
        return result

    live.check_render_boundary = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_render_boundary = original
    assert created["kind"] == "relay_carry"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_render_boundary
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_render_boundary = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_render_boundary = original
    assert _tables(conn) == []


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_render_boundary (
            renderer_defined, readable
        ) VALUES (0, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [(0, 0)]


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "renderer", defines_video=True)
    assert "live_render_boundary" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [PLAIN]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_render_boundary SET readable = 0",
        "DELETE FROM live_render_boundary",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_render_boundary_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_render_boundary(conn, True)  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("defines_video")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_render_boundary.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "sprawl_node_runtime" not in source
    assert "participant_positions" not in source
    schema = source.split("CREATE TABLE", 1)[1].split('"""', 1)[0].lower()
    assert "video" not in schema
    assert "camera" not in schema
    assert "animation" not in schema
    assert "weight" not in schema
    assert "lamport" not in schema
    assert "balance" not in schema
    assert "signature" not in schema
    assert "fee" not in schema


def test_a_repeat_matches_when_the_connection_returns_rows() -> None:
    conn = _private()
    conn.row_factory = sqlite3.Row
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, defines_weights=False)
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PLAIN]
