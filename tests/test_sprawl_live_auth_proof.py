"""An auth proof is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_auth_proof as proofs  # noqa: E402
import sprawl_live_auth_proof as live  # noqa: E402


COLUMNS = [
    "participant_id",
    "proof_bound",
    "single_use",
    "readable",
]

PART = ("part-1", 1, 1, 1)
OTHER = ("part-2", 1, 1, 1)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-auth-proof-")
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
        "login_id": "login-1",
        "session_token": "tok",
        "client_message_id": "msg-1",
        "participant_id": "part-1",
        "bound_login_id": "login-1",
        "bound_session_token": "tok",
        "bound_participant_id": "part-1",
        "already_used": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_auth_proof(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT participant_id, proof_bound, single_use, readable
            FROM live_auth_proof
            ORDER BY participant_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except proofs.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    *,
    participant_id: str = "part-1",
) -> None:
    assert result["kind"] == "auth_proof"
    assert result["participant_id"] == participant_id
    assert result["proof_bound"] is True
    assert result["single_use"] is True
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "session_token" not in result
    assert "bound_session_token" not in result
    assert "login_id" not in result
    assert "client_message_id" not in result
    assert "signature" not in result
    assert "balance" not in result
    rendered = repr(result)
    assert "tok" not in rendered
    assert "login-1" not in rendered
    assert "msg-1" not in rendered


def _stays_off(dumped: str) -> None:
    assert "tok" not in dumped
    assert "login-1" not in dumped
    assert "msg-1" not in dumped
    assert "login-1:tok:msg-1" not in dumped
    assert "session_token" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_message_kind" not in dumped
    assert "participant_positions" not in dumped


def test_a_proof_records_the_participant_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_auth_proof"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_auth_proof)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "signature" not in lowered
        assert "token" not in lowered
        assert "login" not in lowered
        assert "message" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        session_token="other-secret",
        bound_session_token="other-secret",
        client_message_id="msg-2",
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert "other-secret" not in _dump(conn)
    other = _store(
        conn,
        participant_id="part-2",
        bound_participant_id="part-2",
        session_token="part-two-secret",
        bound_session_token="part-two-secret",
        client_message_id="msg-9",
    )
    _quiet(other, participant_id="part-2")
    before = _dump(conn)
    changes = conn.total_changes
    repeated = _store(conn, client_message_id="msg-3")
    _quiet(repeated)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "proof_empty", login_id="")
    _refuses(conn, "proof_empty", session_token=None)
    _refuses(conn, "malformed", client_message_id="msg:split")
    _refuses(conn, "bad_binding", bound_login_id="other-login")
    _refuses(conn, "bad_binding", bound_session_token="other")
    _refuses(conn, "replayed", already_used=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PART, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "part-two-secret" not in dumped
    assert "other-secret" not in dumped
    assert "live_auth_proof" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("proof_empty", {"login_id": ""}),
        ("proof_empty", {"session_token": None}),
        ("proof_empty", {"client_message_id": ""}),
        ("malformed", {"client_message_id": "msg:split"}),
        ("malformed", {"session_token": "to:k", "bound_session_token": "to:k"}),
        ("bad_binding", {"bound_login_id": "other-login"}),
        ("bad_binding", {"bound_participant_id": "other-part"}),
        ("replayed", {"already_used": True}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "to:k" not in dumped
    assert "other-login" not in dumped
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "replayed", already_used=True)
    _refuses(conn, "bad_binding", bound_session_token="other")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_auth_proof").fetchone()[0] == 0
    assert "tok" not in before


def test_a_result_that_is_not_a_proof_writes_nothing() -> None:
    original = live.check_auth_proof
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "envelope"
        return result

    live.check_auth_proof = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_auth_proof = original
    assert created["kind"] == "envelope"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_auth_proof
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_auth_proof = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_auth_proof = original
    assert _tables(conn) == []


def test_a_missing_participant_writes_nothing() -> None:
    original = live.check_auth_proof
    conn = _private()

    def nameless(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["participant_id"] = ""
        return result

    live.check_auth_proof = nameless
    try:
        created = _store(conn)
    finally:
        live.check_auth_proof = original
    assert created["participant_id"] == ""
    assert _tables(conn) == []


def test_a_different_bound_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_auth_proof (
            participant_id, proof_bound, single_use, readable
        ) VALUES ('part-1', 0, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("part-1", 0, 1, 1)]


def test_a_leaked_token_stays_off_the_row() -> None:
    original = live.check_auth_proof
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["session_token"] = "leaked-secret"
        result["login_id"] = "login-1"
        result["client_message_id"] = "msg-1"
        return result

    live.check_auth_proof = leaked
    try:
        created = _store(conn)
    finally:
        live.check_auth_proof = original
    assert created["kind"] == "auth_proof"
    assert created["participant_id"] == "part-1"
    assert _rows(conn) == [PART]
    dumped = _dump(conn)
    assert "leaked-secret" not in dumped
    assert "login-1" not in dumped
    assert "msg-1" not in dumped
    assert "tok" not in dumped


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "proof_empty", session_token="")
    assert "live_auth_proof" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [PART]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_auth_proof SET readable = 0",
        "DELETE FROM live_auth_proof",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_auth_proof_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_auth_proof(conn, "login-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("auth_proof")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_token_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_auth_proof.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "sprawl_node_runtime" not in source
    assert "participant_positions" not in source
    schema = source.split("CREATE TABLE", 1)[1].split('"""', 1)[0].lower()
    assert "session_token" not in schema
    assert "login_id" not in schema
    assert "client_message_id" not in schema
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
    again = _store(conn, client_message_id="msg-4")
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PART]
    assert "msg-4" not in before
