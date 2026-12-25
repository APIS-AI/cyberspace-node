"""A signed-flow field claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_signed_flow_fields as live  # noqa: E402
import sprawl_signed_flow_fields as flow_check  # noqa: E402


COLUMNS = [
    "kind",
    "signed",
    "readable",
]

CLAIM = ("signed_flow_fields", 0, 1)

_FIELDS = {
    "identity_id": "identity-flow-secret",
    "key_id": "key-flow-secret",
    "key_type": "type-flow-secret",
    "proof_payload": "proof-flow-secret",
    "nonce": "nonce-flow-secret",
    "timestamp": 100,
    "deferred": None,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-signed-flow-")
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
    return live.store_signed_flow_fields(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, signed, readable
            FROM live_signed_flow_fields
            ORDER BY kind
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except flow_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result == {
        "kind": "signed_flow_fields",
        "readable": True,
        "stored": False,
        "signed": False,
    }
    assert "identity_id" not in result
    assert "key_id" not in result
    assert "key_type" not in result
    assert "proof_payload" not in result
    assert "nonce" not in result
    assert "timestamp" not in result
    assert "deferred" not in result
    rendered = repr(result)
    assert "identity-flow-secret" not in rendered
    assert "key-flow-secret" not in rendered
    assert "type-flow-secret" not in rendered
    assert "proof-flow-secret" not in rendered
    assert "nonce-flow-secret" not in rendered
    assert "deferred-flow-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "identity-flow-secret" not in dumped
    assert "key-flow-secret" not in dumped
    assert "type-flow-secret" not in dumped
    assert "proof-flow-secret" not in dumped
    assert "nonce-flow-secret" not in dumped
    assert "identity-flow-again" not in dumped
    assert "key-flow-again" not in dumped
    assert "type-flow-again" not in dumped
    assert "proof-flow-again" not in dumped
    assert "nonce-flow-again" not in dumped
    assert "deferred-flow-secret" not in dumped
    assert "identity_id" not in dumped
    assert "key_id" not in dumped
    assert "key_type" not in dumped
    assert "proof_payload" not in dumped
    assert "nonce" not in dumped
    assert "timestamp" not in dumped
    assert "deferred" not in dumped
    assert "lamport" not in dumped
    assert "balance" not in dumped
    assert "live_node_key_verification" not in dumped
    assert "participant_positions" not in dumped


def test_a_claim_records_the_policy_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_signed_flow_fields"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_signed_flow_fields)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "identity" not in lowered
        assert "key" not in lowered
        assert "proof" not in lowered
        assert "nonce" not in lowered
        assert "timestamp" not in lowered
        assert "deferred" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        identity_id="identity-flow-again",
        key_id="key-flow-again",
        key_type="type-flow-again",
        proof_payload="proof-flow-again",
        nonce="nonce-flow-again",
        timestamp=200,
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "missing_field", identity_id="")
    _refuses(conn, "missing_field", key_id="")
    _refuses(conn, "missing_field", key_type="")
    _refuses(conn, "missing_field", proof_payload="")
    _refuses(conn, "missing_field", nonce="")
    _refuses(conn, "missing_field", timestamp=True)
    _refuses(conn, "missing_field", timestamp="100")
    _refuses(conn, "missing_field", identity_id=None)
    _refuses(conn, "missing_field", key_id=1)
    _refuses(conn, "deferred", deferred="recovery")
    _refuses(conn, "deferred", deferred="biometric")
    _refuses(conn, "deferred", deferred="dm_e2e")
    _refuses(conn, "deferred", deferred="plugin_trust_web")
    _refuses(conn, "deferred", deferred="guardian")
    _refuses(conn, "deferred", deferred="deferred-flow-secret")
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [CLAIM]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_signed_flow_fields" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("missing_field", {"identity_id": ""}),
        ("missing_field", {"key_id": ""}),
        ("missing_field", {"key_type": ""}),
        ("missing_field", {"proof_payload": ""}),
        ("missing_field", {"nonce": ""}),
        ("missing_field", {"timestamp": True}),
        ("missing_field", {"timestamp": "100"}),
        ("missing_field", {"identity_id": None}),
        ("missing_field", {"key_id": 1}),
        ("deferred", {"deferred": "recovery"}),
        ("deferred", {"deferred": "biometric"}),
        ("deferred", {"deferred": "dm_e2e"}),
        ("deferred", {"deferred": "plugin_trust_web"}),
        ("deferred", {"deferred": "guardian"}),
        ("deferred", {"deferred": "deferred-flow-secret"}),
        ("dishonest_claim", {"holds_sol": None}),
        ("dishonest_claim", {"writes_balance": 0}),
        ("dishonest_claim", {"routes_sol": "no"}),
        ("dishonest_claim", {"holds_sol": 1}),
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
    _refuses(conn, "missing_field", identity_id="")
    _refuses(conn, "deferred", deferred="recovery")
    _refuses(conn, "deferred", deferred="deferred-flow-secret")
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_signed_flow_fields"
    ).fetchone()[0]
    assert count == 0
    assert "identity-flow-secret" not in before
    assert "deferred-flow-secret" not in before


def test_a_result_that_is_not_flow_writes_nothing() -> None:
    original = live.check_signed_flow_fields
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "flow"
        return result

    live.check_signed_flow_fields = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_signed_flow_fields = original
    assert created["kind"] == "flow"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_signed_flow_fields
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_signed_flow_fields = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_signed_flow_fields = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_signed_flow_fields
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_signed_flow_fields = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_signed_flow_fields = original
    assert _tables(conn) == []


def test_a_missing_signed_bit_writes_nothing() -> None:
    original = live.check_signed_flow_fields
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["signed"]
        return result

    live.check_signed_flow_fields = missing
    try:
        created = _store(conn)
    finally:
        live.check_signed_flow_fields = original
    assert "signed" not in created
    assert _tables(conn) == []


def test_a_signed_bit_that_is_not_false_is_history_rewrite() -> None:
    original = live.check_signed_flow_fields
    conn = _private()

    def signed(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["signed"] = True
        return result

    live.check_signed_flow_fields = signed
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_signed_flow_fields = original
    assert _tables(conn) == []


def test_a_signed_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_signed_flow_fields
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["signed"] = "yes"
        return result

    live.check_signed_flow_fields = noisy
    try:
        created = _store(conn)
    finally:
        live.check_signed_flow_fields = original
    assert created["signed"] == "yes"
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_signed_flow_fields
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_signed_flow_fields = missing
    try:
        created = _store(conn)
    finally:
        live.check_signed_flow_fields = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_signed_flow_fields
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_signed_flow_fields = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_signed_flow_fields = original
    assert _tables(conn) == []


def test_a_different_signed_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_signed_flow_fields (
            kind, signed, readable
        ) VALUES ('signed_flow_fields', 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("signed_flow_fields", 1, 1)]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_signed_flow_fields (
            kind, signed, readable
        ) VALUES ('signed_flow_fields', 0, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("signed_flow_fields", 0, 0)]


def test_a_leaked_record_stays_off_the_row() -> None:
    original = live.check_signed_flow_fields
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["identity_id"] = "identity-flow-secret"
        result["key_id"] = "key-flow-secret"
        result["key_type"] = "type-flow-secret"
        result["proof_payload"] = "proof-flow-secret"
        result["nonce"] = "nonce-flow-secret"
        result["timestamp"] = 100
        result["deferred"] = "deferred-flow-secret"
        return result

    live.check_signed_flow_fields = leaked
    try:
        created = _store(conn)
    finally:
        live.check_signed_flow_fields = original
    assert created["kind"] == "signed_flow_fields"
    assert created["identity_id"] == "identity-flow-secret"
    assert created["signed"] is False
    assert _rows(conn) == [CLAIM]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_signed_flow_fields SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_signed_flow_fields")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [CLAIM]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_signed_flow_fields(conn, "identity-flow-secret")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
