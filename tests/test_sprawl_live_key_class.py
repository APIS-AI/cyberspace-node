"""A key class is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_key_class as class_check  # noqa: E402
import sprawl_live_key_class as live  # noqa: E402


COLUMNS = [
    "key_class",
    "separate",
    "commerce_is_balance",
    "readable",
]

IDENTITY = ("identity", 1, 0, 1)
AUTHORITY = ("authority", 1, 0, 1)
SERVICE = ("service", 1, 0, 1)

_FIELDS = {
    "key_class": "identity",
    "service_kind": None,
    "used_as_identity": False,
    "mixed_into_identity": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-key-class-")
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
    return live.store_key_class(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT key_class, separate, commerce_is_balance, readable
            FROM live_key_class
            ORDER BY key_class
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except class_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], key_class: str) -> None:
    assert result == {
        "kind": "key_class",
        "readable": True,
        "stored": False,
        "key_class": key_class,
        "separate": True,
        "commerce_is_balance": False,
    }
    assert "service_kind" not in result
    assert "used_as_identity" not in result
    assert "mixed_into_identity" not in result
    rendered = repr(result)
    assert "plugin_signing" not in rendered
    assert "kind-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "plugin_signing" not in dumped
    assert "recovery" not in dumped
    assert "relay" not in dumped
    assert "service_kind" not in dumped
    assert "used_as_identity" not in dumped
    assert "mixed_into_identity" not in dumped
    assert "kind-secret" not in dumped
    assert "leaked-kind" not in dumped
    assert "lamport" not in dumped
    assert "live_private_key_rule" not in dumped
    assert "participant_positions" not in dumped


def test_a_class_records_the_separation_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created, "identity")
    assert _tables(conn) == ["live_key_class"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_key_class)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "signature" not in lowered
        assert "service_kind" not in lowered
        assert "private" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, used_as_identity=True)
    _quiet(again, "identity")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    authority = _store(conn, key_class="authority")
    _quiet(authority, "authority")
    before = _dump(conn)
    changes = conn.total_changes
    authority_again = _store(conn, key_class="authority", used_as_identity=False)
    _quiet(authority_again, "authority")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    service = _store(conn, key_class="service", service_kind="relay")
    _quiet(service, "service")
    assert "relay" not in repr(service)
    before = _dump(conn)
    changes = conn.total_changes
    for service_kind in ("plugin_signing", "commerce", "recovery"):
        repeated = _store(conn, key_class="service", service_kind=service_kind)
        _quiet(repeated, "service")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "bad_class", key_class="balance")
    _refuses(conn, "bad_class", key_class="")
    _refuses(conn, "bad_class", key_class=None)
    _refuses(conn, "mixed_into_identity", mixed_into_identity=True)
    _refuses(
        conn,
        "mixed_into_identity",
        key_class="service",
        service_kind="commerce",
        mixed_into_identity=True,
    )
    _refuses(conn, "authority_as_identity", key_class="authority", used_as_identity=True)
    _refuses(conn, "bad_service", key_class="service")
    _refuses(conn, "bad_service", key_class="service", service_kind=None)
    _refuses(conn, "bad_service", key_class="service", service_kind="balance")
    _refuses(conn, "bad_service", key_class="service", service_kind="")
    _refuses(conn, "bad_service", key_class="identity", service_kind="relay")
    _refuses(conn, "bad_service", key_class="authority", service_kind="commerce")
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=1)
    _refuses(conn, "dishonest_claim", routes_sol="yes")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [AUTHORITY, IDENTITY, SERVICE]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_key_class" in dumped
    assert "identity" in dumped
    assert "authority" in dumped
    assert "service" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("bad_class", {"key_class": "balance"}),
        ("bad_class", {"key_class": ""}),
        ("bad_class", {"key_class": None}),
        ("mixed_into_identity", {"mixed_into_identity": True}),
        ("mixed_into_identity", {"key_class": "authority", "mixed_into_identity": True}),
        ("authority_as_identity", {"key_class": "authority", "used_as_identity": True}),
        ("bad_service", {"key_class": "service"}),
        ("bad_service", {"key_class": "service", "service_kind": None}),
        ("bad_service", {"key_class": "service", "service_kind": "balance"}),
        ("bad_service", {"key_class": "service", "service_kind": ""}),
        ("bad_service", {"key_class": "identity", "service_kind": "relay"}),
        ("bad_service", {"key_class": "authority", "service_kind": "recovery"}),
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
    _refuses(conn, "bad_class", key_class="balance")
    _refuses(conn, "bad_service", key_class="service", service_kind="balance")
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_key_class").fetchone()[0]
    assert count == 0
    assert "plugin_signing" not in before


def test_a_result_that_is_not_a_class_writes_nothing() -> None:
    original = live.check_key_class
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "class"
        return result

    live.check_key_class = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_key_class = original
    assert created["kind"] == "class"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_key_class
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_key_class = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_class = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_key_class
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_key_class = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_class = original
    assert _tables(conn) == []


def test_a_missing_class_is_history_rewrite() -> None:
    original = live.check_key_class
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["key_class"]
        return result

    live.check_key_class = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_class = original
    assert _tables(conn) == []


def test_an_unknown_class_is_history_rewrite() -> None:
    original = live.check_key_class
    conn = _private()

    def unknown(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["key_class"] = "balance"
        return result

    live.check_key_class = unknown
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_class = original
    assert _tables(conn) == []


def test_a_separate_bit_that_is_not_true_is_history_rewrite() -> None:
    original = live.check_key_class
    conn = _private()

    def mixed(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["separate"] = False
        return result

    live.check_key_class = mixed
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_class = original
    assert _tables(conn) == []


def test_a_commerce_bit_that_is_not_false_is_history_rewrite() -> None:
    original = live.check_key_class
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["commerce_is_balance"] = True
        return result

    live.check_key_class = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_class = original
    assert _tables(conn) == []


def test_a_result_that_is_not_quiet_writes_nothing() -> None:
    original = live.check_key_class
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["separate"] = "yes"
        return result

    live.check_key_class = noisy
    try:
        created = _store(conn)
    finally:
        live.check_key_class = original
    assert created["separate"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_key_class
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_key_class = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_key_class = original
    assert _tables(conn) == []


def test_a_different_separate_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_key_class (
            key_class, separate, commerce_is_balance, readable
        ) VALUES ('identity', 0, 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("identity", 0, 0, 1)]


def test_a_different_commerce_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_key_class (
            key_class, separate, commerce_is_balance, readable
        ) VALUES ('service', 1, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", key_class="service", service_kind="commerce")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("service", 1, 1, 1)]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_key_class (
            key_class, separate, commerce_is_balance, readable
        ) VALUES ('authority', 1, 0, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", key_class="authority")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("authority", 1, 0, 0)]


def test_a_leaked_service_kind_stays_off_the_row() -> None:
    original = live.check_key_class
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["service_kind"] = "leaked-kind"
        result["used_as_identity"] = True
        result["mixed_into_identity"] = True
        result["private_key"] = "kind-secret"
        return result

    live.check_key_class = leaked
    try:
        created = _store(conn, key_class="service", service_kind="plugin_signing")
    finally:
        live.check_key_class = original
    assert created["kind"] == "key_class"
    assert created["service_kind"] == "leaked-kind"
    assert _rows(conn) == [SERVICE]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_key_class SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_key_class")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [IDENTITY]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_key_class(conn, "identity")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
