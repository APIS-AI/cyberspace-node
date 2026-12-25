"""A login challenge is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_login_challenge as live  # noqa: E402
import sprawl_login_challenge as challenge_check  # noqa: E402


COLUMNS = [
    "node_id",
    "signed",
    "token_issued",
    "single_use",
    "readable",
]

NODE_1 = ("node-challenge-1", 0, 0, 1, 1)
NODE_2 = ("node-challenge-2", 0, 0, 1, 1)

_FIELDS = {
    "node_id": "node-challenge-1",
    "bound_node_id": "node-challenge-1",
    "nonce": "nonce-challenge-secret",
    "issued_at": 100,
    "expires_at": 200,
    "now": 150,
    "used": False,
    "registry_owns_key": True,
    "node_owns_session": True,
    "session_is_ownership": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-login-challenge-")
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
    return live.store_login_challenge(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT node_id, signed, token_issued, single_use, readable
            FROM live_login_challenge
            ORDER BY node_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except challenge_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], node_id: str) -> None:
    assert result == {
        "kind": "login_challenge",
        "readable": True,
        "stored": False,
        "signed": False,
        "token_issued": False,
        "single_use": True,
        "node_id": node_id,
    }
    assert "nonce" not in result
    assert "issued_at" not in result
    assert "expires_at" not in result
    assert "now" not in result
    assert "bound_node_id" not in result
    assert "used" not in result
    rendered = repr(result)
    assert "nonce-challenge-secret" not in rendered
    assert "nonce-challenge-again" not in rendered
    assert "nonce-challenge-other" not in rendered


def _stays_off(dumped: str) -> None:
    assert "nonce-challenge-secret" not in dumped
    assert "nonce-challenge-again" not in dumped
    assert "nonce-challenge-other" not in dumped
    assert "node-challenge-wrong" not in dumped
    assert "issued-challenge-secret" not in dumped
    assert "expires-challenge-secret" not in dumped
    assert "now-challenge-secret" not in dumped
    assert "bound-challenge-secret" not in dumped
    assert "used-challenge-secret" not in dumped
    assert "leaked-nonce" not in dumped
    assert "nonce" not in dumped
    assert "issued_at" not in dumped
    assert "expires_at" not in dumped
    assert "bound_node_id" not in dumped
    assert "lamport" not in dumped
    assert "balance" not in dumped
    assert "live_key_registration" not in dumped
    assert "participant_positions" not in dumped


def test_a_node_records_the_challenge_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created, "node-challenge-1")
    assert _tables(conn) == ["live_login_challenge"]
    names = [
        row[1] for row in conn.execute("PRAGMA table_info(live_login_challenge)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "nonce" not in lowered
        assert lowered == "token_issued" or "issued" not in lowered
        assert "expires" not in lowered
        assert "bound" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert "private" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, nonce="nonce-challenge-again", now=199)
    _quiet(again, "node-challenge-1")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    other = _store(
        conn,
        node_id="node-challenge-2",
        bound_node_id="node-challenge-2",
        nonce="nonce-challenge-other",
    )
    _quiet(other, "node-challenge-2")
    before = _dump(conn)
    changes = conn.total_changes
    again_other = _store(
        conn,
        node_id="node-challenge-2",
        bound_node_id="node-challenge-2",
        nonce="nonce-challenge-again",
        now=160,
    )
    _quiet(again_other, "node-challenge-2")
    again_first = _store(conn, nonce="nonce-challenge-other", now=151)
    _quiet(again_first, "node-challenge-1")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "missing_node", node_id="")
    _refuses(conn, "missing_node", bound_node_id="")
    _refuses(conn, "missing_node", node_id=None)
    _refuses(conn, "missing_node", bound_node_id=None)
    _refuses(conn, "missing_node", node_id=1)
    _refuses(conn, "missing_node", bound_node_id=b"node-challenge-1")
    _refuses(conn, "missing_nonce", nonce="")
    _refuses(conn, "missing_nonce", nonce=None)
    _refuses(conn, "missing_nonce", nonce=1)
    _refuses(conn, "bad_time", issued_at=True)
    _refuses(conn, "bad_time", expires_at=True)
    _refuses(conn, "bad_time", now=True)
    _refuses(conn, "bad_time", issued_at=False)
    _refuses(conn, "bad_time", expires_at=100.0)
    _refuses(conn, "bad_time", now=None)
    _refuses(conn, "bad_time", issued_at="100")
    _refuses(conn, "missing_ttl", issued_at=100, expires_at=100)
    _refuses(conn, "missing_ttl", issued_at=100, expires_at=90, now=50)
    _refuses(conn, "wrong_node", bound_node_id="node-challenge-wrong")
    _refuses(conn, "reused", used=True)
    _refuses(conn, "expired", now=200)
    _refuses(conn, "expired", now=201)
    _refuses(conn, "ownership_unproven", registry_owns_key=False)
    _refuses(conn, "ownership_unproven", registry_owns_key=None)
    _refuses(conn, "ownership_unproven", registry_owns_key=1)
    _refuses(conn, "session_unproven", node_owns_session=False)
    _refuses(conn, "session_unproven", node_owns_session=None)
    _refuses(conn, "session_unproven", node_owns_session=1)
    _refuses(conn, "session_is_ownership", session_is_ownership=True)
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=1)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "dishonest_claim", holds_sol=0)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [NODE_1, NODE_2]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_login_challenge" in dumped
    assert "node-challenge-1" in dumped
    assert "node-challenge-2" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("missing_node", {"node_id": ""}),
        ("missing_node", {"bound_node_id": ""}),
        ("missing_node", {"node_id": None}),
        ("missing_node", {"bound_node_id": None}),
        ("missing_node", {"node_id": 1}),
        ("missing_node", {"bound_node_id": b"node-challenge-1"}),
        ("missing_nonce", {"nonce": ""}),
        ("missing_nonce", {"nonce": None}),
        ("missing_nonce", {"nonce": 1}),
        ("bad_time", {"issued_at": True}),
        ("bad_time", {"expires_at": True}),
        ("bad_time", {"now": True}),
        ("bad_time", {"issued_at": False}),
        ("bad_time", {"expires_at": 100.0}),
        ("bad_time", {"now": None}),
        ("bad_time", {"issued_at": "100"}),
        ("missing_ttl", {"issued_at": 100, "expires_at": 100}),
        ("missing_ttl", {"issued_at": 100, "expires_at": 90, "now": 50}),
        ("wrong_node", {"bound_node_id": "node-challenge-wrong"}),
        ("reused", {"used": True}),
        ("expired", {"now": 200}),
        ("expired", {"now": 201}),
        ("ownership_unproven", {"registry_owns_key": False}),
        ("ownership_unproven", {"registry_owns_key": None}),
        ("ownership_unproven", {"registry_owns_key": 1}),
        ("session_unproven", {"node_owns_session": False}),
        ("session_unproven", {"node_owns_session": None}),
        ("session_unproven", {"node_owns_session": 1}),
        ("session_is_ownership", {"session_is_ownership": True}),
        ("dishonest_claim", {"holds_sol": None}),
        ("dishonest_claim", {"writes_balance": 1}),
        ("dishonest_claim", {"routes_sol": "no"}),
        ("dishonest_claim", {"holds_sol": 0}),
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
    _refuses(conn, "missing_node", node_id="")
    _refuses(conn, "missing_nonce", nonce="")
    _refuses(conn, "expired", now=200)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_login_challenge").fetchone()[0]
    assert count == 0
    assert "nonce-challenge-secret" not in before


def test_a_result_that_is_not_a_challenge_writes_nothing() -> None:
    original = live.check_login_challenge
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "challenge"
        return result

    live.check_login_challenge = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_login_challenge = original
    assert created["kind"] == "challenge"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_login_challenge
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_login_challenge = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_login_challenge = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_login_challenge
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_login_challenge = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_login_challenge = original
    assert _tables(conn) == []


def test_a_missing_node_id_is_history_rewrite() -> None:
    original = live.check_login_challenge
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["node_id"]
        return result

    live.check_login_challenge = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_login_challenge = original
    assert _tables(conn) == []


def test_an_empty_node_id_is_history_rewrite() -> None:
    original = live.check_login_challenge
    conn = _private()

    def empty(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["node_id"] = ""
        return result

    live.check_login_challenge = empty
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_login_challenge = original
    assert _tables(conn) == []


def test_a_non_string_node_id_is_history_rewrite() -> None:
    original = live.check_login_challenge
    conn = _private()

    def number(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["node_id"] = 1
        return result

    live.check_login_challenge = number
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_login_challenge = original
    assert _tables(conn) == []


def test_a_signed_bit_that_is_not_false_is_history_rewrite() -> None:
    original = live.check_login_challenge
    conn = _private()

    def signed(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["signed"] = True
        return result

    live.check_login_challenge = signed
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_login_challenge = original
    assert _tables(conn) == []


def test_a_token_bit_that_is_not_false_is_history_rewrite() -> None:
    original = live.check_login_challenge
    conn = _private()

    def issued(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["token_issued"] = True
        return result

    live.check_login_challenge = issued
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_login_challenge = original
    assert _tables(conn) == []


def test_a_single_use_bit_that_is_not_true_is_history_rewrite() -> None:
    original = live.check_login_challenge
    conn = _private()

    def reused(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["single_use"] = False
        return result

    live.check_login_challenge = reused
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_login_challenge = original
    assert _tables(conn) == []


def test_a_missing_signed_bit_writes_nothing() -> None:
    original = live.check_login_challenge
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["signed"]
        return result

    live.check_login_challenge = missing
    try:
        created = _store(conn)
    finally:
        live.check_login_challenge = original
    assert "signed" not in created
    assert _tables(conn) == []


def test_a_missing_token_bit_writes_nothing() -> None:
    original = live.check_login_challenge
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["token_issued"]
        return result

    live.check_login_challenge = missing
    try:
        created = _store(conn)
    finally:
        live.check_login_challenge = original
    assert "token_issued" not in created
    assert _tables(conn) == []


def test_a_missing_single_use_bit_writes_nothing() -> None:
    original = live.check_login_challenge
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["single_use"]
        return result

    live.check_login_challenge = missing
    try:
        created = _store(conn)
    finally:
        live.check_login_challenge = original
    assert "single_use" not in created
    assert _tables(conn) == []


def test_a_result_that_is_not_quiet_writes_nothing() -> None:
    original = live.check_login_challenge
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["signed"] = "yes"
        return result

    live.check_login_challenge = noisy
    try:
        created = _store(conn)
    finally:
        live.check_login_challenge = original
    assert created["signed"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_login_challenge
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_login_challenge = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_login_challenge = original
    assert _tables(conn) == []


def test_a_different_signed_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_login_challenge (
            node_id, signed, token_issued, single_use, readable
        ) VALUES ('node-challenge-1', 1, 0, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("node-challenge-1", 1, 0, 1, 1)]


def test_a_different_token_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_login_challenge (
            node_id, signed, token_issued, single_use, readable
        ) VALUES ('node-challenge-2', 0, 1, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(
        conn,
        "history_rewrite",
        node_id="node-challenge-2",
        bound_node_id="node-challenge-2",
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("node-challenge-2", 0, 1, 1, 1)]


def test_a_different_single_use_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_login_challenge (
            node_id, signed, token_issued, single_use, readable
        ) VALUES ('node-challenge-1', 0, 0, 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("node-challenge-1", 0, 0, 0, 1)]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_login_challenge (
            node_id, signed, token_issued, single_use, readable
        ) VALUES ('node-challenge-2', 0, 0, 1, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(
        conn,
        "history_rewrite",
        node_id="node-challenge-2",
        bound_node_id="node-challenge-2",
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("node-challenge-2", 0, 0, 1, 0)]


def test_a_leaked_nonce_stays_off_the_row() -> None:
    original = live.check_login_challenge
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["nonce"] = "leaked-nonce"
        result["issued_at"] = "issued-challenge-secret"
        result["expires_at"] = "expires-challenge-secret"
        result["now"] = "now-challenge-secret"
        result["bound_node_id"] = "bound-challenge-secret"
        result["used"] = "used-challenge-secret"
        return result

    live.check_login_challenge = leaked
    try:
        created = _store(conn, node_id="node-challenge-2", bound_node_id="node-challenge-2")
    finally:
        live.check_login_challenge = original
    assert created["kind"] == "login_challenge"
    assert created["nonce"] == "leaked-nonce"
    assert created["node_id"] == "node-challenge-2"
    assert created["signed"] is False
    assert created["token_issued"] is False
    assert created["single_use"] is True
    assert _rows(conn) == [NODE_2]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_login_challenge SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_login_challenge")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [NODE_1]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_login_challenge(conn, "node-challenge-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
