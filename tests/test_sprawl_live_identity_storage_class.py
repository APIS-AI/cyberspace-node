"""An identity-storage-class claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_identity_storage_class as storage_check  # noqa: E402
import sprawl_live_identity_storage_class as live  # noqa: E402


COLUMNS = [
    "kind",
    "storage_class",
    "local_only",
    "readable",
]

CANONICAL = ("identity_storage_class", "canonical", 0, 1)
PRIVATE = ("identity_storage_class", "private_key", 1, 1)
PROFILE = ("identity_storage_class", "profile", 0, 1)

_FIELDS = {
    "storage_class": "canonical",
    "exposed_through_room_api": False,
    "required_for_room_read": False,
    "includes_private_key": False,
    "used_as_proof": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-identity-storage-class-")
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
    return live.store_identity_storage_class(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, storage_class, local_only, readable
            FROM live_identity_storage_class
            ORDER BY storage_class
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


def _quiet(result: dict[str, object], storage_class: str) -> None:
    assert result == {
        "kind": "identity_storage_class",
        "readable": True,
        "stored": False,
        "storage_class": storage_class,
        "local_only": storage_class == "private_key",
    }
    assert "includes_private_key" not in result
    assert "exposed_through_room_api" not in result
    assert "required_for_room_read" not in result
    assert "used_as_proof" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "identity-storage-key-secret" not in rendered
    assert "identity-storage-id-secret" not in rendered
    assert "display-name-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "identity-storage-key-secret" not in dumped
    assert "identity-storage-id-secret" not in dumped
    assert "display-name-secret" not in dumped
    assert "includes_private_key" not in dumped
    assert "exposed_through_room_api" not in dumped
    assert "required_for_room_read" not in dumped
    assert "used_as_proof" not in dumped
    assert "key_material" not in dumped
    assert "identity_id" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "live_listing_eligibility" not in dumped
    assert "participant_positions" not in dumped


def test_a_claim_records_the_class_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created, "canonical")
    assert _tables(conn) == ["live_identity_storage_class"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_identity_storage_class)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "key" not in lowered
        assert "proof" not in lowered
        assert "exposed" not in lowered
        assert "identity_id" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert "sol" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again, "canonical")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    profile = _store(conn, storage_class="profile")
    _quiet(profile, "profile")
    private = _store(conn, storage_class="private_key")
    _quiet(private, "private_key")
    assert private["local_only"] is True
    before = _dump(conn)
    changes = conn.total_changes
    for storage_class in ("canonical", "profile", "private_key"):
        repeated = _store(conn, storage_class=storage_class)
        _quiet(repeated, storage_class)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "bad_class", storage_class="display-name-secret")
    _refuses(conn, "bad_class", storage_class="")
    _refuses(conn, "bad_class", storage_class=None)
    _refuses(conn, "bad_class", storage_class=1)
    _refuses(conn, "private_key", includes_private_key=True)
    _refuses(
        conn,
        "private_key",
        storage_class="private_key",
        includes_private_key=True,
    )
    _refuses(conn, "exposed", exposed_through_room_api=True)
    _refuses(conn, "room_read", required_for_room_read=True)
    _refuses(conn, "not_proof", used_as_proof=True)
    _refuses(conn, "not_proof", storage_class="profile", used_as_proof=True)
    _refuses(conn, "dishonest_claim", holds_sol=0)
    _refuses(conn, "dishonest_claim", writes_balance=None)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "dishonest_claim", exposed_through_room_api=1)
    _refuses(conn, "dishonest_claim", includes_private_key=0)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [CANONICAL, PRIVATE, PROFILE]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_identity_storage_class" in dumped
    assert "canonical" in dumped
    assert "profile" in dumped
    assert "private_key" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("bad_class", {"storage_class": "display-name-secret"}),
        ("bad_class", {"storage_class": ""}),
        ("bad_class", {"storage_class": None}),
        ("bad_class", {"storage_class": 1}),
        ("private_key", {"includes_private_key": True}),
        (
            "private_key",
            {"storage_class": "private_key", "includes_private_key": True},
        ),
        ("exposed", {"exposed_through_room_api": True}),
        ("room_read", {"required_for_room_read": True}),
        ("not_proof", {"used_as_proof": True}),
        ("not_proof", {"storage_class": "profile", "used_as_proof": True}),
        ("dishonest_claim", {"holds_sol": 0}),
        ("dishonest_claim", {"writes_balance": None}),
        ("dishonest_claim", {"routes_sol": "no"}),
        ("dishonest_claim", {"exposed_through_room_api": 1}),
        ("dishonest_claim", {"required_for_room_read": "no"}),
        ("dishonest_claim", {"includes_private_key": 0}),
        ("dishonest_claim", {"used_as_proof": None}),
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
    _refuses(conn, "bad_class", storage_class="display-name-secret")
    _refuses(conn, "private_key", includes_private_key=True)
    _refuses(conn, "exposed", exposed_through_room_api=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_identity_storage_class"
    ).fetchone()[0]
    assert count == 0
    assert "display-name-secret" not in before
    assert "identity-storage-key-secret" not in before


def test_a_result_that_is_not_the_class_writes_nothing() -> None:
    original = live.check_identity_storage_class
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "storage"
        return result

    live.check_identity_storage_class = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_identity_storage_class = original
    assert created["kind"] == "storage"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_identity_storage_class
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_identity_storage_class = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_identity_storage_class = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_identity_storage_class
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_identity_storage_class = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_identity_storage_class = original
    assert _tables(conn) == []


def test_a_missing_storage_class_is_history_rewrite() -> None:
    original = live.check_identity_storage_class
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["storage_class"]
        return result

    live.check_identity_storage_class = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_identity_storage_class = original
    assert _tables(conn) == []


def test_a_storage_class_that_is_not_a_string_is_history_rewrite() -> None:
    original = live.check_identity_storage_class
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["storage_class"] = 1
        return result

    live.check_identity_storage_class = noisy
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_identity_storage_class = original
    assert _tables(conn) == []


def test_an_unknown_storage_class_is_history_rewrite() -> None:
    original = live.check_identity_storage_class
    conn = _private()

    def unknown(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["storage_class"] = "display-name-secret"
        return result

    live.check_identity_storage_class = unknown
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_identity_storage_class = original
    assert _tables(conn) == []
    _stays_off(_dump(conn))


def test_a_missing_local_only_bit_is_history_rewrite() -> None:
    original = live.check_identity_storage_class
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["local_only"]
        return result

    live.check_identity_storage_class = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_identity_storage_class = original
    assert _tables(conn) == []


def test_a_local_only_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    original = live.check_identity_storage_class
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["local_only"] = 1
        return result

    live.check_identity_storage_class = noisy
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_identity_storage_class = original
    assert _tables(conn) == []


def test_a_local_only_bit_that_does_not_match_the_class_is_history_rewrite() -> None:
    original = live.check_identity_storage_class
    conn = _private()

    def mismatched(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["local_only"] = True
        return result

    live.check_identity_storage_class = mismatched
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_identity_storage_class = original
    assert _tables(conn) == []

    def open_key(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["local_only"] = False
        return result

    live.check_identity_storage_class = open_key
    try:
        _refuses(conn, "history_rewrite", storage_class="private_key")
    finally:
        live.check_identity_storage_class = original
    assert _tables(conn) == []


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_identity_storage_class
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_identity_storage_class = noisy
    try:
        created = _store(conn)
    finally:
        live.check_identity_storage_class = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_identity_storage_class
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_identity_storage_class = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_identity_storage_class = original
    assert _tables(conn) == []


def test_a_different_local_only_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_identity_storage_class (
            kind, storage_class, local_only, readable
        ) VALUES ('identity_storage_class', 'canonical', 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("identity_storage_class", "canonical", 1, 1)]
    created = _store(conn, storage_class="profile")
    _quiet(created, "profile")
    assert _rows(conn) == [
        ("identity_storage_class", "canonical", 1, 1),
        PROFILE,
    ]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_identity_storage_class (
            kind, storage_class, local_only, readable
        ) VALUES ('identity_storage_class', 'canonical', 0, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("identity_storage_class", "canonical", 0, 0)]


def test_a_leaked_record_stays_off_the_row() -> None:
    original = live.check_identity_storage_class
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["key_material"] = "identity-storage-key-secret"
        result["identity_id"] = "identity-storage-id-secret"
        result["includes_private_key"] = True
        return result

    live.check_identity_storage_class = leaked
    try:
        created = _store(conn)
    finally:
        live.check_identity_storage_class = original
    assert created["kind"] == "identity_storage_class"
    assert created["storage_class"] == "canonical"
    assert created["local_only"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [CANONICAL]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_identity_storage_class SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_identity_storage_class")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [CANONICAL]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_identity_storage_class(  # type: ignore[misc]
            conn,
            "canonical",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
