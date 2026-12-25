"""A hard telemetry classification is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_hard_telemetry as live  # noqa: E402
import sprawl_telemetry_class as telemetry  # noqa: E402


COLUMNS = [
    "kind",
    "readable",
    "authoritative",
    "ghost",
]

HARD = ("hard_telemetry", 1, 1, 0)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-hard-telemetry-")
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
        "channel": "oxygen",
        "semantic": "level",
        "authoritative": True,
        "ghost": False,
        "transport_only": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_hard_telemetry(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, readable, authoritative, ghost
            FROM live_hard_telemetry
            ORDER BY kind
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except telemetry.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result["kind"] == "hard_telemetry"
    assert result["readable"] is True
    assert result["authoritative"] is True
    assert result["ghost"] is False
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "channel" not in result
    assert "semantic" not in result
    assert "transport_only" not in result
    assert "signature" not in result
    assert "balance" not in result


def _stays_off(dumped: str) -> None:
    assert "oxygen" not in dumped
    assert "level" not in dumped
    assert "websocket" not in dumped
    assert "engine_temperature" not in dumped
    assert "channel" not in dumped
    assert "semantic" not in dumped
    assert "transport_only" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_ghost_state" not in dumped
    assert "participant_positions" not in dumped


def test_a_classification_records_the_reading_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_hard_telemetry"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_hard_telemetry)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "signature" not in lowered
        assert "channel" not in lowered
        assert "semantic" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, channel="websocket", semantic="engine_temperature")
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "id_missing", channel="")
    _refuses(conn, "id_missing", channel=None)
    _refuses(conn, "id_missing", channel=1)
    _refuses(conn, "id_missing", semantic="")
    _refuses(conn, "id_missing", semantic=None)
    _refuses(conn, "id_missing", semantic=1)
    _refuses(conn, "not_authoritative", authoritative=False)
    _refuses(conn, "not_authoritative", authoritative=None)
    _refuses(conn, "not_authoritative", authoritative=1)
    _refuses(conn, "ghost_as_truth", ghost=True)
    _refuses(conn, "classified_by_transport", transport_only=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    same = _store(conn, ghost=1, transport_only=1, holds_sol=1)
    _quiet(same)
    assert _rows(conn) == [HARD]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "hard_telemetry" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("id_missing", {"channel": ""}),
        ("id_missing", {"channel": None}),
        ("id_missing", {"semantic": ""}),
        ("id_missing", {"semantic": 1}),
        ("not_authoritative", {"authoritative": False}),
        ("not_authoritative", {"authoritative": 1}),
        ("ghost_as_truth", {"ghost": True}),
        ("classified_by_transport", {"transport_only": True}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    assert "oxygen" not in dumped
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "not_authoritative", authoritative=False)
    _refuses(conn, "ghost_as_truth", ghost=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_hard_telemetry").fetchone()[0] == 0


def test_a_result_that_is_not_hard_writes_nothing() -> None:
    original = live.check_hard_telemetry
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "soft_telemetry"
        return result

    live.check_hard_telemetry = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_hard_telemetry = original
    assert created["kind"] == "soft_telemetry"
    assert _tables(conn) == []

    def empty_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = ""
        return result

    live.check_hard_telemetry = empty_kind
    try:
        created = _store(conn)
    finally:
        live.check_hard_telemetry = original
    assert created["kind"] == ""
    assert created["stored"] is False
    assert _tables(conn) == []
    assert "oxygen" not in _dump(conn)


def test_a_flag_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_hard_telemetry
    for field in ("readable", "stored", "authoritative", "ghost"):
        conn = _private()

        def not_a_bool(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = "yes"
            return result

        live.check_hard_telemetry = not_a_bool
        try:
            created = _store(conn)
        finally:
            live.check_hard_telemetry = original
        assert created[field] == "yes"
        assert _tables(conn) == []
        dumped = _dump(conn)
        assert "oxygen" not in dumped
        _stays_off(dumped)


def test_a_stored_or_balance_claim_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_hard_telemetry

    def claimed_stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_hard_telemetry = claimed_stored
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_hard_telemetry = original

    def claimed_balance(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_hard_telemetry = claimed_balance
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_hard_telemetry = original

    def not_readable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_hard_telemetry = not_readable
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_hard_telemetry = original

    def marked_ghost(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["ghost"] = True
        return result

    live.check_hard_telemetry = marked_ghost
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_hard_telemetry = original

    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_hard_telemetry = claimed_stored
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [HARD]
    finally:
        live.check_hard_telemetry = original


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_hard_telemetry (
            kind, readable, authoritative, ghost
        ) VALUES ('hard_telemetry', 0, 1, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("hard_telemetry", 0, 1, 0)]


def test_a_different_authoritative_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_hard_telemetry (
            kind, readable, authoritative, ghost
        ) VALUES ('hard_telemetry', 1, 0, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("hard_telemetry", 1, 0, 0)]


def test_a_different_ghost_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_hard_telemetry (
            kind, readable, authoritative, ghost
        ) VALUES ('hard_telemetry', 1, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("hard_telemetry", 1, 1, 1)]


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "not_authoritative", authoritative=False)
    assert "live_hard_telemetry" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [HARD]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_hard_telemetry SET ghost = 1",
        "DELETE FROM live_hard_telemetry",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_hard_telemetry_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_hard_telemetry(conn, "oxygen")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("channel")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_hard_telemetry.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "sprawl_node_runtime" not in source
    assert "participant_positions" not in source
    table = source.split("CREATE TABLE", 1)[1].split(")", 1)[0]
    assert "channel" not in table
    assert "semantic" not in table


def test_a_repeat_matches_when_the_connection_returns_rows() -> None:
    conn = _private()
    conn.row_factory = sqlite3.Row
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, channel="websocket", semantic="engine_temperature")
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [HARD]
