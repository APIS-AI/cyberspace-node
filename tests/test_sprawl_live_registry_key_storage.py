"""A registry key-storage claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_registry_key_storage as live  # noqa: E402
import sprawl_registry_key_storage as storage_check  # noqa: E402


COLUMNS = [
    "kind",
    "has_private",
    "readable",
]

CLAIM = ("registry_key_storage", 0, 1)

_FIELDS = {
    "stores_identity": True,
    "stores_public_key": True,
    "stores_history": True,
    "stores_authority_grants": True,
    "stores_reserved_names": True,
    "stores_private_key": False,
    "stores_passphrase": False,
    "stores_wallet_secret": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-registry-key-storage-")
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
    return live.store_registry_key_storage(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, has_private, readable
            FROM live_registry_key_storage
            ORDER BY kind
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except storage_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result == {
        "kind": "registry_key_storage",
        "readable": True,
        "stored": False,
        "has_private": False,
    }
    assert "stores_identity" not in result
    assert "stores_public_key" not in result
    assert "stores_history" not in result
    assert "stores_authority_grants" not in result
    assert "stores_reserved_names" not in result
    assert "stores_private_key" not in result
    assert "stores_passphrase" not in result
    assert "stores_wallet_secret" not in result
    rendered = repr(result)
    assert "identity-registry-secret" not in rendered
    assert "public-registry-secret" not in rendered
    assert "history-registry-secret" not in rendered
    assert "grant-registry-secret" not in rendered
    assert "reserved-registry-secret" not in rendered
    assert "passphrase-registry-secret" not in rendered
    assert "wallet-registry-secret" not in rendered
    assert "private-registry-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "identity-registry-secret" not in dumped
    assert "public-registry-secret" not in dumped
    assert "history-registry-secret" not in dumped
    assert "grant-registry-secret" not in dumped
    assert "reserved-registry-secret" not in dumped
    assert "passphrase-registry-secret" not in dumped
    assert "wallet-registry-secret" not in dumped
    assert "private-registry-secret" not in dumped
    assert "stores_identity" not in dumped
    assert "stores_public_key" not in dumped
    assert "stores_history" not in dumped
    assert "stores_authority_grants" not in dumped
    assert "stores_reserved_names" not in dumped
    assert "stores_private_key" not in dumped
    assert "stores_passphrase" not in dumped
    assert "stores_wallet_secret" not in dumped
    assert "passphrase" not in dumped
    assert "wallet" not in dumped
    assert "lamport" not in dumped
    assert "balance" not in dumped
    assert "live_authority_bootstrap" not in dumped
    assert "participant_positions" not in dumped


def test_a_claim_records_the_policy_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_registry_key_storage"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_registry_key_storage)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "identity" not in lowered
        assert "public" not in lowered
        assert "history" not in lowered
        assert "grant" not in lowered
        assert "reserved" not in lowered
        assert "passphrase" not in lowered
        assert "wallet" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "missing_record", stores_identity=False)
    _refuses(conn, "missing_record", stores_public_key=False)
    _refuses(conn, "missing_record", stores_history=False)
    _refuses(conn, "missing_record", stores_authority_grants=False)
    _refuses(conn, "missing_record", stores_reserved_names=False)
    _refuses(conn, "private_key", stores_private_key=True)
    _refuses(conn, "passphrase", stores_passphrase=True)
    _refuses(conn, "wallet_secret", stores_wallet_secret=True)
    _refuses(conn, "bad_flag", stores_identity="identity-registry-secret")
    _refuses(conn, "bad_flag", stores_public_key="public-registry-secret")
    _refuses(conn, "bad_flag", stores_history="history-registry-secret")
    _refuses(conn, "bad_flag", stores_authority_grants="grant-registry-secret")
    _refuses(conn, "bad_flag", stores_reserved_names="reserved-registry-secret")
    _refuses(conn, "bad_flag", stores_private_key="private-registry-secret")
    _refuses(conn, "bad_flag", stores_passphrase="passphrase-registry-secret")
    _refuses(conn, "bad_flag", stores_wallet_secret="wallet-registry-secret")
    _refuses(conn, "bad_flag", stores_identity=1)
    _refuses(conn, "bad_flag", stores_public_key=None)
    _refuses(conn, "bad_flag", stores_history=0)
    _refuses(conn, "bad_flag", stores_authority_grants="")
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=1)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "dishonest_claim", holds_sol=0)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [CLAIM]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_registry_key_storage" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("missing_record", {"stores_identity": False}),
        ("missing_record", {"stores_public_key": False}),
        ("missing_record", {"stores_history": False}),
        ("missing_record", {"stores_authority_grants": False}),
        ("missing_record", {"stores_reserved_names": False}),
        ("private_key", {"stores_private_key": True}),
        ("passphrase", {"stores_passphrase": True}),
        ("wallet_secret", {"stores_wallet_secret": True}),
        ("bad_flag", {"stores_identity": "identity-registry-secret"}),
        ("bad_flag", {"stores_public_key": "public-registry-secret"}),
        ("bad_flag", {"stores_history": "history-registry-secret"}),
        ("bad_flag", {"stores_authority_grants": "grant-registry-secret"}),
        ("bad_flag", {"stores_reserved_names": "reserved-registry-secret"}),
        ("bad_flag", {"stores_private_key": "private-registry-secret"}),
        ("bad_flag", {"stores_passphrase": "passphrase-registry-secret"}),
        ("bad_flag", {"stores_wallet_secret": "wallet-registry-secret"}),
        ("bad_flag", {"stores_identity": 1}),
        ("bad_flag", {"stores_public_key": None}),
        ("bad_flag", {"stores_history": 0}),
        ("bad_flag", {"stores_authority_grants": ""}),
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
    _refuses(conn, "missing_record", stores_identity=False)
    _refuses(conn, "private_key", stores_private_key=True)
    _refuses(conn, "passphrase", stores_passphrase=True)
    _refuses(conn, "wallet_secret", stores_wallet_secret=True)
    _refuses(conn, "bad_flag", stores_identity="identity-registry-secret")
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_registry_key_storage"
    ).fetchone()[0]
    assert count == 0
    assert "identity-registry-secret" not in before


def test_a_result_that_is_not_storage_writes_nothing() -> None:
    original = live.check_registry_key_storage
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "storage"
        return result

    live.check_registry_key_storage = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_registry_key_storage = original
    assert created["kind"] == "storage"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_registry_key_storage
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_registry_key_storage = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_registry_key_storage = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_registry_key_storage
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_registry_key_storage = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_registry_key_storage = original
    assert _tables(conn) == []


def test_a_missing_private_bit_writes_nothing() -> None:
    original = live.check_registry_key_storage
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["has_private"]
        return result

    live.check_registry_key_storage = missing
    try:
        created = _store(conn)
    finally:
        live.check_registry_key_storage = original
    assert "has_private" not in created
    assert _tables(conn) == []


def test_a_private_bit_that_is_not_false_is_history_rewrite() -> None:
    original = live.check_registry_key_storage
    conn = _private()

    def held(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["has_private"] = True
        return result

    live.check_registry_key_storage = held
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_registry_key_storage = original
    assert _tables(conn) == []


def test_a_private_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_registry_key_storage
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["has_private"] = "yes"
        return result

    live.check_registry_key_storage = noisy
    try:
        created = _store(conn)
    finally:
        live.check_registry_key_storage = original
    assert created["has_private"] == "yes"
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_registry_key_storage
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_registry_key_storage = missing
    try:
        created = _store(conn)
    finally:
        live.check_registry_key_storage = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_registry_key_storage
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_registry_key_storage = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_registry_key_storage = original
    assert _tables(conn) == []


def test_a_different_private_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_registry_key_storage (
            kind, has_private, readable
        ) VALUES ('registry_key_storage', 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("registry_key_storage", 1, 1)]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_registry_key_storage (
            kind, has_private, readable
        ) VALUES ('registry_key_storage', 0, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("registry_key_storage", 0, 0)]


def test_a_leaked_record_stays_off_the_row() -> None:
    original = live.check_registry_key_storage
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stores_identity"] = "identity-registry-secret"
        result["stores_public_key"] = "public-registry-secret"
        result["stores_history"] = "history-registry-secret"
        result["stores_authority_grants"] = "grant-registry-secret"
        result["stores_reserved_names"] = "reserved-registry-secret"
        result["stores_private_key"] = "private-registry-secret"
        result["stores_passphrase"] = "passphrase-registry-secret"
        result["stores_wallet_secret"] = "wallet-registry-secret"
        return result

    live.check_registry_key_storage = leaked
    try:
        created = _store(conn)
    finally:
        live.check_registry_key_storage = original
    assert created["kind"] == "registry_key_storage"
    assert created["stores_identity"] == "identity-registry-secret"
    assert created["has_private"] is False
    assert _rows(conn) == [CLAIM]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_registry_key_storage SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_registry_key_storage")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [CLAIM]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_registry_key_storage(conn, True)  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
