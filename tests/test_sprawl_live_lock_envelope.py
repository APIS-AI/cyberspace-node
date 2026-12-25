"""A lock envelope is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_lock_envelope as lock  # noqa: E402
import sprawl_live_lock_envelope as live  # noqa: E402


COLUMNS = [
    "lock_kind",
    "artifact_id",
    "owner_moved",
    "readable",
]

REQUEST = ("request_lock", "art-1", 0, 1)
RELEASE = ("release_lock", "art-1", 0, 1)
HELD = ("locked_by", "art-2", 0, 1)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-lock-envelope-")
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
        "lock_kind": "request_lock",
        "artifact_id": "art-1",
        "auth_proof": "proof-secret",
        "sender_participant_id": "part-secret",
        "sender_identity_id": "id-secret",
        "ttl_seconds": 30,
        "locked_by_participant_id": "held-part-secret",
        "locked_by_identity_id": "held-id-secret",
        "locked_at": "t0-secret",
        "expires_at": "t1-secret",
        "moves_owner": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_lock_envelope(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT lock_kind, artifact_id, owner_moved, readable
            FROM live_lock_envelope
            ORDER BY lock_kind, artifact_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except lock.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    *,
    lock_kind: str = "request_lock",
    artifact_id: str = "art-1",
) -> None:
    assert result["kind"] == "lock_envelope"
    assert result["lock_kind"] == lock_kind
    assert result["artifact_id"] == artifact_id
    assert result["owner_moved"] is False
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "auth_proof" not in result
    assert "sender_participant_id" not in result
    assert "sender_identity_id" not in result
    assert "ttl_seconds" not in result
    assert "locked_by_participant_id" not in result
    assert "locked_at" not in result
    assert "expires_at" not in result
    assert "signature" not in result
    assert "balance" not in result
    rendered = repr(result)
    assert "proof-secret" not in rendered
    assert "part-secret" not in rendered
    assert "id-secret" not in rendered
    assert "held-part-secret" not in rendered
    assert "t0-secret" not in rendered
    assert "t1-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "proof-secret" not in dumped
    assert "part-secret" not in dumped
    assert "id-secret" not in dumped
    assert "held-part-secret" not in dumped
    assert "held-id-secret" not in dumped
    assert "t0-secret" not in dumped
    assert "t1-secret" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_direct_envelope" not in dumped
    assert "participant_positions" not in dumped


def test_a_lock_records_the_kind_and_the_artifact_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_lock_envelope"]
    names = [
        row[1] for row in conn.execute("PRAGMA table_info(live_lock_envelope)")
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
        assert "auth" not in lowered
        assert "sender" not in lowered
        assert "ttl" not in lowered
        assert "locked_at" not in lowered
        assert "expires" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        auth_proof="other-proof",
        sender_participant_id="other-part",
        sender_identity_id="other-id",
        ttl_seconds=90,
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert "other-proof" not in _dump(conn)
    assert "other-part" not in _dump(conn)
    released = _store(conn, lock_kind="release_lock")
    _quiet(released, lock_kind="release_lock")
    before = _dump(conn)
    changes = conn.total_changes
    repeated = _store(
        conn,
        lock_kind="release_lock",
        auth_proof="third-proof",
        sender_identity_id="third-id",
    )
    _quiet(repeated, lock_kind="release_lock")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    held = _store(conn, lock_kind="locked_by", artifact_id="art-2")
    _quiet(held, lock_kind="locked_by", artifact_id="art-2")
    before = _dump(conn)
    changes = conn.total_changes
    held_again = _store(
        conn,
        lock_kind="locked_by",
        artifact_id="art-2",
        locked_by_participant_id="other-held",
        locked_at="other-t0",
        expires_at="other-t1",
    )
    _quiet(held_again, lock_kind="locked_by", artifact_id="art-2")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "bad_kind", lock_kind="REQUEST_LOCK")
    _refuses(conn, "field_missing", artifact_id="")
    _refuses(conn, "field_missing", sender_participant_id="")
    _refuses(conn, "bad_ttl", ttl_seconds=0)
    _refuses(conn, "bad_ttl", ttl_seconds=True)
    _refuses(conn, "ownership_moved", moves_owner=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [HELD, RELEASE, REQUEST]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "other-proof" not in dumped
    assert "other-part" not in dumped
    assert "third-proof" not in dumped
    assert "other-held" not in dumped
    assert "other-t0" not in dumped
    assert "live_lock_envelope" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("bad_kind", {"lock_kind": "REQUEST_LOCK"}),
        ("field_missing", {"artifact_id": ""}),
        ("field_missing", {"sender_participant_id": None}),
        ("field_missing", {"auth_proof": ""}),
        ("bad_ttl", {"ttl_seconds": 0}),
        ("bad_ttl", {"ttl_seconds": True}),
        ("ownership_moved", {"moves_owner": True}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
        ("field_missing", {"lock_kind": "release_lock", "sender_identity_id": ""}),
        ("field_missing", {"lock_kind": "locked_by", "locked_at": ""}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "ownership_moved", moves_owner=True)
    _refuses(conn, "field_missing", artifact_id="")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_lock_envelope").fetchone()[0]
    assert count == 0
    assert "proof-secret" not in before
    assert "part-secret" not in before


def test_a_result_that_is_not_a_lock_writes_nothing() -> None:
    original = live.check_lock_envelope
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "envelope"
        return result

    live.check_lock_envelope = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_lock_envelope = original
    assert created["kind"] == "envelope"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_lock_envelope
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_lock_envelope = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_lock_envelope = original
    assert _tables(conn) == []


def test_an_owner_moved_result_is_history_rewrite() -> None:
    original = live.check_lock_envelope
    conn = _private()

    def moved(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["owner_moved"] = True
        return result

    live.check_lock_envelope = moved
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_lock_envelope = original
    assert _tables(conn) == []


def test_a_missing_artifact_writes_nothing() -> None:
    original = live.check_lock_envelope
    conn = _private()

    def nameless(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["artifact_id"] = ""
        return result

    live.check_lock_envelope = nameless
    try:
        created = _store(conn)
    finally:
        live.check_lock_envelope = original
    assert created["artifact_id"] == ""
    assert _tables(conn) == []


def test_a_different_owner_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_lock_envelope (
            lock_kind, artifact_id, owner_moved, readable
        ) VALUES ('request_lock', 'art-1', 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("request_lock", "art-1", 1, 1)]


def test_a_leaked_proof_stays_off_the_row() -> None:
    original = live.check_lock_envelope
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["auth_proof"] = "leaked-proof"
        result["sender_participant_id"] = "leaked-part"
        result["ttl_seconds"] = 30
        result["locked_at"] = "leaked-t0"
        return result

    live.check_lock_envelope = leaked
    try:
        created = _store(conn)
    finally:
        live.check_lock_envelope = original
    assert created["kind"] == "lock_envelope"
    assert created["artifact_id"] == "art-1"
    assert _rows(conn) == [REQUEST]
    dumped = _dump(conn)
    assert "leaked-proof" not in dumped
    assert "leaked-part" not in dumped
    assert "leaked-t0" not in dumped
    assert "proof-secret" not in dumped
    assert "part-secret" not in dumped
    assert "t0-secret" not in dumped


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "bad_kind", lock_kind="nope")
    assert "live_lock_envelope" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [REQUEST]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_lock_envelope SET readable = 0",
        "DELETE FROM live_lock_envelope",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_lock_envelope_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_lock_envelope(conn, "request_lock")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("lock_envelope")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_proof_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_lock_envelope.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "sprawl_node_runtime" not in source
    assert "participant_positions" not in source
    schema = source.split("CREATE TABLE", 1)[1].split('"""', 1)[0].lower()
    assert "auth_proof" not in schema
    assert "sender" not in schema
    assert "ttl" not in schema
    assert "locked_at" not in schema
    assert "expires" not in schema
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
    again = _store(conn, auth_proof="row-proof", sender_participant_id="row-part")
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [REQUEST]
    assert "row-proof" not in before
    assert "row-part" not in before
