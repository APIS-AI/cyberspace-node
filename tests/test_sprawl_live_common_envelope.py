"""A common envelope is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_envelope_common as envelope  # noqa: E402
import sprawl_live_common_envelope as live  # noqa: E402


COLUMNS = [
    "message_id",
    "room_id",
    "sender_participant_id",
    "sender_identity_id",
    "message_kind",
    "target",
    "proof_present",
    "readable",
]

ROOM = ("msg-1", "room-1", "part-1", "ident-1", "zmap", "room", 1, 1)
PLUGIN = ("msg-1", "room-1", "part-1", "ident-1", "zmap", "plugin", 1, 1)
OTHER = ("msg-2", "room-1", "part-1", "ident-1", "zmap", "room", 1, 1)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-common-envelope-")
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
        "message_id": "msg-1",
        "room_id": "room-1",
        "sender_participant_id": "part-1",
        "sender_identity_id": "ident-1",
        "message_kind": "zmap",
        "target": "room",
        "timestamp": "2026-10-07T00:00:00Z",
        "auth_proof": "login:session:msg-1",
        "body": "hello",
    }
    body.update(overrides)
    return live.store_common_envelope(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT message_id, room_id, sender_participant_id,
                   sender_identity_id, message_kind, target,
                   proof_present, readable
            FROM live_common_envelope
            ORDER BY message_id, room_id, sender_participant_id,
                     sender_identity_id, message_kind, target
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except envelope.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    *,
    message_id: str = "msg-1",
    target: str = "room",
) -> None:
    assert result["kind"] == "envelope"
    assert result["message_id"] == message_id
    assert result["room_id"] == "room-1"
    assert result["sender_participant_id"] == "part-1"
    assert result["sender_identity_id"] == "ident-1"
    assert result["message_kind"] == "zmap"
    assert result["target"] == target
    assert result["proof_present"] is True
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "body" not in result
    assert "auth_proof" not in result
    assert "timestamp" not in result
    assert "signature" not in result
    assert "balance" not in result


def _stays_off(dumped: str) -> None:
    assert "hello" not in dumped
    assert "login:session" not in dumped
    assert "2026-10-07" not in dumped
    assert "auth_proof" not in dumped
    assert "timestamp" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_latency_tier" not in dumped
    assert "participant_positions" not in dumped


def test_an_envelope_records_the_proof_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_common_envelope"]
    names = [
        row[1] for row in conn.execute("PRAGMA table_info(live_common_envelope)")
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
        assert "body" not in lowered
        assert "timestamp" not in lowered
        assert "auth" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        body="second-line",
        timestamp="later",
        auth_proof="other-proof",
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    empty = _store(conn, body="")
    _quiet(empty)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    other_target = _store(conn, target="plugin")
    _quiet(other_target, target="plugin")
    other_message = _store(conn, message_id="msg-2", body="elsewhere")
    _quiet(other_message, message_id="msg-2")
    before = _dump(conn)
    changes = conn.total_changes
    repeated = _store(conn, message_id="msg-2", body="again-elsewhere")
    _quiet(repeated, message_id="msg-2")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "field_missing", message_id="")
    _refuses(conn, "field_missing", message_id=None)
    _refuses(conn, "field_missing", auth_proof="")
    _refuses(conn, "body_missing", body=None)
    _refuses(conn, "bad_field", body=1)
    _refuses(conn, "bad_field", artifact_links="not-a-list")
    _refuses(conn, "bad_field", holds_sol=True)
    _refuses(conn, "bad_field", writes_balance=True)
    _refuses(conn, "bad_field", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PLUGIN, ROOM, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "second-line" not in dumped
    assert "elsewhere" not in dumped
    assert "live_common_envelope" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("field_missing", {"message_id": ""}),
        ("field_missing", {"room_id": None}),
        ("field_missing", {"timestamp": ""}),
        ("field_missing", {"auth_proof": None}),
        ("body_missing", {"body": None}),
        ("bad_field", {"body": 1}),
        ("bad_field", {"artifact_links": "not-a-list"}),
        ("bad_field", {"holds_sol": True}),
        ("bad_field", {"writes_balance": True}),
        ("bad_field", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "body_missing", body=None)
    _refuses(conn, "bad_field", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert (
        conn.execute("SELECT COUNT(*) FROM live_common_envelope").fetchone()[0] == 0
    )


def test_a_result_that_is_not_an_envelope_writes_nothing() -> None:
    original = live.check_common_envelope
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "latency_tier"
        return result

    live.check_common_envelope = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_common_envelope = original
    assert created["kind"] == "latency_tier"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_common_envelope
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_common_envelope = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_common_envelope = original
    assert _tables(conn) == []


def test_a_missing_proof_from_the_check_is_history_rewrite() -> None:
    original = live.check_common_envelope
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["proof_present"] = False
        return result

    live.check_common_envelope = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_common_envelope = original
    assert _tables(conn) == []


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_common_envelope (
            message_id, room_id, sender_participant_id, sender_identity_id,
            message_kind, target, proof_present, readable
        ) VALUES ('msg-1', 'room-1', 'part-1', 'ident-1', 'zmap', 'room', 1, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [
        ("msg-1", "room-1", "part-1", "ident-1", "zmap", "room", 1, 0)
    ]


def test_a_missing_proof_on_the_row_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_common_envelope (
            message_id, room_id, sender_participant_id, sender_identity_id,
            message_kind, target, proof_present, readable
        ) VALUES ('msg-1', 'room-1', 'part-1', 'ident-1', 'zmap', 'room', 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [
        ("msg-1", "room-1", "part-1", "ident-1", "zmap", "room", 0, 1)
    ]


def test_a_leaked_body_stays_off_the_row() -> None:
    original = live.check_common_envelope
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["body"] = "hello-leaked"
        result["auth_proof"] = "login:session:leaked"
        result["timestamp"] = "2026-10-07T00:00:00Z"
        return result

    live.check_common_envelope = leaked
    try:
        created = _store(conn)
    finally:
        live.check_common_envelope = original
    assert created["kind"] == "envelope"
    assert created["proof_present"] is True
    assert _rows(conn) == [ROOM]
    dumped = _dump(conn)
    assert "hello-leaked" not in dumped
    assert "login:session" not in dumped
    assert "2026-10-07" not in dumped
    _stays_off(dumped)


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "body_missing", body=None)
    assert "live_common_envelope" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [ROOM]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_common_envelope SET readable = 0",
        "DELETE FROM live_common_envelope",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_common_envelope_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_common_envelope(conn, "msg-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("message_id")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_common_envelope.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "sprawl_node_runtime" not in source
    assert "participant_positions" not in source
    schema = source.split("CREATE TABLE", 1)[1].split('"""', 1)[0].lower()
    assert "body" not in schema
    assert "timestamp" not in schema
    assert "auth_proof" not in schema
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
    again = _store(conn, body="second-line")
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROOM]
