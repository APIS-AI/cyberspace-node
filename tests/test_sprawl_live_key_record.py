"""A key record is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_key_record as record_check  # noqa: E402
import sprawl_live_key_record as live  # noqa: E402


COLUMNS = [
    "key_id",
    "status",
    "has_private",
    "identity_is_key",
    "readable",
]

ACTIVE = ("key-1", "active", 0, 0, 1)
REVOKED = ("key-1", "revoked", 0, 0, 1)
REPLACED = ("key-1", "replaced", 0, 0, 1)
OTHER = ("key-2", "active", 0, 0, 1)

_FIELDS = {
    "key_id": "key-1",
    "identity_id": "id-1",
    "key_type": "ed25519",
    "public_key": "pub",
    "status": "active",
    "issued_at": "2026-10-07T00:00:00Z",
    "revoked_at": None,
    "replaced_by_key_id": None,
    "metadata": None,
    "private_key": None,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-key-record-")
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
    return live.store_key_record(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT key_id, status, has_private, identity_is_key, readable
            FROM live_key_record
            ORDER BY key_id, status
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except record_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], key_id: str, status: str) -> None:
    assert result == {
        "kind": "key_record",
        "readable": True,
        "stored": False,
        "has_private": False,
        "identity_is_key": False,
        "key_id": key_id,
        "status": status,
    }
    assert "identity_id" not in result
    assert "key_type" not in result
    assert "public_key" not in result
    assert "issued_at" not in result
    assert "revoked_at" not in result
    assert "replaced_by_key_id" not in result
    assert "metadata" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "id-1" not in rendered
    assert "ed25519" not in rendered
    assert "pub" not in rendered
    assert "2026-10-07" not in rendered
    assert "key-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "id-1" not in dumped
    assert "id-2" not in dumped
    assert "id-other" not in dumped
    assert "ed25519" not in dumped
    assert "x25519" not in dumped
    assert "pub" not in dumped
    assert "2026-10-07" not in dumped
    assert "issued-other" not in dumped
    assert "meta-secret" not in dumped
    assert "revoked-stamp-secret" not in dumped
    assert "key-next-secret" not in dumped
    assert "leaked-identity" not in dumped
    assert "leaked-public" not in dumped
    assert "leaked-type" not in dumped
    assert "leaked-issued" not in dumped
    assert "key-secret" not in dumped
    assert "identity_id" not in dumped
    assert "public_key" not in dumped
    assert "key_type" not in dumped
    assert "issued_at" not in dumped
    assert "revoked_at" not in dumped
    assert "replaced_by_key_id" not in dumped
    assert "metadata" not in dumped
    assert "private_key" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_key_class" not in dumped
    assert "participant_positions" not in dumped


def test_a_record_keeps_the_key_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn, metadata={"note": "meta-secret"})
    _quiet(created, "key-1", "active")
    assert _tables(conn) == ["live_key_record"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_key_record)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "signature" not in lowered
        assert "public" not in lowered
        assert "identity_id" not in lowered
        assert "key_type" not in lowered
        assert "issued" not in lowered
        assert "metadata" not in lowered
        assert "private_key" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        identity_id="id-other",
        public_key="pub-other",
        key_type="x25519",
        issued_at="issued-other",
        metadata={},
    )
    _quiet(again, "key-1", "active")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    revoked = _store(conn, status="revoked", revoked_at="revoked-stamp-secret")
    _quiet(revoked, "key-1", "revoked")
    replaced = _store(
        conn,
        status="replaced",
        replaced_by_key_id="key-next-secret",
    )
    _quiet(replaced, "key-1", "replaced")
    other = _store(conn, key_id="key-2", identity_id="id-2")
    _quiet(other, "key-2", "active")
    before = _dump(conn)
    changes = conn.total_changes
    again_revoked = _store(conn, status="revoked", revoked_at="later")
    _quiet(again_revoked, "key-1", "revoked")
    again_replaced = _store(conn, status="replaced")
    _quiet(again_replaced, "key-1", "replaced")
    again_other = _store(conn, key_id="key-2", public_key="pub-again")
    _quiet(again_other, "key-2", "active")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "private_key", private_key="secret")
    _refuses(conn, "private_key", private_key="")
    _refuses(conn, "missing_field", key_id="")
    _refuses(conn, "missing_field", key_id=None)
    _refuses(conn, "missing_field", identity_id="")
    _refuses(conn, "missing_field", identity_id=None)
    _refuses(conn, "missing_field", key_type="")
    _refuses(conn, "missing_field", key_type=1)
    _refuses(conn, "missing_field", public_key="")
    _refuses(conn, "missing_field", public_key=None)
    _refuses(conn, "missing_field", issued_at="")
    _refuses(conn, "missing_field", issued_at=None)
    _refuses(conn, "bad_status", status="expired")
    _refuses(conn, "bad_status", status="")
    _refuses(conn, "bad_status", status=None)
    _refuses(conn, "identity_is_key", key_id="same", identity_id="same")
    _refuses(conn, "bad_metadata", metadata=[])
    _refuses(conn, "bad_metadata", metadata="note")
    _refuses(conn, "bad_metadata", metadata=0)
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol="yes")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ACTIVE, REPLACED, REVOKED, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_key_record" in dumped
    assert "key-1" in dumped
    assert "key-2" in dumped
    assert "active" in dumped
    assert "revoked" in dumped
    assert "replaced" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("private_key", {"private_key": "secret"}),
        ("private_key", {"private_key": ""}),
        ("missing_field", {"key_id": ""}),
        ("missing_field", {"key_id": None}),
        ("missing_field", {"identity_id": ""}),
        ("missing_field", {"identity_id": None}),
        ("missing_field", {"key_type": ""}),
        ("missing_field", {"key_type": 1}),
        ("missing_field", {"public_key": ""}),
        ("missing_field", {"public_key": None}),
        ("missing_field", {"issued_at": ""}),
        ("missing_field", {"issued_at": None}),
        ("bad_status", {"status": "expired"}),
        ("bad_status", {"status": ""}),
        ("bad_status", {"status": None}),
        ("identity_is_key", {"key_id": "same", "identity_id": "same"}),
        ("bad_metadata", {"metadata": []}),
        ("bad_metadata", {"metadata": "note"}),
        ("bad_metadata", {"metadata": 0}),
        ("dishonest_claim", {"holds_sol": None}),
        ("dishonest_claim", {"writes_balance": 0}),
        ("dishonest_claim", {"routes_sol": "yes"}),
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
    _refuses(conn, "private_key", private_key="secret")
    _refuses(conn, "missing_field", public_key="")
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_key_record").fetchone()[0]
    assert count == 0
    assert "id-1" not in before
    assert "pub" not in before


def test_a_result_that_is_not_a_record_writes_nothing() -> None:
    original = live.check_key_record
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "record"
        return result

    live.check_key_record = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_key_record = original
    assert created["kind"] == "record"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_key_record
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_key_record = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_record = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_key_record
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_key_record = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_record = original
    assert _tables(conn) == []


def test_a_missing_key_id_is_history_rewrite() -> None:
    original = live.check_key_record
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["key_id"]
        return result

    live.check_key_record = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_record = original
    assert _tables(conn) == []


def test_an_empty_key_id_is_history_rewrite() -> None:
    original = live.check_key_record
    conn = _private()

    def empty(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["key_id"] = ""
        return result

    live.check_key_record = empty
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_record = original
    assert _tables(conn) == []


def test_a_missing_status_is_history_rewrite() -> None:
    original = live.check_key_record
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["status"]
        return result

    live.check_key_record = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_record = original
    assert _tables(conn) == []


def test_a_bad_status_on_the_result_is_history_rewrite() -> None:
    original = live.check_key_record
    conn = _private()

    def expired(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["status"] = "expired"
        return result

    live.check_key_record = expired
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_record = original
    assert _tables(conn) == []


def test_a_missing_private_bit_writes_nothing() -> None:
    original = live.check_key_record
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["has_private"]
        return result

    live.check_key_record = missing
    try:
        created = _store(conn)
    finally:
        live.check_key_record = original
    assert "has_private" not in created
    assert _tables(conn) == []


def test_a_private_bit_that_is_not_false_is_history_rewrite() -> None:
    original = live.check_key_record
    conn = _private()

    def held(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["has_private"] = True
        return result

    live.check_key_record = held
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_record = original
    assert _tables(conn) == []


def test_an_identity_bit_that_is_not_false_is_history_rewrite() -> None:
    original = live.check_key_record
    conn = _private()

    def same(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["identity_is_key"] = True
        return result

    live.check_key_record = same
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_record = original
    assert _tables(conn) == []


def test_a_result_that_is_not_quiet_writes_nothing() -> None:
    original = live.check_key_record
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["has_private"] = "no"
        return result

    live.check_key_record = noisy
    try:
        created = _store(conn)
    finally:
        live.check_key_record = original
    assert created["has_private"] == "no"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_key_record
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_key_record = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_record = original
    assert _tables(conn) == []


def test_a_different_private_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_key_record (
            key_id, status, has_private, identity_is_key, readable
        ) VALUES ('key-1', 'active', 1, 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("key-1", "active", 1, 0, 1)]


def test_a_different_identity_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_key_record (
            key_id, status, has_private, identity_is_key, readable
        ) VALUES ('key-1', 'active', 0, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("key-1", "active", 0, 1, 1)]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_key_record (
            key_id, status, has_private, identity_is_key, readable
        ) VALUES ('key-1', 'revoked', 0, 0, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", status="revoked")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("key-1", "revoked", 0, 0, 0)]


def test_a_leaked_field_stays_off_the_row() -> None:
    original = live.check_key_record
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["identity_id"] = "leaked-identity"
        result["public_key"] = "leaked-public"
        result["key_type"] = "leaked-type"
        result["issued_at"] = "leaked-issued"
        result["private_key"] = "key-secret"
        result["metadata"] = {"note": "meta-secret"}
        return result

    live.check_key_record = leaked
    try:
        created = _store(conn)
    finally:
        live.check_key_record = original
    assert created["kind"] == "key_record"
    assert created["identity_id"] == "leaked-identity"
    assert created["public_key"] == "leaked-public"
    assert _rows(conn) == [ACTIVE]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_key_record SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_key_record")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ACTIVE]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_key_record(conn, "key-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
