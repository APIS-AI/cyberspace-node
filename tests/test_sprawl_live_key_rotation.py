"""A key rotation is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_key_rotation as rotation_check  # noqa: E402
import sprawl_live_key_rotation as live  # noqa: E402


COLUMNS = [
    "identity_id",
    "current_key_id",
    "identity_replaced",
    "ceremony_required",
    "readable",
]

PAIR_1 = ("id-rotate-1", "key-rotate-2", 0, 0, 1)
PAIR_2 = ("id-rotate-1", "key-rotate-3", 0, 0, 1)
PAIR_3 = ("id-rotate-2", "key-rotate-4", 0, 0, 1)

_FIELDS = {
    "identity_id": "id-rotate-1",
    "new_identity_id": "id-rotate-1",
    "prior_key_id": "prior-rotate-secret",
    "new_key_id": "key-rotate-2",
    "prior_status": "revoked",
    "current_key_id": "key-rotate-2",
    "private_uploaded": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-key-rotation-")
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
    return live.store_key_rotation(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT identity_id, current_key_id, identity_replaced,
                   ceremony_required, readable
            FROM live_key_rotation
            ORDER BY identity_id, current_key_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except rotation_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    identity_id: str,
    current_key_id: str,
) -> None:
    assert result == {
        "kind": "key_rotation",
        "readable": True,
        "stored": False,
        "identity_replaced": False,
        "ceremony_required": False,
        "identity_id": identity_id,
        "current_key_id": current_key_id,
    }
    assert "prior_key_id" not in result
    assert "new_key_id" not in result
    assert "new_identity_id" not in result
    assert "prior_status" not in result
    assert "private_uploaded" not in result
    rendered = repr(result)
    assert "prior-rotate-secret" not in rendered
    assert "prior-rotate-again" not in rendered
    assert "prior-rotate-later" not in rendered
    assert "prior-rotate-other" not in rendered
    assert "id-rotate-replaced" not in rendered
    assert "key-rotate-missing" not in rendered
    assert "status-rotate-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "prior-rotate-secret" not in dumped
    assert "prior-rotate-again" not in dumped
    assert "prior-rotate-later" not in dumped
    assert "prior-rotate-other" not in dumped
    assert "id-rotate-replaced" not in dumped
    assert "key-rotate-missing" not in dumped
    assert "status-rotate-secret" not in dumped
    assert "leaked-prior" not in dumped
    assert "leaked-new-key" not in dumped
    assert "leaked-identity" not in dumped
    assert "leaked-status" not in dumped
    assert "leaked-private" not in dumped
    assert "prior_key_id" not in dumped
    assert "new_key_id" not in dumped
    assert "new_identity_id" not in dumped
    assert "prior_status" not in dumped
    assert "private_uploaded" not in dumped
    assert "lamport" not in dumped
    assert "balance" not in dumped
    assert "live_login_challenge" not in dumped
    assert "participant_positions" not in dumped


def test_an_identity_records_the_current_key_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created, "id-rotate-1", "key-rotate-2")
    assert _tables(conn) == ["live_key_rotation"]
    names = [
        row[1] for row in conn.execute("PRAGMA table_info(live_key_rotation)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "prior" not in lowered
        assert "private" not in lowered
        assert "status" not in lowered
        assert "new_key" not in lowered
        assert "new_identity" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        prior_key_id="prior-rotate-again",
        prior_status="replaced",
    )
    _quiet(again, "id-rotate-1", "key-rotate-2")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    later = _store(
        conn,
        prior_key_id="prior-rotate-later",
        new_key_id="key-rotate-3",
        current_key_id="key-rotate-3",
        prior_status="replaced",
    )
    _quiet(later, "id-rotate-1", "key-rotate-3")
    other = _store(
        conn,
        identity_id="id-rotate-2",
        new_identity_id="id-rotate-2",
        prior_key_id="prior-rotate-other",
        new_key_id="key-rotate-4",
        current_key_id="key-rotate-4",
    )
    _quiet(other, "id-rotate-2", "key-rotate-4")
    before = _dump(conn)
    changes = conn.total_changes
    again_later = _store(
        conn,
        prior_key_id="prior-rotate-again",
        new_key_id="key-rotate-3",
        current_key_id="key-rotate-3",
        prior_status="revoked",
    )
    _quiet(again_later, "id-rotate-1", "key-rotate-3")
    again_other = _store(
        conn,
        identity_id="id-rotate-2",
        new_identity_id="id-rotate-2",
        prior_key_id="prior-rotate-secret",
        new_key_id="key-rotate-4",
        current_key_id="key-rotate-4",
        prior_status="replaced",
    )
    _quiet(again_other, "id-rotate-2", "key-rotate-4")
    again_first = _store(conn, prior_key_id="prior-rotate-other")
    _quiet(again_first, "id-rotate-1", "key-rotate-2")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    for key in (
        "identity_id",
        "new_identity_id",
        "prior_key_id",
        "new_key_id",
        "current_key_id",
    ):
        _refuses(conn, "missing_field", **{key: ""})
        _refuses(conn, "missing_field", **{key: None})
        _refuses(conn, "missing_field", **{key: 1})
    _refuses(conn, "identity_replaced", new_identity_id="id-rotate-replaced")
    _refuses(conn, "same_key", new_key_id="prior-rotate-secret")
    _refuses(conn, "prior_still_current", prior_status="active")
    _refuses(conn, "prior_still_current", prior_status="")
    _refuses(conn, "prior_still_current", prior_status=None)
    _refuses(conn, "prior_still_current", prior_status="status-rotate-secret")
    _refuses(conn, "missing_current", current_key_id="key-rotate-missing")
    _refuses(conn, "private_uploaded", private_uploaded=True)
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=1)
    _refuses(conn, "dishonest_claim", routes_sol="yes")
    _refuses(conn, "dishonest_claim", holds_sol=0)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR_1, PAIR_2, PAIR_3]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_key_rotation" in dumped
    assert "id-rotate-1" in dumped
    assert "id-rotate-2" in dumped
    assert "key-rotate-2" in dumped
    assert "key-rotate-3" in dumped
    assert "key-rotate-4" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("missing_field", {"identity_id": ""}),
        ("missing_field", {"new_identity_id": ""}),
        ("missing_field", {"prior_key_id": ""}),
        ("missing_field", {"new_key_id": ""}),
        ("missing_field", {"current_key_id": ""}),
        ("missing_field", {"identity_id": None}),
        ("missing_field", {"new_identity_id": None}),
        ("missing_field", {"prior_key_id": None}),
        ("missing_field", {"new_key_id": None}),
        ("missing_field", {"current_key_id": None}),
        ("missing_field", {"identity_id": 1}),
        ("identity_replaced", {"new_identity_id": "id-rotate-replaced"}),
        ("same_key", {"new_key_id": "prior-rotate-secret"}),
        ("prior_still_current", {"prior_status": "active"}),
        ("prior_still_current", {"prior_status": ""}),
        ("prior_still_current", {"prior_status": None}),
        ("prior_still_current", {"prior_status": "status-rotate-secret"}),
        ("missing_current", {"current_key_id": "key-rotate-missing"}),
        ("private_uploaded", {"private_uploaded": True}),
        ("dishonest_claim", {"holds_sol": None}),
        ("dishonest_claim", {"writes_balance": 1}),
        ("dishonest_claim", {"routes_sol": "yes"}),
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
    _refuses(conn, "missing_field", identity_id="")
    _refuses(conn, "same_key", new_key_id="prior-rotate-secret")
    _refuses(conn, "private_uploaded", private_uploaded=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_key_rotation").fetchone()[0]
    assert count == 0
    assert "prior-rotate-secret" not in before


def test_a_result_that_is_not_a_rotation_writes_nothing() -> None:
    original = live.check_key_rotation
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "rotation"
        return result

    live.check_key_rotation = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_key_rotation = original
    assert created["kind"] == "rotation"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_key_rotation
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_key_rotation = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_rotation = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_key_rotation
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_key_rotation = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_rotation = original
    assert _tables(conn) == []


def test_a_missing_identity_id_is_history_rewrite() -> None:
    original = live.check_key_rotation
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["identity_id"]
        return result

    live.check_key_rotation = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_rotation = original
    assert _tables(conn) == []


def test_an_empty_identity_id_is_history_rewrite() -> None:
    original = live.check_key_rotation
    conn = _private()

    def empty(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["identity_id"] = ""
        return result

    live.check_key_rotation = empty
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_rotation = original
    assert _tables(conn) == []


def test_a_non_string_identity_id_is_history_rewrite() -> None:
    original = live.check_key_rotation
    conn = _private()

    def number(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["identity_id"] = 1
        return result

    live.check_key_rotation = number
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_rotation = original
    assert _tables(conn) == []


def test_a_missing_current_key_is_history_rewrite() -> None:
    original = live.check_key_rotation
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["current_key_id"]
        return result

    live.check_key_rotation = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_rotation = original
    assert _tables(conn) == []


def test_an_empty_current_key_is_history_rewrite() -> None:
    original = live.check_key_rotation
    conn = _private()

    def empty(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["current_key_id"] = ""
        return result

    live.check_key_rotation = empty
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_rotation = original
    assert _tables(conn) == []


def test_a_non_string_current_key_is_history_rewrite() -> None:
    original = live.check_key_rotation
    conn = _private()

    def number(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["current_key_id"] = 1
        return result

    live.check_key_rotation = number
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_rotation = original
    assert _tables(conn) == []


def test_an_identity_replaced_bit_that_is_not_false_is_history_rewrite() -> None:
    original = live.check_key_rotation
    conn = _private()

    def replaced(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["identity_replaced"] = True
        return result

    live.check_key_rotation = replaced
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_rotation = original
    assert _tables(conn) == []


def test_a_ceremony_bit_that_is_not_false_is_history_rewrite() -> None:
    original = live.check_key_rotation
    conn = _private()

    def ceremony(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["ceremony_required"] = True
        return result

    live.check_key_rotation = ceremony
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_rotation = original
    assert _tables(conn) == []


def test_a_missing_identity_replaced_bit_writes_nothing() -> None:
    original = live.check_key_rotation
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["identity_replaced"]
        return result

    live.check_key_rotation = missing
    try:
        created = _store(conn)
    finally:
        live.check_key_rotation = original
    assert "identity_replaced" not in created
    assert _tables(conn) == []


def test_a_missing_ceremony_bit_writes_nothing() -> None:
    original = live.check_key_rotation
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["ceremony_required"]
        return result

    live.check_key_rotation = missing
    try:
        created = _store(conn)
    finally:
        live.check_key_rotation = original
    assert "ceremony_required" not in created
    assert _tables(conn) == []


def test_a_result_that_is_not_quiet_writes_nothing() -> None:
    original = live.check_key_rotation
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["identity_replaced"] = "yes"
        return result

    live.check_key_rotation = noisy
    try:
        created = _store(conn)
    finally:
        live.check_key_rotation = original
    assert created["identity_replaced"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_key_rotation
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_key_rotation = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_rotation = original
    assert _tables(conn) == []


def test_a_different_replaced_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_key_rotation (
            identity_id, current_key_id, identity_replaced,
            ceremony_required, readable
        ) VALUES ('id-rotate-1', 'key-rotate-2', 1, 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("id-rotate-1", "key-rotate-2", 1, 0, 1)]


def test_a_different_ceremony_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_key_rotation (
            identity_id, current_key_id, identity_replaced,
            ceremony_required, readable
        ) VALUES ('id-rotate-1', 'key-rotate-3', 0, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(
        conn,
        "history_rewrite",
        new_key_id="key-rotate-3",
        current_key_id="key-rotate-3",
        prior_status="replaced",
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("id-rotate-1", "key-rotate-3", 0, 1, 1)]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_key_rotation (
            identity_id, current_key_id, identity_replaced,
            ceremony_required, readable
        ) VALUES ('id-rotate-2', 'key-rotate-4', 0, 0, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(
        conn,
        "history_rewrite",
        identity_id="id-rotate-2",
        new_identity_id="id-rotate-2",
        new_key_id="key-rotate-4",
        current_key_id="key-rotate-4",
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("id-rotate-2", "key-rotate-4", 0, 0, 0)]


def test_a_leaked_prior_key_stays_off_the_row() -> None:
    original = live.check_key_rotation
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["prior_key_id"] = "leaked-prior"
        result["new_key_id"] = "leaked-new-key"
        result["new_identity_id"] = "leaked-identity"
        result["prior_status"] = "leaked-status"
        result["private_uploaded"] = "leaked-private"
        return result

    live.check_key_rotation = leaked
    try:
        created = _store(conn)
    finally:
        live.check_key_rotation = original
    assert created["kind"] == "key_rotation"
    assert created["prior_key_id"] == "leaked-prior"
    assert created["identity_id"] == "id-rotate-1"
    assert created["current_key_id"] == "key-rotate-2"
    assert created["identity_replaced"] is False
    assert created["ceremony_required"] is False
    assert _rows(conn) == [PAIR_1]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_key_rotation SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_key_rotation")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR_1]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_key_rotation(conn, "id-rotate-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
