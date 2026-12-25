"""A soft telemetry classification is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_soft_telemetry as live  # noqa: E402
import sprawl_telemetry_class as telemetry  # noqa: E402


COLUMNS = [
    "confidence_kind",
    "confidence_text",
    "authoritative",
    "ghost",
]

HALF = ("float", "0.25", 0, 1)
ZERO_FLOAT = ("float", "0.0", 0, 1)
ONE_FLOAT = ("float", "1.0", 0, 1)
ZERO_INT = ("int", "0", 0, 1)
ONE_INT = ("int", "1", 0, 1)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-soft-telemetry-")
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
        "channel": "sensor-bus",
        "semantic": "probable_pose",
        "authoritative": False,
        "ghost": True,
        "confidence": 0.25,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_soft_telemetry(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT confidence_kind, confidence_text, authoritative, ghost
            FROM live_soft_telemetry
            ORDER BY confidence_kind, confidence_text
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
    assert result["kind"] == "soft_telemetry"
    assert result["authoritative"] is False
    assert result["ghost"] is True
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "channel" not in result
    assert "semantic" not in result
    assert "readable" not in result
    assert "signature" not in result
    assert "balance" not in result


def _stays_off(dumped: str) -> None:
    assert "sensor-bus" not in dumped
    assert "probable_pose" not in dumped
    assert "websocket" not in dumped
    assert "engine_temperature" not in dumped
    assert "channel" not in dumped
    assert "semantic" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_hard_telemetry" not in dumped
    assert "participant_positions" not in dumped


def test_a_classification_records_the_confidence_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert created["confidence"] == 0.25
    assert type(created["confidence"]) is float
    assert _tables(conn) == ["live_soft_telemetry"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_soft_telemetry)")]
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
    assert again["confidence"] == 0.25
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "id_missing", channel="")
    _refuses(conn, "id_missing", channel=None)
    _refuses(conn, "id_missing", channel=1)
    _refuses(conn, "id_missing", semantic="")
    _refuses(conn, "id_missing", semantic=None)
    _refuses(conn, "id_missing", semantic=1)
    _refuses(conn, "soft_as_hard", authoritative=True)
    _refuses(conn, "soft_as_hard", authoritative=None)
    _refuses(conn, "soft_as_hard", authoritative=0)
    _refuses(conn, "not_ghost", ghost=False)
    _refuses(conn, "not_ghost", ghost=None)
    _refuses(conn, "not_ghost", ghost=1)
    _refuses(conn, "confidence_missing", confidence=None)
    _refuses(conn, "confidence_missing", confidence="")
    _refuses(conn, "confidence_missing", confidence="0.25")
    _refuses(conn, "confidence_missing", confidence=True)
    _refuses(conn, "confidence_missing", confidence=False)
    _refuses(conn, "confidence_missing", confidence=-0.01)
    _refuses(conn, "confidence_missing", confidence=1.01)
    _refuses(conn, "confidence_missing", confidence=float("nan"))
    _refuses(conn, "confidence_missing", confidence=float("inf"))
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    whole = _store(conn, confidence=1)
    _quiet(whole)
    assert whole["confidence"] == 1
    assert type(whole["confidence"]) is int
    floated = _store(conn, confidence=1.0)
    _quiet(floated)
    assert floated["confidence"] == 1.0
    assert type(floated["confidence"]) is float
    zero = _store(conn, confidence=0)
    _quiet(zero)
    assert zero["confidence"] == 0
    assert type(zero["confidence"]) is int
    zero_float = _store(conn, confidence=0.0)
    _quiet(zero_float)
    assert zero_float["confidence"] == 0.0
    assert type(zero_float["confidence"]) is float
    repeat_changes = conn.total_changes
    repeat_dump = _dump(conn)
    repeated = _store(conn, confidence=1)
    _quiet(repeated)
    assert repeated["confidence"] == 1
    assert _dump(conn) == repeat_dump
    assert conn.total_changes == repeat_changes
    assert _rows(conn) == [
        ZERO_FLOAT,
        HALF,
        ONE_FLOAT,
        ZERO_INT,
        ONE_INT,
    ]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "0.25" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("id_missing", {"channel": ""}),
        ("id_missing", {"channel": None}),
        ("id_missing", {"semantic": ""}),
        ("id_missing", {"semantic": 1}),
        ("soft_as_hard", {"authoritative": True}),
        ("soft_as_hard", {"authoritative": 0}),
        ("not_ghost", {"ghost": False}),
        ("not_ghost", {"ghost": 1}),
        ("confidence_missing", {"confidence": None}),
        ("confidence_missing", {"confidence": True}),
        ("confidence_missing", {"confidence": 1.01}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    assert "sensor-bus" not in dumped
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "soft_as_hard", authoritative=True)
    _refuses(conn, "not_ghost", ghost=False)
    _refuses(conn, "confidence_missing", confidence=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_soft_telemetry").fetchone()[0] == 0


def test_a_result_that_is_not_soft_writes_nothing() -> None:
    original = live.check_soft_telemetry
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "hard_telemetry"
        return result

    live.check_soft_telemetry = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_soft_telemetry = original
    assert created["kind"] == "hard_telemetry"
    assert _tables(conn) == []

    def empty_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = ""
        return result

    live.check_soft_telemetry = empty_kind
    try:
        created = _store(conn)
    finally:
        live.check_soft_telemetry = original
    assert created["kind"] == ""
    assert created["stored"] is False
    assert _tables(conn) == []
    assert "sensor-bus" not in _dump(conn)


def test_a_flag_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_soft_telemetry
    for field in (
        "stored",
        "authoritative",
        "ghost",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    ):
        conn = _private()

        def not_a_bool(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = "yes"
            return result

        live.check_soft_telemetry = not_a_bool
        try:
            created = _store(conn)
        finally:
            live.check_soft_telemetry = original
        assert created[field] == "yes"
        assert _tables(conn) == []
        dumped = _dump(conn)
        assert "sensor-bus" not in dumped
        _stays_off(dumped)


def test_a_confidence_that_is_not_a_number_writes_nothing() -> None:
    original = live.check_soft_telemetry
    conn = _private()

    def text_score(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["confidence"] = "0.25"
        return result

    live.check_soft_telemetry = text_score
    try:
        created = _store(conn)
    finally:
        live.check_soft_telemetry = original
    assert created["confidence"] == "0.25"
    assert _tables(conn) == []

    def boolean_score(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["confidence"] = True
        return result

    live.check_soft_telemetry = boolean_score
    try:
        created = _store(conn)
    finally:
        live.check_soft_telemetry = original
    assert created["confidence"] is True
    assert _tables(conn) == []
    assert "sensor-bus" not in _dump(conn)


def test_a_stored_or_balance_claim_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_soft_telemetry

    def claimed_stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_soft_telemetry = claimed_stored
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_soft_telemetry = original

    def claimed_balance(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_soft_telemetry = claimed_balance
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_soft_telemetry = original

    def marked_hard(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["authoritative"] = True
        return result

    live.check_soft_telemetry = marked_hard
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_soft_telemetry = original

    def not_a_ghost(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["ghost"] = False
        return result

    live.check_soft_telemetry = not_a_ghost
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_soft_telemetry = original

    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_soft_telemetry = claimed_stored
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [HALF]
    finally:
        live.check_soft_telemetry = original


def test_a_different_authoritative_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_soft_telemetry (
            confidence_kind, confidence_text, authoritative, ghost
        ) VALUES ('float', '0.25', 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("float", "0.25", 1, 1)]
    kept = _store(conn, confidence=1)
    _quiet(kept)
    assert kept["confidence"] == 1
    assert _rows(conn) == [
        ("float", "0.25", 1, 1),
        ONE_INT,
    ]


def test_a_different_ghost_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_soft_telemetry (
            confidence_kind, confidence_text, authoritative, ghost
        ) VALUES ('float', '0.25', 0, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("float", "0.25", 0, 0)]


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "soft_as_hard", authoritative=True)
    assert "live_soft_telemetry" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [HALF]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_soft_telemetry SET ghost = 0",
        "DELETE FROM live_soft_telemetry",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_soft_telemetry_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_soft_telemetry(conn, "sensor-bus")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("channel")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_soft_telemetry.py").read_text(encoding="utf-8")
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
    other = _store(conn, confidence=1)
    _quiet(other)
    assert other["confidence"] == 1
    repeated = _store(conn, confidence=1)
    _quiet(repeated)
    assert _dump(conn) != before
    assert conn.total_changes == changes + 1
    assert _rows(conn) == [HALF, ONE_INT]
