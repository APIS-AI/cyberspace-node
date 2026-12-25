from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_request as live  # noqa: E402
import sprawl_request as requests  # noqa: E402


COLUMNS = [
    "request_id",
    "request_kind",
    "sender_identity_id",
    "recipient_identity_id",
    "subject_kind",
    "subject_ref",
    "request_state",
]

PENDING = (
    "req-1",
    "group.membership",
    "alice",
    "bob",
    "group",
    "group-builders",
    "pending",
)
ACCEPTED = (
    "req-1",
    "group.membership",
    "alice",
    "bob",
    "group",
    "group-builders",
    "accepted",
)
FRIEND = (
    "req-2",
    "friend.request",
    "alice",
    "bob",
    "identity",
    "bob",
    "pending",
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-request-")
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
        "request_id": "req-1",
        "request_kind": "group.membership",
        "sender_identity_id": "alice",
        "recipient_identity_id": "bob",
        "subject_kind": "group",
        "subject_ref": "group-builders",
        "request_state": "pending",
        "payload_summary": "ask-unstored",
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "collects_fee": False,
        "governance_already": False,
        "ordinary_public": False,
    }
    body.update(overrides)
    return live.store_request(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT request_id, request_kind, sender_identity_id,
                   recipient_identity_id, subject_kind, subject_ref, request_state
            FROM live_request
            ORDER BY request_id, request_state
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except requests.RequestError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result["kind"] == "request"
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert result["collects_fee"] is False
    assert "signature" not in result
    assert "balance" not in result


def _stays_off(dumped: str) -> None:
    assert "ask-unstored" not in dumped
    assert "payment" not in dumped
    assert "req-paid" not in dumped
    assert "req-public" not in dumped
    assert "req-covered" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped


def test_a_request_records_the_parties_and_not_the_summary() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert created["request_id"] == "req-1"
    assert created["request_state"] == "pending"
    assert created["payload_summary"] == "ask-unstored"
    assert _tables(conn) == ["live_request"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_request)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "signature" not in lowered
        assert "payload" not in lowered
        assert "summary" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "not_a_payment", request_id="req-paid", request_kind="payment")
    _refuses(conn, "governance_covers", request_id="req-covered", governance_already=True)
    _refuses(conn, "public_act", request_id="req-public", ordinary_public=True)
    _refuses(conn, "collects_fee", request_id="req-fee", collects_fee=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    accepted = _store(conn, request_state="accepted")
    _quiet(accepted)
    assert accepted["request_state"] == "accepted"
    declined = _store(conn, request_state="declined")
    expired = _store(conn, request_state="expired")
    revoked = _store(conn, request_state="revoked")
    _quiet(declined)
    _quiet(expired)
    _quiet(revoked)
    friend = _store(
        conn,
        request_id="req-2",
        request_kind="friend.request",
        subject_kind="identity",
        subject_ref="bob",
    )
    _quiet(friend)
    assert friend["subject_kind"] == "identity"
    repeat_friend = _store(
        conn,
        request_id="req-2",
        request_kind="friend.request",
        subject_kind="identity",
        subject_ref="bob",
    )
    _quiet(repeat_friend)
    assert _rows(conn) == [
        ACCEPTED,
        ("req-1", "group.membership", "alice", "bob", "group", "group-builders", "declined"),
        ("req-1", "group.membership", "alice", "bob", "group", "group-builders", "expired"),
        PENDING,
        ("req-1", "group.membership", "alice", "bob", "group", "group-builders", "revoked"),
        FRIEND,
    ]
    dumped = _dump(conn)
    assert "group.membership" in dumped
    assert "friend.request" in dumped
    _stays_off(dumped)


def test_a_refused_request_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("not_a_payment", {"request_id": "req-paid", "request_kind": "payment"}),
        ("kind_missing", {"request_kind": ""}),
        ("id_missing", {"request_id": ""}),
        ("bad_subject", {"subject_kind": "wallet"}),
        ("bad_state", {"request_state": "paid"}),
        ("governance_covers", {"request_id": "req-covered", "governance_already": True}),
        ("public_act", {"request_id": "req-public", "ordinary_public": True}),
        ("collects_fee", {"collects_fee": True}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    assert "req-1" not in dumped
    _stays_off(dumped)

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "not_a_payment", request_id="req-paid", request_kind="payment")
    _refuses(conn, "public_act", request_id="req-public", ordinary_public=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_request").fetchone()[0] == 0


def test_a_changed_party_leaves_the_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_request (
            request_id, request_kind, sender_identity_id, recipient_identity_id,
            subject_kind, subject_ref, request_state
        ) VALUES (
            'req-1', 'group.membership', 'carol', 'bob',
            'group', 'group-builders', 'pending'
        )
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    _refuses(conn, "not_a_payment", request_id="req-paid", request_kind="payment")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [
        (
            "req-1",
            "group.membership",
            "carol",
            "bob",
            "group",
            "group-builders",
            "pending",
        )
    ]
    other = _store(conn, request_state="accepted")
    _quiet(other)
    assert other["sender_identity_id"] == "alice"
    assert _rows(conn) == [
        ACCEPTED,
        (
            "req-1",
            "group.membership",
            "carol",
            "bob",
            "group",
            "group-builders",
            "pending",
        ),
    ]
    _stays_off(_dump(conn))


def test_a_flag_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_request
    for field in ("stored", "holds_sol", "collects_fee"):
        conn = _private()

        def not_a_bool(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = "yes"
            return result

        live.check_request = not_a_bool
        try:
            created = _store(conn)
        finally:
            live.check_request = original
        assert created[field] == "yes"
        assert _tables(conn) == []
        dumped = _dump(conn)
        assert "req-1" not in dumped
        _stays_off(dumped)


def test_a_recorded_string_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_request
    conn = _private()

    def not_text(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["request_id"] = 7
        return result

    live.check_request = not_text
    try:
        created = _store(conn)
    finally:
        live.check_request = original
    assert created["request_id"] == 7
    assert created["stored"] is False
    assert _tables(conn) == []

    conn = _private()

    def paid(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["request_kind"] = "payment"
        return result

    live.check_request = paid
    try:
        created = _store(conn, request_id="req-paid")
    finally:
        live.check_request = original
    assert created["request_kind"] == "payment"
    assert _tables(conn) == []
    assert "req-paid" not in _dump(conn)
    assert "payment" not in _dump(conn)


def test_a_stored_claim_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_request

    def claimed(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_request = claimed
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_request = original

    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_request = claimed
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [PENDING]
    finally:
        live.check_request = original


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "not_a_payment", request_id="req-paid", request_kind="payment")
    assert "live_request" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [PENDING]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_request SET sender_identity_id = 'carol'",
        "DELETE FROM live_request",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_request_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_request(conn, "req-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("request")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_request.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
