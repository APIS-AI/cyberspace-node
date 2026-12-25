"""A delta envelope is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_delta_envelope as delta  # noqa: E402
import sprawl_live_delta_envelope as live  # noqa: E402


COLUMNS = [
    "event_kind",
    "authoritative",
    "readable",
    "applied",
]

STATE = ("state_delta", 1, 1, 0)
PREDICTION = ("prediction", 0, 1, 0)

EVENT_KINDS = (
    "state_delta",
    "threshold_crossed",
    "alarm",
    "telemetry_sample",
    "prediction",
    "reconciliation",
    "fault",
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-delta-envelope-")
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
        "object_id": "obj-1",
        "artifact_id": None,
        "channel": "pose",
        "event_kind": "state_delta",
        "sequence_id": 3,
        "prior_sequence_id": 2,
        "changed": {"x": 1},
        "full_snapshot": False,
        "issued_at": "2026-10-06T00:00:00Z",
        "authoritative": True,
        "confidence": None,
        "out_of_order": False,
        "disposition": None,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_delta_envelope(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT event_kind, authoritative, readable, applied
            FROM live_delta_envelope
            ORDER BY event_kind, authoritative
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


def _quiet(result: dict[str, object]) -> None:
    assert result["kind"] == "delta_envelope"
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["applied"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "object_id" not in result
    assert "artifact_id" not in result
    assert "channel" not in result
    assert "sequence_id" not in result
    assert "prior_sequence_id" not in result
    assert "changed" not in result
    assert "issued_at" not in result
    assert "confidence" not in result
    assert "disposition" not in result
    assert "out_of_order" not in result
    assert "signature" not in result
    assert "balance" not in result


def _stays_off(dumped: str) -> None:
    assert "obj-1" not in dumped
    assert "obj-2" not in dumped
    assert "art-9" not in dumped
    assert "pose" not in dumped
    assert "2026-10-06" not in dumped
    assert "buffer" not in dumped
    assert "rebase" not in dumped
    assert "0.75" not in dumped
    assert "yaw" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_affordance" not in dumped
    assert "participant_positions" not in dumped


def test_a_delta_records_the_kind_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert created["event_kind"] == "state_delta"
    assert created["authoritative"] is True
    assert _tables(conn) == ["live_delta_envelope"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_delta_envelope)")]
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
        assert "sequence" not in lowered
        assert "object" not in lowered
        assert "changed" not in lowered
        assert "confidence" not in lowered
        assert "disposition" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        object_id="obj-2",
        channel="heading",
        sequence_id=9,
        prior_sequence_id=8,
        changed={"x": 4, "yaw": 0.2},
        issued_at=1710000000,
        confidence=0.75,
    )
    _quiet(again)
    assert again["event_kind"] == "state_delta"
    assert again["authoritative"] is True
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "id_missing", object_id=None, artifact_id=None)
    _refuses(conn, "id_missing", object_id="")
    _refuses(conn, "id_missing", object_id=1)
    _refuses(conn, "id_missing", artifact_id="")
    _refuses(conn, "id_missing", channel="")
    _refuses(conn, "id_missing", channel=None)
    _refuses(conn, "bad_kind", event_kind="inventory")
    _refuses(conn, "bad_kind", event_kind="")
    _refuses(conn, "bad_kind", event_kind=None)
    _refuses(conn, "bad_kind", authoritative=1)
    _refuses(conn, "bad_kind", authoritative=None)
    _refuses(conn, "bad_sequence", sequence_id=-1)
    _refuses(conn, "bad_sequence", sequence_id=True)
    _refuses(conn, "bad_sequence", sequence_id=1.5)
    _refuses(conn, "bad_sequence", prior_sequence_id=-1)
    _refuses(conn, "bad_changed", changed=None)
    _refuses(conn, "bad_changed", changed=["x"])
    _refuses(conn, "raw_dump", full_snapshot=True)
    _refuses(conn, "id_missing", issued_at="")
    _refuses(conn, "id_missing", issued_at=None)
    _refuses(conn, "confidence_missing", authoritative=False, confidence=None)
    _refuses(conn, "confidence_missing", authoritative=False, confidence=1.5)
    _refuses(conn, "confidence_missing", authoritative=False, confidence=True)
    _refuses(conn, "blind_apply", out_of_order=True, disposition=None)
    _refuses(conn, "blind_apply", out_of_order=True, disposition="apply")
    _refuses(conn, "blind_apply", disposition="buffer")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    buffered = _store(conn, out_of_order=True, disposition="buffer")
    _quiet(buffered)
    assert buffered["event_kind"] == "state_delta"
    ghost = _store(
        conn,
        object_id=None,
        artifact_id="art-9",
        event_kind="prediction",
        authoritative=False,
        confidence=0.75,
        prior_sequence_id=None,
        changed={"yaw": 0.2},
    )
    _quiet(ghost)
    assert ghost["event_kind"] == "prediction"
    assert ghost["authoritative"] is False
    same_ghost = _store(
        conn,
        event_kind="prediction",
        authoritative=False,
        confidence=1,
        sequence_id=1,
    )
    _quiet(same_ghost)
    assert _rows(conn) == [PREDICTION, STATE]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "state_delta" in dumped
    assert "prediction" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("id_missing", {"object_id": None, "artifact_id": None}),
        ("id_missing", {"object_id": ""}),
        ("id_missing", {"channel": ""}),
        ("bad_kind", {"event_kind": "inventory"}),
        ("bad_sequence", {"sequence_id": -1}),
        ("bad_changed", {"changed": None}),
        ("raw_dump", {"full_snapshot": True}),
        ("confidence_missing", {"authoritative": False}),
        ("blind_apply", {"out_of_order": True}),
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
    _refuses(conn, "raw_dump", full_snapshot=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_delta_envelope").fetchone()[0] == 0


def test_a_result_that_is_not_a_delta_writes_nothing() -> None:
    original = live.check_delta_envelope
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "scene_card"
        return result

    live.check_delta_envelope = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_delta_envelope = original
    assert created["kind"] == "scene_card"
    assert _tables(conn) == []


def test_an_applied_result_is_history_rewrite() -> None:
    original = live.check_delta_envelope
    conn = _private()

    def applied(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["applied"] = True
        return result

    live.check_delta_envelope = applied
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_delta_envelope = original
    assert _tables(conn) == []


def test_each_kind_and_a_ghost_keep_their_own_row() -> None:
    conn = _private()
    for name in EVENT_KINDS:
        if name == "prediction":
            created = _store(
                conn,
                event_kind=name,
                authoritative=False,
                confidence=0,
            )
            assert created["authoritative"] is False
        else:
            created = _store(conn, event_kind=name)
            assert created["authoritative"] is True
        _quiet(created)
        assert created["event_kind"] == name
    again = _store(conn, event_kind="alarm", sequence_id=40, changed={})
    _quiet(again)
    assert again["event_kind"] == "alarm"
    expected = [
        ("alarm", 1, 1, 0),
        ("fault", 1, 1, 0),
        ("prediction", 0, 1, 0),
        ("reconciliation", 1, 1, 0),
        ("state_delta", 1, 1, 0),
        ("telemetry_sample", 1, 1, 0),
        ("threshold_crossed", 1, 1, 0),
    ]
    assert _rows(conn) == expected
    authoritative_prediction = _store(
        conn,
        event_kind="prediction",
        authoritative=True,
        confidence=None,
    )
    _quiet(authoritative_prediction)
    assert authoritative_prediction["authoritative"] is True
    assert _rows(conn) == [
        ("alarm", 1, 1, 0),
        ("fault", 1, 1, 0),
        ("prediction", 0, 1, 0),
        ("prediction", 1, 1, 0),
        ("reconciliation", 1, 1, 0),
        ("state_delta", 1, 1, 0),
        ("telemetry_sample", 1, 1, 0),
        ("threshold_crossed", 1, 1, 0),
    ]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_delta_envelope (
            event_kind, authoritative, readable, applied
        ) VALUES ('state_delta', 1, 0, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("state_delta", 1, 0, 0)]


def test_a_different_applied_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_delta_envelope (
            event_kind, authoritative, readable, applied
        ) VALUES ('state_delta', 1, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("state_delta", 1, 1, 1)]


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "raw_dump", full_snapshot=True)
    assert "live_delta_envelope" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [STATE]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_delta_envelope SET applied = 1",
        "DELETE FROM live_delta_envelope",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_delta_envelope_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_delta_envelope(conn, "pose")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("channel")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_delta_envelope.py").read_text(encoding="utf-8")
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
    assert "sequence" not in schema
    assert "object" not in schema
    assert "changed" not in schema
    assert "confidence" not in schema
    assert "disposition" not in schema
    assert "issued" not in schema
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
    again = _store(conn, sequence_id=11, changed={"z": 2}, object_id="obj-2")
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [STATE]
