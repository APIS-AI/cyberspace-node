"""A node key-verification claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_node_key_verification as live  # noqa: E402
import sprawl_node_key_verification as verify_check  # noqa: E402


COLUMNS = [
    "cache_lookup",
    "verified_here",
    "readable",
]

UNCACHED = (0, 0, 1)
CACHED = (1, 0, 1)

_FIELDS = {
    "identity_id": "identity-verify-secret",
    "key_id": "key-verify-secret",
    "public_key_bound": True,
    "cache_lookup": False,
    "redefines_ownership": False,
    "local_binding": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-node-key-verification-")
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
    return live.store_node_key_verification(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT cache_lookup, verified_here, readable
            FROM live_node_key_verification
            ORDER BY cache_lookup
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except verify_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], cache_lookup: bool) -> None:
    assert result == {
        "kind": "node_key_verification",
        "readable": True,
        "stored": False,
        "verified_here": False,
        "cache_lookup": cache_lookup,
    }
    assert "identity_id" not in result
    assert "key_id" not in result
    assert "public_key_bound" not in result
    assert "redefines_ownership" not in result
    assert "local_binding" not in result
    rendered = repr(result)
    assert "identity-verify-secret" not in rendered
    assert "key-verify-secret" not in rendered
    assert "identity-verify-cached" not in rendered
    assert "key-verify-cached" not in rendered
    assert "public-verify-secret" not in rendered
    assert "binding-verify-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "identity-verify-secret" not in dumped
    assert "key-verify-secret" not in dumped
    assert "identity-verify-cached" not in dumped
    assert "key-verify-cached" not in dumped
    assert "public-verify-secret" not in dumped
    assert "binding-verify-secret" not in dumped
    assert "cache-verify-secret" not in dumped
    assert "identity_id" not in dumped
    assert "key_id" not in dumped
    assert "public_key_bound" not in dumped
    assert "redefines_ownership" not in dumped
    assert "local_binding" not in dumped
    assert "signature" not in dumped
    assert "lamport" not in dumped
    assert "balance" not in dumped
    assert "live_registry_key_storage" not in dumped
    assert "participant_positions" not in dumped


def test_a_claim_records_the_lookup_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created, False)
    assert _tables(conn) == ["live_node_key_verification"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_node_key_verification)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "identity" not in lowered
        assert "key_id" not in lowered
        assert "public" not in lowered
        assert "ownership" not in lowered
        assert "binding" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
    cached = _store(
        conn,
        cache_lookup=True,
        identity_id="identity-verify-cached",
        key_id="key-verify-cached",
    )
    _quiet(cached, True)
    assert _rows(conn) == [UNCACHED, CACHED]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again, False)
    cached_again = _store(
        conn,
        cache_lookup=True,
        identity_id="identity-verify-cached",
        key_id="key-verify-cached",
    )
    _quiet(cached_again, True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "missing_field", identity_id="")
    _refuses(conn, "missing_field", identity_id=None)
    _refuses(conn, "missing_field", key_id="")
    _refuses(conn, "missing_field", key_id=None)
    _refuses(conn, "unbound", public_key_bound=False)
    _refuses(conn, "unbound", public_key_bound=None)
    _refuses(conn, "redefines_ownership", redefines_ownership=True)
    _refuses(conn, "local_binding", local_binding=True)
    _refuses(conn, "bad_cache", cache_lookup=None)
    _refuses(conn, "bad_cache", cache_lookup=1)
    _refuses(conn, "bad_cache", cache_lookup="cache-verify-secret")
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [UNCACHED, CACHED]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_node_key_verification" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("missing_field", {"identity_id": ""}),
        ("missing_field", {"identity_id": None}),
        ("missing_field", {"key_id": ""}),
        ("missing_field", {"key_id": None}),
        ("unbound", {"public_key_bound": False}),
        ("unbound", {"public_key_bound": None}),
        ("redefines_ownership", {"redefines_ownership": True}),
        ("local_binding", {"local_binding": True}),
        ("bad_cache", {"cache_lookup": None}),
        ("bad_cache", {"cache_lookup": 1}),
        ("bad_cache", {"cache_lookup": "cache-verify-secret"}),
        ("dishonest_claim", {"holds_sol": None}),
        ("dishonest_claim", {"writes_balance": 0}),
        ("dishonest_claim", {"routes_sol": "no"}),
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
    _refuses(conn, "unbound", public_key_bound=False)
    _refuses(conn, "redefines_ownership", redefines_ownership=True)
    _refuses(conn, "local_binding", local_binding=True)
    _refuses(conn, "bad_cache", cache_lookup="cache-verify-secret")
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_node_key_verification"
    ).fetchone()[0]
    assert count == 0
    assert "identity-verify-secret" not in before


def test_a_result_that_is_not_verification_writes_nothing() -> None:
    original = live.check_node_key_verification
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "verification"
        return result

    live.check_node_key_verification = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_node_key_verification = original
    assert created["kind"] == "verification"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_node_key_verification
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_node_key_verification = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_node_key_verification = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_node_key_verification
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_node_key_verification = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_node_key_verification = original
    assert _tables(conn) == []


def test_a_missing_verified_bit_writes_nothing() -> None:
    original = live.check_node_key_verification
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["verified_here"]
        return result

    live.check_node_key_verification = missing
    try:
        created = _store(conn)
    finally:
        live.check_node_key_verification = original
    assert "verified_here" not in created
    assert _tables(conn) == []


def test_a_verified_bit_that_is_not_false_is_history_rewrite() -> None:
    original = live.check_node_key_verification
    conn = _private()

    def verified(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["verified_here"] = True
        return result

    live.check_node_key_verification = verified
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_node_key_verification = original
    assert _tables(conn) == []


def test_a_verified_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_node_key_verification
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["verified_here"] = "yes"
        return result

    live.check_node_key_verification = noisy
    try:
        created = _store(conn)
    finally:
        live.check_node_key_verification = original
    assert created["verified_here"] == "yes"
    assert _tables(conn) == []


def test_a_missing_cache_bit_writes_nothing() -> None:
    original = live.check_node_key_verification
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["cache_lookup"]
        return result

    live.check_node_key_verification = missing
    try:
        created = _store(conn)
    finally:
        live.check_node_key_verification = original
    assert "cache_lookup" not in created
    assert _tables(conn) == []


def test_a_cache_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_node_key_verification
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["cache_lookup"] = "yes"
        return result

    live.check_node_key_verification = noisy
    try:
        created = _store(conn)
    finally:
        live.check_node_key_verification = original
    assert created["cache_lookup"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_node_key_verification
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_node_key_verification = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_node_key_verification = original
    assert _tables(conn) == []


def test_a_different_verified_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_node_key_verification (
            cache_lookup, verified_here, readable
        ) VALUES (0, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [(0, 1, 1)]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_node_key_verification (
            cache_lookup, verified_here, readable
        ) VALUES (0, 0, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [(0, 0, 0)]


def test_a_bad_uncached_row_does_not_block_the_cached_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_node_key_verification (
            cache_lookup, verified_here, readable
        ) VALUES (0, 1, 1)
        """
    )
    created = _store(
        conn,
        cache_lookup=True,
        identity_id="identity-verify-cached",
        key_id="key-verify-cached",
    )
    _quiet(created, True)
    assert _rows(conn) == [(0, 1, 1), CACHED]
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [(0, 1, 1), CACHED]
    _stays_off(_dump(conn))


def test_a_leaked_identity_stays_off_the_row() -> None:
    original = live.check_node_key_verification
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["identity_id"] = "identity-verify-secret"
        result["key_id"] = "key-verify-secret"
        result["public_key"] = "public-verify-secret"
        result["local_binding"] = "binding-verify-secret"
        return result

    live.check_node_key_verification = leaked
    try:
        created = _store(conn)
    finally:
        live.check_node_key_verification = original
    assert created["kind"] == "node_key_verification"
    assert created["identity_id"] == "identity-verify-secret"
    assert created["verified_here"] is False
    assert created["cache_lookup"] is False
    assert _rows(conn) == [UNCACHED]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_node_key_verification SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_node_key_verification")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [UNCACHED]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_node_key_verification(conn, "identity-verify-secret")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
