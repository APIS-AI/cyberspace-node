"""A direct envelope is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_direct_envelope as direct  # noqa: E402
import sprawl_live_direct_envelope as live  # noqa: E402


COLUMNS = [
    "recipient_participant_id",
    "proof_present",
    "metadata_allowed",
    "readable",
]

PART = ("part-1", 1, 0, 1)
OTHER = ("part-2", 1, 1, 1)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-direct-envelope-")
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
        "message_id": "msg-secret",
        "room_id": "room-secret",
        "sender_participant_id": "participant-secret",
        "sender_identity_id": "identity-secret",
        "recipient_participant_id": "part-1",
        "auth_proof": "proof-secret",
        "timestamp": "stamp-secret",
        "body_encrypted": "hello-secret",
        "delivery_metadata": {"hop": "meta-secret"},
        "persist_metadata": False,
        "persist_body": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_direct_envelope(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT recipient_participant_id, proof_present, metadata_allowed,
                   readable
            FROM live_direct_envelope
            ORDER BY recipient_participant_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except direct.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    *,
    recipient_participant_id: str = "part-1",
    metadata_allowed: bool = False,
) -> None:
    assert result["kind"] == "direct_envelope"
    assert result["recipient_participant_id"] == recipient_participant_id
    assert result["proof_present"] is True
    assert result["metadata_allowed"] is metadata_allowed
    assert result["body_stored"] is False
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "body" not in result
    assert "body_encrypted" not in result
    assert "auth_proof" not in result
    assert "delivery_metadata" not in result
    assert "message_id" not in result
    assert "room_id" not in result
    assert "signature" not in result
    assert "balance" not in result
    rendered = repr(result)
    assert "hello-secret" not in rendered
    assert "proof-secret" not in rendered
    assert "meta-secret" not in rendered
    assert "msg-secret" not in rendered
    assert "room-secret" not in rendered
    assert "participant-secret" not in rendered
    assert "identity-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "hello-secret" not in dumped
    assert "proof-secret" not in dumped
    assert "meta-secret" not in dumped
    assert "msg-secret" not in dumped
    assert "room-secret" not in dumped
    assert "participant-secret" not in dumped
    assert "identity-secret" not in dumped
    assert "stamp-secret" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_room_envelope" not in dumped
    assert "participant_positions" not in dumped


def test_a_direct_records_the_recipient_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_direct_envelope"]
    names = [
        row[1] for row in conn.execute("PRAGMA table_info(live_direct_envelope)")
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
        assert "auth" not in lowered
        assert "message" not in lowered
        assert "sender" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        body_encrypted="other-body",
        auth_proof="other-proof",
        delivery_metadata={"hop": "other-meta"},
        message_id="msg-2",
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert "other-body" not in _dump(conn)
    assert "other-proof" not in _dump(conn)
    assert "other-meta" not in _dump(conn)
    other = _store(
        conn,
        recipient_participant_id="part-2",
        persist_metadata=True,
        body_encrypted="hall-secret",
        auth_proof="hall-proof",
        delivery_metadata={"hop": "hall-meta"},
    )
    _quiet(other, recipient_participant_id="part-2", metadata_allowed=True)
    before = _dump(conn)
    changes = conn.total_changes
    repeated = _store(
        conn,
        recipient_participant_id="part-2",
        persist_metadata=True,
        body_encrypted="third-body",
        auth_proof="third-proof",
    )
    _quiet(repeated, recipient_participant_id="part-2", metadata_allowed=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "field_missing", message_id="")
    _refuses(conn, "field_missing", auth_proof=None)
    _refuses(conn, "bad_field", body_encrypted=1)
    _refuses(conn, "bad_field", delivery_metadata="nope")
    _refuses(conn, "body_persisted", persist_body=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PART, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "hall-secret" not in dumped
    assert "hall-proof" not in dumped
    assert "hall-meta" not in dumped
    assert "other-body" not in dumped
    assert "nope" not in dumped
    assert "live_direct_envelope" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("field_missing", {"message_id": ""}),
        ("field_missing", {"auth_proof": None}),
        ("field_missing", {"timestamp": ""}),
        ("field_missing", {"recipient_participant_id": ""}),
        ("bad_field", {"body_encrypted": 1}),
        ("bad_field", {"body_encrypted": b"bytes"}),
        ("bad_field", {"delivery_metadata": "nope"}),
        ("body_persisted", {"persist_body": True}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "nope" not in dumped
    assert "bytes" not in dumped
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "body_persisted", persist_body=True)
    _refuses(conn, "field_missing", recipient_participant_id="")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_direct_envelope").fetchone()[0]
    assert count == 0
    assert "hello-secret" not in before
    assert "proof-secret" not in before


def test_a_result_that_is_not_a_direct_writes_nothing() -> None:
    original = live.check_direct_envelope
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "envelope"
        return result

    live.check_direct_envelope = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_direct_envelope = original
    assert created["kind"] == "envelope"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_direct_envelope
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_direct_envelope = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_direct_envelope = original
    assert _tables(conn) == []


def test_a_missing_recipient_writes_nothing() -> None:
    original = live.check_direct_envelope
    conn = _private()

    def nameless(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["recipient_participant_id"] = ""
        return result

    live.check_direct_envelope = nameless
    try:
        created = _store(conn)
    finally:
        live.check_direct_envelope = original
    assert created["recipient_participant_id"] == ""
    assert _tables(conn) == []


def test_a_different_metadata_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_direct_envelope (
            recipient_participant_id, proof_present, metadata_allowed, readable
        ) VALUES ('part-1', 1, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("part-1", 1, 1, 1)]


def test_a_leaked_body_stays_off_the_row() -> None:
    original = live.check_direct_envelope
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["body_encrypted"] = "leaked-body"
        result["auth_proof"] = "leaked-proof"
        result["delivery_metadata"] = {"hop": "leaked-meta"}
        result["message_id"] = "msg-secret"
        return result

    live.check_direct_envelope = leaked
    try:
        created = _store(conn)
    finally:
        live.check_direct_envelope = original
    assert created["kind"] == "direct_envelope"
    assert created["recipient_participant_id"] == "part-1"
    assert _rows(conn) == [PART]
    dumped = _dump(conn)
    assert "leaked-body" not in dumped
    assert "leaked-proof" not in dumped
    assert "leaked-meta" not in dumped
    assert "msg-secret" not in dumped
    assert "hello-secret" not in dumped
    assert "proof-secret" not in dumped
    assert "meta-secret" not in dumped


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "field_missing", message_id="")
    assert "live_direct_envelope" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [PART]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_direct_envelope SET readable = 0",
        "DELETE FROM live_direct_envelope",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_direct_envelope_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_direct_envelope(conn, "part-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("direct_envelope")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_body_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_direct_envelope.py").read_text(encoding="utf-8")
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
    assert "auth_proof" not in schema
    assert "message_id" not in schema
    assert "sender" not in schema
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
    again = _store(conn, body_encrypted="row-body", auth_proof="row-proof")
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PART]
    assert "row-body" not in before
    assert "row-proof" not in before
