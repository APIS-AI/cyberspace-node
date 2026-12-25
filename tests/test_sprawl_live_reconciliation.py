"""A reconciliation is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_ghost_reconcile as reconcile  # noqa: E402
import sprawl_live_reconciliation as live  # noqa: E402


COLUMNS = [
    "outcome",
    "readable",
    "authoritative_kept",
]

CONFIRMED = ("confirmed", 1, 1)
DIVERGED = ("diverged", 1, 1)
FAULT = ("fault", 1, 1)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-reconciliation-")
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
        "outcome": "confirmed",
        "ghost_kept_over_hard": False,
        "merged": True,
        "corrected": False,
        "revision": False,
        "alarm": False,
        "rolled_back": False,
        "surfaced": False,
        "auditable": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_reconciliation(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT outcome, readable, authoritative_kept
            FROM live_reconciliation
            ORDER BY outcome
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except reconcile.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result["kind"] == "reconciliation"
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["authoritative_kept"] is True
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "subject_id" not in result
    assert "signature" not in result
    assert "balance" not in result


def _stays_off(dumped: str) -> None:
    assert "subject-1" not in dumped
    assert "subject-2" not in dumped
    assert "merged" not in dumped
    assert "corrected" not in dumped
    assert "revision" not in dumped
    assert "alarm" not in dumped
    assert "rolled_back" not in dumped
    assert "surfaced" not in dumped
    assert "auditable" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_delta_envelope" not in dumped
    assert "participant_positions" not in dumped


def test_an_outcome_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert created["outcome"] == "confirmed"
    assert created["merged"] is True
    assert created["surfaced"] is False
    assert _tables(conn) == ["live_reconciliation"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_reconciliation)")]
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
        assert "merged" not in lowered
        assert "alarm" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, subject_id="subject-2")
    _quiet(again)
    assert again["outcome"] == "confirmed"
    assert again["merged"] is True
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "id_missing", subject_id="")
    _refuses(conn, "id_missing", subject_id=None)
    _refuses(conn, "id_missing", subject_id=1)
    _refuses(conn, "bad_outcome", outcome="")
    _refuses(conn, "bad_outcome", outcome=None)
    _refuses(conn, "bad_outcome", outcome="kept")
    _refuses(conn, "hard_rewrite", ghost_kept_over_hard=True)
    _refuses(conn, "not_merged", merged=False)
    _refuses(conn, "over_surfaced", surfaced=True)
    _refuses(conn, "over_surfaced", alarm=True)
    _refuses(conn, "not_corrected", outcome="diverged", corrected=False, revision=True)
    _refuses(conn, "not_corrected", outcome="diverged", corrected=True, revision=False)
    _refuses(
        conn,
        "over_surfaced",
        outcome="diverged",
        corrected=True,
        revision=True,
        surfaced=True,
    )
    _refuses(conn, "alarm_missing", outcome="fault", rolled_back=True, surfaced=True, auditable=True)
    _refuses(conn, "not_rolled_back", outcome="fault", alarm=True, surfaced=True, auditable=True)
    _refuses(conn, "not_surfaced", outcome="fault", alarm=True, rolled_back=True, auditable=True)
    _refuses(conn, "not_auditable", outcome="fault", alarm=True, rolled_back=True, surfaced=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    diverged = _store(
        conn,
        subject_id="subject-2",
        outcome="diverged",
        merged=False,
        corrected=True,
        revision=True,
    )
    _quiet(diverged)
    assert diverged["outcome"] == "diverged"
    assert diverged["corrected"] is True
    assert diverged["revision"] is True
    fault = _store(
        conn,
        outcome="fault",
        merged=False,
        alarm=True,
        rolled_back=True,
        surfaced=True,
        auditable=True,
    )
    _quiet(fault)
    assert fault["outcome"] == "fault"
    assert fault["alarm"] is True
    assert fault["rolled_back"] is True
    same_fault = _store(
        conn,
        subject_id="subject-2",
        outcome="fault",
        merged=False,
        alarm=True,
        rolled_back=True,
        surfaced=True,
        auditable=True,
    )
    _quiet(same_fault)
    assert _rows(conn) == [CONFIRMED, DIVERGED, FAULT]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "confirmed" in dumped
    assert "diverged" in dumped
    assert "fault" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("id_missing", {"subject_id": ""}),
        ("bad_outcome", {"outcome": "kept"}),
        ("hard_rewrite", {"ghost_kept_over_hard": True}),
        ("not_merged", {"merged": False}),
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
    _refuses(conn, "hard_rewrite", ghost_kept_over_hard=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_reconciliation").fetchone()[0] == 0


def test_a_result_that_is_not_a_reconciliation_writes_nothing() -> None:
    original = live.check_reconciliation
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "delta_envelope"
        return result

    live.check_reconciliation = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_reconciliation = original
    assert created["kind"] == "delta_envelope"
    assert _tables(conn) == []


def test_a_dropped_authoritative_fact_is_history_rewrite() -> None:
    original = live.check_reconciliation
    conn = _private()

    def dropped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["authoritative_kept"] = False
        return result

    live.check_reconciliation = dropped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_reconciliation = original
    assert _tables(conn) == []


def test_each_outcome_keeps_its_own_row() -> None:
    conn = _private()
    confirmed = _store(conn)
    _quiet(confirmed)
    diverged = _store(
        conn,
        outcome="diverged",
        merged=False,
        corrected=True,
        revision=True,
    )
    _quiet(diverged)
    fault = _store(
        conn,
        outcome="fault",
        merged=False,
        alarm=True,
        rolled_back=True,
        surfaced=True,
        auditable=True,
    )
    _quiet(fault)
    again = _store(conn, subject_id="subject-2")
    _quiet(again)
    assert again["outcome"] == "confirmed"
    assert _rows(conn) == [CONFIRMED, DIVERGED, FAULT]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_reconciliation (
            outcome, readable, authoritative_kept
        ) VALUES ('confirmed', 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("confirmed", 0, 1)]


def test_a_different_authoritative_kept_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_reconciliation (
            outcome, readable, authoritative_kept
        ) VALUES ('confirmed', 1, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("confirmed", 1, 0)]


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "hard_rewrite", ghost_kept_over_hard=True)
    assert "live_reconciliation" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [CONFIRMED]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_reconciliation SET readable = 0",
        "DELETE FROM live_reconciliation",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_reconciliation_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_reconciliation(conn, "subject-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("subject_id")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_reconciliation.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "sprawl_node_runtime" not in source
    assert "participant_positions" not in source
    schema = source.split("CREATE TABLE", 1)[1].split('"""', 1)[0].lower()
    assert "subject" not in schema
    assert "merged" not in schema
    assert "corrected" not in schema
    assert "revision" not in schema
    assert "alarm" not in schema
    assert "rolled" not in schema
    assert "surfaced" not in schema
    assert "auditable" not in schema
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
    again = _store(conn, subject_id="subject-2")
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [CONFIRMED]
