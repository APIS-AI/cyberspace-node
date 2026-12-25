"""A key registration is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_key_registration as registration_check  # noqa: E402
import sprawl_live_key_registration as live  # noqa: E402


COLUMNS = [
    "private_kept",
    "registered",
    "readable",
]

REGISTRATION = (1, 0, 1)

_FIELDS = {
    "generated_locally": True,
    "private_kept_locally": True,
    "public_key": "pk-register-secret",
    "key_type": "type-register-secret",
    "identity_request": "request-register-secret",
    "registry_stores_private": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-key-registration-")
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
    return live.store_key_registration(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT private_kept, registered, readable
            FROM live_key_registration
            ORDER BY private_kept
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except registration_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result == {
        "kind": "key_registration",
        "readable": True,
        "stored": False,
        "registered": False,
        "private_kept": True,
    }
    assert "public_key" not in result
    assert "key_type" not in result
    assert "identity_request" not in result
    assert "generated_locally" not in result
    assert "private_kept_locally" not in result
    assert "registry_stores_private" not in result
    rendered = repr(result)
    assert "pk-register-secret" not in rendered
    assert "type-register-secret" not in rendered
    assert "request-register-secret" not in rendered
    assert "pk-register-again" not in rendered
    assert "key-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "pk-register-secret" not in dumped
    assert "pk-register-again" not in dumped
    assert "type-register-secret" not in dumped
    assert "type-register-again" not in dumped
    assert "request-register-secret" not in dumped
    assert "request-register-again" not in dumped
    assert "leaked-public" not in dumped
    assert "leaked-type" not in dumped
    assert "leaked-request" not in dumped
    assert "key-secret" not in dumped
    assert "public_key" not in dumped
    assert "key_type" not in dumped
    assert "identity_request" not in dumped
    assert "generated_locally" not in dumped
    assert "private_kept_locally" not in dumped
    assert "registry_stores_private" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_algorithm_agility" not in dumped
    assert "participant_positions" not in dumped


def test_a_registration_keeps_the_policy_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_key_registration"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_key_registration)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "public" not in lowered
        assert "key_type" not in lowered
        assert "request" not in lowered
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "signature" not in lowered
        assert "private_key" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        public_key="pk-register-again",
        key_type="type-register-again",
        identity_request="request-register-again",
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "not_local", generated_locally=False)
    _refuses(conn, "not_local", generated_locally=None)
    _refuses(conn, "private_submitted", private_kept_locally=False)
    _refuses(conn, "private_submitted", private_kept_locally=None)
    _refuses(conn, "registry_private", registry_stores_private=True)
    _refuses(conn, "missing_public", public_key="")
    _refuses(conn, "missing_public", public_key=None)
    _refuses(conn, "missing_key_type", key_type="")
    _refuses(conn, "missing_key_type", key_type=None)
    _refuses(conn, "missing_request", identity_request="")
    _refuses(conn, "missing_request", identity_request=None)
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [REGISTRATION]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_key_registration" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("not_local", {"generated_locally": False}),
        ("not_local", {"generated_locally": None}),
        ("private_submitted", {"private_kept_locally": False}),
        ("private_submitted", {"private_kept_locally": None}),
        ("registry_private", {"registry_stores_private": True}),
        ("missing_public", {"public_key": ""}),
        ("missing_public", {"public_key": None}),
        ("missing_key_type", {"key_type": ""}),
        ("missing_key_type", {"key_type": None}),
        ("missing_request", {"identity_request": ""}),
        ("missing_request", {"identity_request": None}),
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
    _refuses(conn, "not_local", generated_locally=False)
    _refuses(conn, "missing_public", public_key="")
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_key_registration"
    ).fetchone()[0]
    assert count == 0
    assert "pk-register-secret" not in before


def test_a_result_that_is_not_a_registration_writes_nothing() -> None:
    original = live.check_key_registration
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "registration"
        return result

    live.check_key_registration = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_key_registration = original
    assert created["kind"] == "registration"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_key_registration
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_key_registration = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_registration = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_key_registration
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_key_registration = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_registration = original
    assert _tables(conn) == []


def test_a_missing_private_bit_writes_nothing() -> None:
    original = live.check_key_registration
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["private_kept"]
        return result

    live.check_key_registration = missing
    try:
        created = _store(conn)
    finally:
        live.check_key_registration = original
    assert "private_kept" not in created
    assert _tables(conn) == []


def test_a_missing_registered_bit_writes_nothing() -> None:
    original = live.check_key_registration
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["registered"]
        return result

    live.check_key_registration = missing
    try:
        created = _store(conn)
    finally:
        live.check_key_registration = original
    assert "registered" not in created
    assert _tables(conn) == []


def test_a_private_bit_that_is_not_true_is_history_rewrite() -> None:
    original = live.check_key_registration
    conn = _private()

    def submitted(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["private_kept"] = False
        return result

    live.check_key_registration = submitted
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_registration = original
    assert _tables(conn) == []


def test_a_registered_bit_that_is_not_false_is_history_rewrite() -> None:
    original = live.check_key_registration
    conn = _private()

    def registered(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["registered"] = True
        return result

    live.check_key_registration = registered
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_registration = original
    assert _tables(conn) == []


def test_a_result_that_is_not_quiet_writes_nothing() -> None:
    original = live.check_key_registration
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["private_kept"] = "yes"
        return result

    live.check_key_registration = noisy
    try:
        created = _store(conn)
    finally:
        live.check_key_registration = original
    assert created["private_kept"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_key_registration
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_key_registration = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_registration = original
    assert _tables(conn) == []


def test_a_different_registered_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_key_registration (
            private_kept, registered, readable
        ) VALUES (1, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [(1, 1, 1)]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_key_registration (
            private_kept, registered, readable
        ) VALUES (1, 0, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [(1, 0, 0)]


def test_a_leaked_field_stays_off_the_row() -> None:
    original = live.check_key_registration
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["public_key"] = "leaked-public"
        result["key_type"] = "leaked-type"
        result["identity_request"] = "leaked-request"
        result["private_key"] = "key-secret"
        return result

    live.check_key_registration = leaked
    try:
        created = _store(conn)
    finally:
        live.check_key_registration = original
    assert created["kind"] == "key_registration"
    assert created["public_key"] == "leaked-public"
    assert created["key_type"] == "leaked-type"
    assert _rows(conn) == [REGISTRATION]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_key_registration SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_key_registration")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [REGISTRATION]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_key_registration(conn, True)  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
