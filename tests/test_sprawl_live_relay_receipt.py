"""A relay receipt is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_relay_receipt as live  # noqa: E402
import sprawl_relay_receipt as receipt  # noqa: E402


COLUMNS = [
    "receipt_kind",
    "eligible_to_store",
    "settles_token",
    "readable",
]

FORWARDED = ("forwarded", 1, 0, 1)
ACCEPTED = ("accepted", 1, 0, 1)
DELIVERED = ("delivered", 1, 0, 1)
CLOSED = ("session_closed", 1, 0, 1)

_FIELDS = {
    "receipt_id": "rcpt-receipt-secret",
    "receipt_nonce": "nonce-receipt-secret",
    "relay_id": "relay-receipt-secret",
    "relay_session_id": "sess-receipt-secret",
    "destination_node_id": "node-receipt-secret",
    "receipt_kind": "forwarded",
    "packet_count": 2,
    "byte_count": 128,
    "issued_at": "issued-receipt-secret",
    "expires_at": "expires-receipt-secret",
    "signature": "sig-receipt-secret",
    "destination_accepted": True,
    "store": False,
    "token_mint": False,
    "staking": False,
    "slashing": False,
    "treasury_settlement": False,
    "reward": False,
    "on_chain_reputation": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
    "metadata": None,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-relay-receipt-")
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
    fields = dict(_FIELDS)
    fields.update(overrides)
    return live.store_relay_receipt(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT receipt_kind, eligible_to_store, settles_token, readable
            FROM live_relay_receipt
            ORDER BY receipt_kind
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except receipt.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], kind: str = "forwarded") -> None:
    assert result == {
        "kind": "relay_receipt",
        "readable": True,
        "stored": False,
        "eligible_to_store": True,
        "receipt_kind": kind,
        "settles_token": False,
    }
    rendered = repr(result)
    assert "rcpt-receipt-secret" not in rendered
    assert "rcpt-receipt-again" not in rendered
    assert "nonce-receipt-secret" not in rendered
    assert "nonce-receipt-again" not in rendered
    assert "sig-receipt-secret" not in rendered
    assert "sig-receipt-again" not in rendered
    assert "relay-receipt-secret" not in rendered
    assert "sess-receipt-secret" not in rendered
    assert "node-receipt-secret" not in rendered
    assert "issued-receipt-secret" not in rendered
    assert "expires-receipt-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "rcpt-receipt-secret" not in dumped
    assert "rcpt-receipt-again" not in dumped
    assert "nonce-receipt-secret" not in dumped
    assert "nonce-receipt-again" not in dumped
    assert "sig-receipt-secret" not in dumped
    assert "sig-receipt-again" not in dumped
    assert "relay-receipt-secret" not in dumped
    assert "relay-receipt-again" not in dumped
    assert "sess-receipt-secret" not in dumped
    assert "sess-receipt-again" not in dumped
    assert "node-receipt-secret" not in dumped
    assert "node-receipt-again" not in dumped
    assert "issued-receipt-secret" not in dumped
    assert "issued-receipt-again" not in dumped
    assert "expires-receipt-secret" not in dumped
    assert "expires-receipt-again" not in dumped
    assert "leaked-signature" not in dumped
    assert "leaked-nonce" not in dumped
    assert "leaked-receipt" not in dumped
    assert "receipt_id" not in dumped
    assert "receipt_nonce" not in dumped
    assert "signature" not in dumped
    assert "packet_count" not in dumped
    assert "byte_count" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_relay_session" not in dumped
    assert "participant_positions" not in dumped


def test_a_receipt_records_the_kind_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_relay_receipt"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_relay_receipt)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "nonce" not in lowered
        assert "signature" not in lowered
        assert "packet" not in lowered
        assert "byte" not in lowered
        assert "issued" not in lowered
        assert "expire" not in lowered
        assert "session" not in lowered
        assert "relay_id" not in lowered
        assert "destination" not in lowered
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        receipt_id="rcpt-receipt-again",
        receipt_nonce="nonce-receipt-again",
        relay_id="relay-receipt-again",
        relay_session_id="sess-receipt-again",
        destination_node_id="node-receipt-again",
        packet_count=9,
        byte_count=0,
        issued_at="issued-receipt-again",
        expires_at="expires-receipt-again",
        signature="sig-receipt-again",
        metadata={"ignored": "meta-receipt-secret"},
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    accepted = _store(conn, receipt_kind="accepted")
    _quiet(accepted, "accepted")
    before = _dump(conn)
    changes = conn.total_changes
    accepted_again = _store(
        conn,
        receipt_kind="accepted",
        signature="sig-receipt-again",
    )
    _quiet(accepted_again, "accepted")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    delivered = _store(conn, receipt_kind="delivered")
    _quiet(delivered, "delivered")
    closed = _store(
        conn,
        receipt_kind="session_closed",
        destination_accepted=False,
    )
    _quiet(closed, "session_closed")
    before = _dump(conn)
    changes = conn.total_changes
    closed_again = _store(
        conn,
        receipt_kind="session_closed",
        signature="sig-receipt-again",
    )
    _quiet(closed_again, "session_closed")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "field_missing", receipt_id="")
    _refuses(conn, "field_missing", signature="")
    _refuses(conn, "field_missing", relay_session_id=None)
    _refuses(conn, "bad_kind", receipt_kind="")
    _refuses(conn, "bad_kind", receipt_kind="settled")
    _refuses(conn, "bad_kind", receipt_kind="Forwarded")
    _refuses(conn, "bad_count", packet_count=-1)
    _refuses(conn, "bad_count", byte_count=None)
    _refuses(conn, "not_accepted", destination_accepted=False)
    _refuses(conn, "not_accepted", receipt_kind="accepted", destination_accepted=False)
    _refuses(conn, "not_accepted", receipt_kind="delivered", destination_accepted=False)
    _refuses(conn, "stores_receipt", store=True)
    _refuses(conn, "deferred_economics", token_mint=True)
    _refuses(conn, "deferred_economics", staking=True)
    _refuses(conn, "deferred_economics", slashing=True)
    _refuses(conn, "deferred_economics", treasury_settlement=True)
    _refuses(conn, "deferred_economics", reward=True)
    _refuses(conn, "deferred_economics", on_chain_reputation=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ACCEPTED, DELIVERED, FORWARDED, CLOSED]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_relay_receipt" in dumped
    assert "meta-receipt-secret" not in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("field_missing", {"receipt_id": ""}),
        ("field_missing", {"receipt_id": None}),
        ("field_missing", {"receipt_nonce": ""}),
        ("field_missing", {"relay_id": ""}),
        ("field_missing", {"relay_session_id": ""}),
        ("field_missing", {"destination_node_id": ""}),
        ("field_missing", {"issued_at": ""}),
        ("field_missing", {"expires_at": None}),
        ("field_missing", {"signature": ""}),
        ("bad_kind", {"receipt_kind": ""}),
        ("bad_kind", {"receipt_kind": None}),
        ("bad_kind", {"receipt_kind": "settled"}),
        ("bad_count", {"packet_count": -1}),
        ("bad_count", {"byte_count": True}),
        ("bad_count", {"packet_count": None}),
        ("not_accepted", {"destination_accepted": False}),
        ("stores_receipt", {"store": True}),
        ("deferred_economics", {"token_mint": True}),
        ("deferred_economics", {"reward": True}),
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
    _refuses(conn, "field_missing", signature=None)
    _refuses(conn, "bad_kind", receipt_kind="settled")
    _refuses(conn, "stores_receipt", store=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_relay_receipt").fetchone()[0]
    assert count == 0
    assert "sig-receipt-secret" not in before
    assert "settled" not in before


def test_a_result_that_is_not_a_receipt_writes_nothing() -> None:
    original = live.check_relay_receipt
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "receipt"
        return result

    live.check_relay_receipt = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_relay_receipt = original
    assert created["kind"] == "receipt"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_relay_receipt
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_relay_receipt = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_receipt = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_relay_receipt
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_relay_receipt = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_receipt = original
    assert _tables(conn) == []


def test_an_ineligible_result_is_history_rewrite() -> None:
    original = live.check_relay_receipt
    conn = _private()

    def ineligible(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["eligible_to_store"] = False
        return result

    live.check_relay_receipt = ineligible
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_receipt = original
    assert _tables(conn) == []


def test_a_token_settlement_is_history_rewrite() -> None:
    original = live.check_relay_receipt
    conn = _private()

    def settled(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["settles_token"] = True
        return result

    live.check_relay_receipt = settled
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_receipt = original
    assert _tables(conn) == []


def test_a_kind_outside_the_four_is_history_rewrite() -> None:
    original = live.check_relay_receipt
    conn = _private()

    def deferred(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["receipt_kind"] = "settled"
        return result

    live.check_relay_receipt = deferred
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_receipt = original
    assert _tables(conn) == []
    assert "settled" not in _dump(conn)


def test_a_missing_kind_is_history_rewrite() -> None:
    original = live.check_relay_receipt
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["receipt_kind"]
        return result

    live.check_relay_receipt = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_receipt = original
    assert _tables(conn) == []


def test_a_result_that_is_not_quiet_writes_nothing() -> None:
    original = live.check_relay_receipt
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["eligible_to_store"] = "yes"
        return result

    live.check_relay_receipt = noisy
    try:
        created = _store(conn)
    finally:
        live.check_relay_receipt = original
    assert created["eligible_to_store"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_relay_receipt
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_relay_receipt = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_receipt = original
    assert _tables(conn) == []


def test_a_stored_receipt_flag_on_the_result_is_history_rewrite() -> None:
    original = live.check_relay_receipt
    conn = _private()

    def storing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["store"] = True
        return result

    live.check_relay_receipt = storing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_receipt = original
    assert _tables(conn) == []


def test_deferred_economics_on_the_result_is_history_rewrite() -> None:
    original = live.check_relay_receipt
    conn = _private()

    def rewarded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["reward"] = True
        return result

    live.check_relay_receipt = rewarded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_receipt = original
    assert _tables(conn) == []


def test_a_different_eligible_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_relay_receipt (
            receipt_kind, eligible_to_store, settles_token, readable
        ) VALUES ('forwarded', 0, 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("forwarded", 0, 0, 1)]


def test_a_different_settles_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_relay_receipt (
            receipt_kind, eligible_to_store, settles_token, readable
        ) VALUES ('accepted', 1, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", receipt_kind="accepted")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("accepted", 1, 1, 1)]


def test_a_leaked_record_stays_off_the_row() -> None:
    original = live.check_relay_receipt
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["signature"] = "leaked-signature"
        result["receipt_nonce"] = "leaked-nonce"
        result["receipt_id"] = "leaked-receipt"
        result["settles_token"] = False
        return result

    live.check_relay_receipt = leaked
    try:
        created = _store(conn)
    finally:
        live.check_relay_receipt = original
    assert created["kind"] == "relay_receipt"
    assert _rows(conn) == [FORWARDED]
    _stays_off(_dump(conn))
