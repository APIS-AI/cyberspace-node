"""A private key rule is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_private_key_rule as live  # noqa: E402
import sprawl_private_key_rule as rule_check  # noqa: E402


COLUMNS = [
    "local_only",
    "registry_has_private",
    "readable",
]

RULE = (1, 0, 1)

_FIELDS = {
    "holder": "local_client",
    "uploaded_to": None,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-private-key-rule-")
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
    return live.store_private_key_rule(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT local_only, registry_has_private, readable
            FROM live_private_key_rule
            ORDER BY local_only
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except rule_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result == {
        "kind": "private_key_rule",
        "readable": True,
        "stored": False,
        "local_only": True,
        "registry_has_private": False,
    }
    rendered = repr(result)
    assert "local_client" not in rendered
    assert "holder" not in result
    assert "uploaded_to" not in result
    assert "key-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "local_client" not in dumped
    assert "leaked-holder" not in dumped
    assert "leaked-upload" not in dumped
    assert "key-secret" not in dumped
    assert "holder" not in dumped
    assert "uploaded_to" not in dumped
    assert "elsewhere" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_relay_lease" not in dumped
    assert "participant_positions" not in dumped


def test_a_rule_records_the_policy_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_private_key_rule"]
    names = [
        row[1] for row in conn.execute("PRAGMA table_info(live_private_key_rule)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "holder" not in lowered
        assert "upload" not in lowered
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "signature" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "not_local", holder="node")
    _refuses(conn, "not_local", holder="")
    _refuses(conn, "not_local", holder=None)
    _refuses(conn, "not_local", holder="local")
    _refuses(conn, "uploaded_registry", uploaded_to="registry")
    _refuses(conn, "uploaded_node", uploaded_to="node")
    _refuses(conn, "uploaded_room", uploaded_to="room")
    _refuses(conn, "uploaded_klaw", uploaded_to="klaw")
    _refuses(conn, "uploaded", uploaded_to="elsewhere")
    _refuses(conn, "uploaded", uploaded_to="")
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [RULE]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_private_key_rule" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("not_local", {"holder": "node"}),
        ("not_local", {"holder": ""}),
        ("not_local", {"holder": None}),
        ("not_local", {"holder": "registry"}),
        ("uploaded_registry", {"uploaded_to": "registry"}),
        ("uploaded_node", {"uploaded_to": "node"}),
        ("uploaded_room", {"uploaded_to": "room"}),
        ("uploaded_klaw", {"uploaded_to": "klaw"}),
        ("uploaded", {"uploaded_to": "elsewhere"}),
        ("uploaded", {"uploaded_to": ""}),
        ("dishonest_claim", {"holds_sol": None}),
        ("dishonest_claim", {"writes_balance": 1}),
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
    _refuses(conn, "not_local", holder="node")
    _refuses(conn, "uploaded_registry", uploaded_to="registry")
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_private_key_rule").fetchone()[0]
    assert count == 0
    assert "local_client" not in before


def test_a_result_that_is_not_a_rule_writes_nothing() -> None:
    original = live.check_private_key_rule
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "rule"
        return result

    live.check_private_key_rule = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_private_key_rule = original
    assert created["kind"] == "rule"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_private_key_rule
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_private_key_rule = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_private_key_rule = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_private_key_rule
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_private_key_rule = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_private_key_rule = original
    assert _tables(conn) == []


def test_a_missing_local_bit_writes_nothing() -> None:
    original = live.check_private_key_rule
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["local_only"]
        return result

    live.check_private_key_rule = missing
    try:
        created = _store(conn)
    finally:
        live.check_private_key_rule = original
    assert "local_only" not in created
    assert _tables(conn) == []


def test_a_local_bit_that_is_not_true_is_history_rewrite() -> None:
    original = live.check_private_key_rule
    conn = _private()

    def remote(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["local_only"] = False
        return result

    live.check_private_key_rule = remote
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_private_key_rule = original
    assert _tables(conn) == []


def test_a_registry_bit_that_is_not_false_is_history_rewrite() -> None:
    original = live.check_private_key_rule
    conn = _private()

    def held(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["registry_has_private"] = True
        return result

    live.check_private_key_rule = held
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_private_key_rule = original
    assert _tables(conn) == []


def test_a_result_that_is_not_quiet_writes_nothing() -> None:
    original = live.check_private_key_rule
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["local_only"] = "yes"
        return result

    live.check_private_key_rule = noisy
    try:
        created = _store(conn)
    finally:
        live.check_private_key_rule = original
    assert created["local_only"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_private_key_rule
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_private_key_rule = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_private_key_rule = original
    assert _tables(conn) == []


def test_a_different_registry_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_private_key_rule (
            local_only, registry_has_private, readable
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
        INSERT INTO live_private_key_rule (
            local_only, registry_has_private, readable
        ) VALUES (1, 0, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [(1, 0, 0)]


def test_a_leaked_holder_stays_off_the_row() -> None:
    original = live.check_private_key_rule
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holder"] = "leaked-holder"
        result["uploaded_to"] = "leaked-upload"
        result["private_key"] = "key-secret"
        return result

    live.check_private_key_rule = leaked
    try:
        created = _store(conn)
    finally:
        live.check_private_key_rule = original
    assert created["kind"] == "private_key_rule"
    assert created["holder"] == "leaked-holder"
    assert _rows(conn) == [RULE]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_private_key_rule SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_private_key_rule")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [RULE]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_private_key_rule(conn, "local_client")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
