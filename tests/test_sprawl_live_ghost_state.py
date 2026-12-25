"""A ghost reading is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_ghost_state as ghosts  # noqa: E402
import sprawl_live_ghost_state as live  # noqa: E402


COLUMNS = [
    "confidence_kind",
    "confidence_text",
    "freshness",
    "readable",
    "authoritative",
    "yields",
    "local",
]

HALF = ("float", "0.5", "fresh", 1, 0, 1, 1)
ZERO = ("float", "0.0", "fresh", 1, 0, 1, 1)
ONE_INT = ("int", "1", "predicted", 1, 0, 1, 1)
ONE_FLOAT = ("float", "1.0", "predicted", 1, 0, 1, 1)
HALF_STALE = ("float", "0.5", "stale", 1, 0, 1, 1)
_FRESHNESS = ("faulted", "fresh", "predicted", "stale")


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-ghost-state-")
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
        "subject_id": "subject-1",
        "confidence": 0.5,
        "freshness": "fresh",
        "local": True,
        "yields": True,
        "marked_authoritative": False,
        "signed_as_truth": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_ghost_state(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT confidence_kind, confidence_text, freshness,
                   readable, authoritative, yields, local
            FROM live_ghost_state
            ORDER BY confidence_kind, confidence_text, freshness
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except ghosts.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result["kind"] == "ghost_state"
    assert result["readable"] is True
    assert result["authoritative"] is False
    assert result["yields"] is True
    assert result["local"] is True
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "subject_id" not in result
    assert "marked_authoritative" not in result
    assert "signed_as_truth" not in result
    assert "signature" not in result
    assert "balance" not in result


def _stays_off(dumped: str) -> None:
    assert "subject-1" not in dumped
    assert "subject-2" not in dumped
    assert "subject_id" not in dumped
    assert "marked_authoritative" not in dumped
    assert "signed_as_truth" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_authoritative_state" not in dumped
    assert "participant_positions" not in dumped


def test_a_reading_records_confidence_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert created["confidence"] == 0.5
    assert type(created["confidence"]) is float
    assert created["freshness"] == "fresh"
    assert _tables(conn) == ["live_ghost_state"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_ghost_state)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "signature" not in lowered
        assert "subject" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, subject_id="subject-2")
    _quiet(again)
    assert again["confidence"] == 0.5
    assert again["freshness"] == "fresh"
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert "subject-1" not in before
    assert "subject-2" not in _dump(conn)
    _refuses(conn, "id_missing", subject_id="")
    _refuses(conn, "id_missing", subject_id=None)
    _refuses(conn, "id_missing", subject_id=1)
    _refuses(conn, "confidence_missing", confidence=None)
    _refuses(conn, "confidence_missing", confidence=True)
    _refuses(conn, "confidence_missing", confidence=False)
    _refuses(conn, "confidence_missing", confidence="0.5")
    _refuses(conn, "confidence_missing", confidence=-0.01)
    _refuses(conn, "confidence_missing", confidence=1.01)
    _refuses(conn, "bad_state", freshness="live")
    _refuses(conn, "bad_state", freshness="")
    _refuses(conn, "bad_state", freshness=None)
    _refuses(conn, "not_local", local=False)
    _refuses(conn, "not_local", local=None)
    _refuses(conn, "does_not_yield", yields=False)
    _refuses(conn, "does_not_yield", yields=None)
    _refuses(conn, "ghost_as_truth", marked_authoritative=True)
    _refuses(conn, "ghost_as_truth", signed_as_truth=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    for freshness in _FRESHNESS:
        quiet = _store(conn, confidence=0, freshness=freshness)
        _quiet(quiet)
        assert quiet["confidence"] == 0
        assert type(quiet["confidence"]) is int
        assert quiet["freshness"] == freshness
    zero = _store(conn, confidence=0.0, freshness="fresh")
    _quiet(zero)
    assert zero["confidence"] == 0.0
    assert type(zero["confidence"]) is float
    one = _store(conn, confidence=1, freshness="predicted")
    _quiet(one)
    assert one["confidence"] == 1
    assert type(one["confidence"]) is int
    floated = _store(conn, confidence=1.0, freshness="predicted")
    _quiet(floated)
    assert floated["confidence"] == 1.0
    assert type(floated["confidence"]) is float
    assert _rows(conn) == [
        ZERO,
        HALF,
        ONE_FLOAT,
        ("int", "0", "faulted", 1, 0, 1, 1),
        ("int", "0", "fresh", 1, 0, 1, 1),
        ("int", "0", "predicted", 1, 0, 1, 1),
        ("int", "0", "stale", 1, 0, 1, 1),
        ONE_INT,
    ]
    saved = _dump(conn)
    quiet_changes = conn.total_changes
    repeat_int = _store(conn, confidence=1, freshness="predicted", subject_id="other")
    repeat_float = _store(conn, confidence=1.0, freshness="predicted")
    _quiet(repeat_int)
    _quiet(repeat_float)
    assert _dump(conn) == saved
    assert conn.total_changes == quiet_changes
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "0.5" in dumped
    assert "fresh" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("id_missing", {"subject_id": ""}),
        ("id_missing", {"subject_id": None}),
        ("confidence_missing", {"confidence": True}),
        ("confidence_missing", {"confidence": 2}),
        ("bad_state", {"freshness": "Fresh"}),
        ("not_local", {"local": False}),
        ("not_local", {"local": 1}),
        ("does_not_yield", {"yields": False}),
        ("does_not_yield", {"yields": 1}),
        ("ghost_as_truth", {"marked_authoritative": True}),
        ("ghost_as_truth", {"signed_as_truth": True}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    assert "subject-1" not in dumped
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_state", freshness="live")
    _refuses(conn, "ghost_as_truth", signed_as_truth=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_ghost_state").fetchone()[0] == 0


def test_a_result_that_is_not_a_ghost_writes_nothing() -> None:
    original = live.check_ghost_state
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "authoritative_state"
        return result

    live.check_ghost_state = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_ghost_state = original
    assert created["kind"] == "authoritative_state"
    assert _tables(conn) == []

    def other_confidence(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["confidence"] = "0.5"
        return result

    live.check_ghost_state = other_confidence
    try:
        created = _store(conn)
    finally:
        live.check_ghost_state = original
    assert created["confidence"] == "0.5"
    assert created["stored"] is False
    assert _tables(conn) == []

    def other_freshness(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["freshness"] = ""
        return result

    live.check_ghost_state = other_freshness
    try:
        created = _store(conn)
    finally:
        live.check_ghost_state = original
    assert created["freshness"] == ""
    assert created["stored"] is False
    assert _tables(conn) == []
    assert "subject-1" not in _dump(conn)


def test_a_flag_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_ghost_state
    for field in ("readable", "stored", "yields", "local"):
        conn = _private()

        def not_a_bool(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = "yes"
            return result

        live.check_ghost_state = not_a_bool
        try:
            created = _store(conn)
        finally:
            live.check_ghost_state = original
        assert created[field] == "yes"
        assert _tables(conn) == []
        dumped = _dump(conn)
        assert "subject-1" not in dumped
        _stays_off(dumped)


def test_a_stored_or_balance_claim_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_ghost_state

    def claimed_stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_ghost_state = claimed_stored
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_ghost_state = original

    def claimed_balance(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_ghost_state = claimed_balance
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_ghost_state = original

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["authoritative"] = True
        return result

    live.check_ghost_state = marked
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_ghost_state = original

    def held(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["yields"] = False
        return result

    live.check_ghost_state = held
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_ghost_state = original

    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_ghost_state = claimed_stored
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [HALF]
    finally:
        live.check_ghost_state = original


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_ghost_state (
            confidence_kind, confidence_text, freshness,
            readable, authoritative, yields, local
        ) VALUES ('float', '0.5', 'fresh', 0, 0, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("float", "0.5", "fresh", 0, 0, 1, 1)]
    other = _store(conn, confidence=1, freshness="predicted")
    _quiet(other)
    assert _rows(conn) == [
        ("float", "0.5", "fresh", 0, 0, 1, 1),
        ONE_INT,
    ]


def test_a_different_yields_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_ghost_state (
            confidence_kind, confidence_text, freshness,
            readable, authoritative, yields, local
        ) VALUES ('float', '0.5', 'fresh', 1, 0, 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("float", "0.5", "fresh", 1, 0, 0, 1)]
    other = _store(conn, freshness="stale")
    _quiet(other)
    assert other["freshness"] == "stale"
    assert _rows(conn) == [
        ("float", "0.5", "fresh", 1, 0, 0, 1),
        HALF_STALE,
    ]


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "bad_state", freshness="live")
    assert "live_ghost_state" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [HALF]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_ghost_state SET local = 0",
        "DELETE FROM live_ghost_state",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_ghost_state_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_ghost_state(conn, "subject-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("subject")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_ghost_state.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "sprawl_node_runtime" not in source
    assert "participant_positions" not in source
    assert "CREATE TABLE IF NOT EXISTS live_ghost_state (" in source
    assert "subject_id" not in source.split("CREATE TABLE", 1)[1].split(")", 1)[0]


def test_a_repeat_matches_when_the_connection_returns_rows() -> None:
    conn = _private()
    conn.row_factory = sqlite3.Row
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, subject_id="subject-9")
    _quiet(again)
    assert again["confidence"] == 0.5
    assert again["freshness"] == "fresh"
    assert _dump(conn) == before
    assert conn.total_changes == changes
    other = _store(conn, confidence=1, freshness="predicted")
    _quiet(other)
    assert other["confidence"] == 1
    assert _rows(conn) == [
        HALF,
        ONE_INT,
    ]
