"""An envelope delta is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_envelope_delta_fields as delta  # noqa: E402
import sprawl_live_envelope_delta as live  # noqa: E402


COLUMNS = [
    "authoritative",
    "ordered",
    "applied",
    "readable",
]

PLAIN = ("", "", 0, 1)
LATE = ("", "0", 0, 1)
SOFT = ("0", "", 0, 1)
SOFT_LATE = ("0", "0", 0, 1)
HARD = ("1", "", 0, 1)
HARD_LATE = ("1", "0", 0, 1)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-envelope-delta-")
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
    fields: dict[str, object] = {
        "sequence_id": "delta-secret",
        "prior_sequence_id": "prior-secret",
        "base_state_ref": "base-secret",
        "confidence": 1,
        "stale_after": "stale-secret",
        "fault_after": "fault-secret",
        "ghost": False,
        "out_of_order": False,
        "applied_blind": False,
        "names_renderer": False,
        "names_media": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return live.store_envelope_delta(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT authoritative, ordered, applied, readable
            FROM live_envelope_delta
            ORDER BY authoritative, ordered
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except delta.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    *,
    authoritative: bool | None = None,
    ordered: bool | None = None,
) -> None:
    assert result["kind"] == "envelope_delta_fields"
    assert result["applied"] is False
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "sequence_id" not in result
    assert "prior_sequence_id" not in result
    assert "base_state_ref" not in result
    assert "confidence" not in result
    assert "stale_after" not in result
    assert "fault_after" not in result
    assert "ghost" not in result
    assert "signature" not in result
    assert "balance" not in result
    if authoritative is None:
        assert "authoritative" not in result
    else:
        assert result["authoritative"] is authoritative
    if ordered is None:
        assert "ordered" not in result
    else:
        assert result["ordered"] is ordered
    rendered = repr(result)
    assert "delta-secret" not in rendered
    assert "prior-secret" not in rendered
    assert "base-secret" not in rendered
    assert "stale-secret" not in rendered
    assert "fault-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "delta-secret" not in dumped
    assert "delta-again" not in dumped
    assert "prior-secret" not in dumped
    assert "prior-again" not in dumped
    assert "base-secret" not in dumped
    assert "base-again" not in dumped
    assert "stale-secret" not in dumped
    assert "stale-again" not in dumped
    assert "fault-secret" not in dumped
    assert "fault-again" not in dumped
    assert "leaked-sequence" not in dumped
    assert "leaked-prior" not in dumped
    assert "leaked-base" not in dumped
    assert "leaked-stale" not in dumped
    assert "leaked-fault" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_opaque_body" not in dumped
    assert "participant_positions" not in dumped


def test_a_delta_records_that_it_is_not_applied_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_envelope_delta"]
    names = [
        row[1] for row in conn.execute("PRAGMA table_info(live_envelope_delta)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "sequence" not in lowered
        assert "prior" not in lowered
        assert "base" not in lowered
        assert "confidence" not in lowered
        assert "stale" not in lowered
        assert "fault" not in lowered
        assert "ghost" not in lowered
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "signature" not in lowered
        assert "media" not in lowered
        assert "renderer" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        sequence_id="delta-again",
        prior_sequence_id="prior-again",
        base_state_ref="base-again",
        confidence=0,
        stale_after="stale-again",
        fault_after="fault-again",
        ghost=True,
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    hard = _store(conn, authoritative=True, sequence_id="delta-hard")
    _quiet(hard, authoritative=True)
    before = _dump(conn)
    changes = conn.total_changes
    hard_again = _store(
        conn,
        authoritative=True,
        sequence_id="delta-hard-again",
        confidence=0.5,
        stale_after=30,
        fault_after=9,
    )
    _quiet(hard_again, authoritative=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    soft = _store(conn, authoritative=False)
    _quiet(soft, authoritative=False)
    before = _dump(conn)
    changes = conn.total_changes
    soft_again = _store(conn, authoritative=False, ghost=True, sequence_id="delta-soft-again")
    _quiet(soft_again, authoritative=False)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    late = _store(conn, out_of_order=True)
    _quiet(late, ordered=False)
    before = _dump(conn)
    changes = conn.total_changes
    late_again = _store(
        conn,
        out_of_order=True,
        sequence_id="delta-late-again",
        prior_sequence_id=1,
        base_state_ref="base-late",
    )
    _quiet(late_again, ordered=False)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    soft_late = _store(conn, out_of_order=True, authoritative=False)
    _quiet(soft_late, authoritative=False, ordered=False)
    hard_late = _store(conn, out_of_order=True, authoritative=True)
    _quiet(hard_late, authoritative=True, ordered=False)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_field", sequence_id="")
    _refuses(conn, "bad_field", authoritative=1)
    _refuses(conn, "bad_confidence", confidence=2)
    _refuses(conn, "ghost_as_truth", authoritative=True, ghost=True)
    _refuses(conn, "blind_order", out_of_order=True, applied_blind=True)
    _refuses(conn, "renderer", names_renderer=True)
    _refuses(conn, "raw_media", names_media=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PLAIN, LATE, SOFT, SOFT_LATE, HARD, HARD_LATE]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "delta-hard" not in dumped
    assert "delta-hard-again" not in dumped
    assert "delta-soft-again" not in dumped
    assert "delta-late-again" not in dumped
    assert "base-late" not in dumped
    assert "live_envelope_delta" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("bad_field", {"sequence_id": ""}),
        ("bad_field", {"prior_sequence_id": ""}),
        ("bad_field", {"base_state_ref": ""}),
        ("bad_field", {"authoritative": "yes"}),
        ("bad_field", {"confidence": True}),
        ("bad_field", {"stale_after": ""}),
        ("bad_field", {"fault_after": False}),
        ("bad_field", {"ghost": "yes"}),
        ("bad_confidence", {"confidence": 1.5}),
        ("ghost_as_truth", {"authoritative": True, "ghost": True}),
        ("blind_order", {"out_of_order": True, "applied_blind": True}),
        ("renderer", {"names_renderer": True}),
        ("raw_media", {"names_media": True}),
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
    _refuses(conn, "ghost_as_truth", authoritative=True, ghost=True)
    _refuses(conn, "blind_order", out_of_order=True, applied_blind=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_envelope_delta").fetchone()[0]
    assert count == 0
    assert "delta-secret" not in before
    assert "prior-secret" not in before


def test_a_result_that_is_not_a_delta_writes_nothing() -> None:
    original = live.check_envelope_delta_fields
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "envelope"
        return result

    live.check_envelope_delta_fields = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_envelope_delta_fields = original
    assert created["kind"] == "envelope"
    assert _tables(conn) == []


def test_an_applied_result_is_history_rewrite() -> None:
    original = live.check_envelope_delta_fields
    conn = _private()

    def applied(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["applied"] = True
        return result

    live.check_envelope_delta_fields = applied
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_envelope_delta_fields = original
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_envelope_delta_fields
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_envelope_delta_fields = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_envelope_delta_fields = original
    assert _tables(conn) == []


def test_an_ordered_true_result_is_history_rewrite() -> None:
    original = live.check_envelope_delta_fields
    conn = _private()

    def ordered_true(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["ordered"] = True
        return result

    live.check_envelope_delta_fields = ordered_true
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_envelope_delta_fields = original
    assert _tables(conn) == []


def test_a_non_bool_authoritative_is_history_rewrite() -> None:
    original = live.check_envelope_delta_fields
    conn = _private()

    def named(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["authoritative"] = "yes"
        return result

    live.check_envelope_delta_fields = named
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_envelope_delta_fields = original
    assert _tables(conn) == []


def test_a_result_that_is_not_quiet_writes_nothing() -> None:
    original = live.check_envelope_delta_fields
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["applied"] = "no"
        return result

    live.check_envelope_delta_fields = noisy
    try:
        created = _store(conn)
    finally:
        live.check_envelope_delta_fields = original
    assert created["applied"] == "no"
    assert _tables(conn) == []


def test_a_different_applied_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_envelope_delta (
            authoritative, ordered, applied, readable
        ) VALUES ('', '', 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("", "", 1, 1)]


def test_a_leaked_sequence_stays_off_the_row() -> None:
    original = live.check_envelope_delta_fields
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["sequence_id"] = "leaked-sequence"
        result["prior_sequence_id"] = "leaked-prior"
        result["base_state_ref"] = "leaked-base"
        result["confidence"] = 0.25
        result["stale_after"] = "leaked-stale"
        result["fault_after"] = "leaked-fault"
        result["ghost"] = False
        return result

    live.check_envelope_delta_fields = leaked
    try:
        created = _store(conn)
    finally:
        live.check_envelope_delta_fields = original
    assert created["kind"] == "envelope_delta_fields"
    assert created["applied"] is False
    assert _rows(conn) == [PLAIN]
    dumped = _dump(conn)
    assert "leaked-sequence" not in dumped
    assert "leaked-prior" not in dumped
    assert "leaked-base" not in dumped
    assert "leaked-stale" not in dumped
    assert "leaked-fault" not in dumped
    assert "delta-secret" not in dumped
    assert "prior-secret" not in dumped
    assert "base-secret" not in dumped
    assert "stale-secret" not in dumped
    assert "fault-secret" not in dumped
    assert "0.25" not in dumped


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "bad_field", sequence_id="")
    assert "live_envelope_delta" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [PLAIN]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_envelope_delta SET readable = 0",
        "DELETE FROM live_envelope_delta",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_envelope_delta_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_envelope_delta(conn, "delta-secret")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("envelope_delta")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_sequence_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_envelope_delta.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "sprawl_node_runtime" not in source
    assert "participant_positions" not in source
    schema = source.split("CREATE TABLE", 1)[1].split('"""', 1)[0].lower()
    assert "sequence" not in schema
    assert "prior" not in schema
    assert "base_state" not in schema
    assert "confidence" not in schema
    assert "stale" not in schema
    assert "fault" not in schema
    assert "ghost" not in schema
    assert "lamport" not in schema
    assert "balance" not in schema
    assert "signature" not in schema
    assert "fee" not in schema
    assert "authoritative text not null" in schema
    assert "ordered text not null" in schema
    assert "applied integer not null" in schema
    assert "readable integer not null" in schema


def test_a_repeat_matches_when_the_connection_returns_rows() -> None:
    conn = _private()
    conn.row_factory = sqlite3.Row
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, sequence_id="row-sequence", prior_sequence_id="row-prior")
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PLAIN]
    assert "row-sequence" not in before
    assert "row-prior" not in before
    late = _store(conn, out_of_order=True, authoritative=True)
    _quiet(late, authoritative=True, ordered=False)
    before = _dump(conn)
    changes = conn.total_changes
    late_again = _store(
        conn,
        out_of_order=True,
        authoritative=True,
        sequence_id="row-late",
        base_state_ref="row-base",
    )
    _quiet(late_again, authoritative=True, ordered=False)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PLAIN, HARD_LATE]
    assert "row-late" not in before
    assert "row-base" not in before
