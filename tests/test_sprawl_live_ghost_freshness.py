"""A ghost freshness reading is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_ghost_freshness as freshness  # noqa: E402
import sprawl_live_ghost_freshness as live  # noqa: E402


COLUMNS = [
    "state",
    "silence",
    "readable",
]

FRESH = ("fresh", 0, 1)
PREDICTED = ("predicted", 0, 1)
STALE = ("stale", 0, 1)
FAULTED = ("faulted", 0, 1)
SILENT_FRESH = ("fresh", 1, 1)

STATES = ("fresh", "predicted", "stale", "faulted")


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-ghost-freshness-")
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
        "channel": "pose",
        "confidence": 0.75,
        "predicted_at": 10,
        "authoritative_base_at": 0,
        "stale_after": 100,
        "now": 40,
        "observed_state": "fresh",
        "predicted": False,
        "fault_after": 200,
        "silence": False,
        "treated_as_proof": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_ghost_freshness(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT state, silence, readable
            FROM live_ghost_freshness
            ORDER BY state, silence
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except freshness.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result["kind"] == "ghost_freshness"
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "channel" not in result
    assert "confidence" not in result
    assert "predicted_at" not in result
    assert "authoritative_base_at" not in result
    assert "stale_after" not in result
    assert "now" not in result
    assert "fault_after" not in result
    assert "observed_state" not in result
    assert "predicted" not in result
    assert "treated_as_proof" not in result
    assert "signature" not in result
    assert "balance" not in result


def _stays_off(dumped: str) -> None:
    assert "pose" not in dumped
    assert "heading" not in dumped
    assert "0.75" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_reconciliation" not in dumped
    assert "participant_positions" not in dumped


def test_a_reading_records_the_state_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert created["state"] == "fresh"
    assert created["silence"] is False
    assert _tables(conn) == ["live_ghost_freshness"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_ghost_freshness)")]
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
        assert "confidence" not in lowered
        assert "clock" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        channel="heading",
        confidence=0,
        predicted_at=1.5,
        now=99,
        authoritative_base_at=4,
    )
    _quiet(again)
    assert again["state"] == "fresh"
    assert again["silence"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "id_missing", channel="")
    _refuses(conn, "id_missing", channel=None)
    _refuses(conn, "id_missing", predicted_at=None)
    _refuses(conn, "id_missing", now="40")
    _refuses(conn, "id_missing", fault_after="200")
    _refuses(conn, "confidence_missing", confidence=None)
    _refuses(conn, "confidence_missing", confidence=1.5)
    _refuses(conn, "confidence_missing", confidence=True)
    _refuses(conn, "bad_state", predicted=1)
    _refuses(conn, "bad_state", observed_state="kept")
    _refuses(conn, "bad_state", observed_state="predicted")
    _refuses(conn, "silence_as_proof", silence=True, treated_as_proof=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    predicted = _store(conn, predicted=True, observed_state="predicted")
    _quiet(predicted)
    assert predicted["state"] == "predicted"
    assert predicted["silence"] is False
    silent = _store(conn, silence=True)
    _quiet(silent)
    assert silent["state"] == "fresh"
    assert silent["silence"] is True
    same_silent = _store(conn, silence=True, confidence=1, channel="heading")
    _quiet(same_silent)
    assert _rows(conn) == [FRESH, SILENT_FRESH, PREDICTED]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "fresh" in dumped
    assert "predicted" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("id_missing", {"channel": ""}),
        ("id_missing", {"now": None}),
        ("confidence_missing", {"confidence": 2}),
        ("bad_state", {"observed_state": "kept"}),
        ("silence_as_proof", {"silence": True, "treated_as_proof": True}),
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
    _refuses(conn, "silence_as_proof", silence=True, treated_as_proof=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_ghost_freshness").fetchone()[0] == 0


def test_a_result_that_is_not_freshness_writes_nothing() -> None:
    original = live.check_ghost_freshness
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "reconciliation"
        return result

    live.check_ghost_freshness = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_ghost_freshness = original
    assert created["kind"] == "reconciliation"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_ghost_freshness
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_ghost_freshness = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_ghost_freshness = original
    assert _tables(conn) == []


def test_each_state_and_silence_keep_their_own_row() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    created = _store(conn, predicted=True, observed_state="predicted")
    _quiet(created)
    assert created["state"] == "predicted"
    created = _store(conn, now=150, observed_state="stale")
    _quiet(created)
    assert created["state"] == "stale"
    created = _store(conn, now=200, observed_state="faulted")
    _quiet(created)
    assert created["state"] == "faulted"
    again = _store(conn, now=180, observed_state="stale", confidence=1)
    _quiet(again)
    assert again["state"] == "stale"
    assert _rows(conn) == [FAULTED, FRESH, PREDICTED, STALE]
    silent_stale = _store(
        conn,
        now=150,
        observed_state="stale",
        silence=True,
        predicted=True,
    )
    _quiet(silent_stale)
    assert silent_stale["silence"] is True
    assert _rows(conn) == [
        FAULTED,
        FRESH,
        PREDICTED,
        STALE,
        ("stale", 1, 1),
    ]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_ghost_freshness (
            state, silence, readable
        ) VALUES ('fresh', 0, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("fresh", 0, 0)]


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "silence_as_proof", silence=True, treated_as_proof=True)
    assert "live_ghost_freshness" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [FRESH]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_ghost_freshness SET readable = 0",
        "DELETE FROM live_ghost_freshness",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_ghost_freshness_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_ghost_freshness(conn, "pose")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("channel")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_ghost_freshness.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "sprawl_node_runtime" not in source
    assert "participant_positions" not in source
    schema = source.split("CREATE TABLE", 1)[1].split('"""', 1)[0].lower()
    assert "channel" not in schema
    assert "confidence" not in schema
    assert "predicted" not in schema
    assert "clock" not in schema
    assert "lamport" not in schema
    assert "balance" not in schema
    assert "signature" not in schema


def test_a_repeat_matches_when_the_connection_returns_rows() -> None:
    conn = _private()
    conn.row_factory = sqlite3.Row
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, confidence=1, channel="heading", now=20)
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [FRESH]
