"""A registry-independence claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_registry_independence as live  # noqa: E402
import sprawl_registry_independence as independence_check  # noqa: E402


COLUMNS = [
    "kind",
    "node_standalone",
    "registry_standalone",
    "klaw_required",
    "readable",
]

ACCEPTED = ("registry_independence", 1, 1, 0, 1)

_FIELDS = {
    "node_standalone": True,
    "registry_standalone": True,
    "klaw_required": False,
    "deferred": None,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-registry-independence-")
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
    return live.store_registry_independence(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, node_standalone, registry_standalone,
                klaw_required, readable
            FROM live_registry_independence
            ORDER BY kind
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except independence_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result == {
        "kind": "registry_independence",
        "readable": True,
        "stored": False,
        "node_standalone": True,
        "registry_standalone": True,
        "klaw_required": False,
    }
    assert "deferred" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "key_recovery" not in rendered
    assert "wallet_verification" not in rendered
    assert "federated_registry" not in rendered
    assert "object_blob_policy" not in rendered
    assert "banlist_storage" not in rendered
    assert "commerce_ledger" not in rendered
    assert "registry-independence-secret" not in rendered
    assert "not_a_feature" not in rendered


def _stays_off(dumped: str) -> None:
    assert "key_recovery" not in dumped
    assert "wallet_verification" not in dumped
    assert "federated_registry" not in dumped
    assert "object_blob_policy" not in dumped
    assert "banlist_storage" not in dumped
    assert "commerce_ledger" not in dumped
    assert "registry-independence-secret" not in dumped
    assert "not_a_feature" not in dumped
    assert "deferred" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "live_identity_storage_class" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "not_standalone", node_standalone=False)
    _refuses(conn, "not_standalone", registry_standalone=False)
    _refuses(
        conn,
        "not_standalone",
        node_standalone=False,
        registry_standalone=False,
    )
    _refuses(conn, "klaw_required", klaw_required=True)
    _refuses(conn, "deferred", deferred="key_recovery")
    _refuses(conn, "deferred", deferred="wallet_verification")
    _refuses(conn, "deferred", deferred="federated_registry")
    _refuses(conn, "deferred", deferred="object_blob_policy")
    _refuses(conn, "deferred", deferred="banlist_storage")
    _refuses(conn, "retired_ledger", deferred="commerce_ledger")
    _refuses(conn, "bad_deferred", deferred="not_a_feature")
    _refuses(conn, "bad_deferred", deferred="registry-independence-secret")
    _refuses(conn, "bad_deferred", deferred="")
    _refuses(conn, "bad_deferred", deferred=1)
    _refuses(conn, "bad_deferred", deferred=False)
    _refuses(conn, "dishonest_claim", node_standalone=1)
    _refuses(conn, "dishonest_claim", registry_standalone=None)
    _refuses(conn, "dishonest_claim", klaw_required=0)
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_registry_independence"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_registry_independence)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "deferred" not in lowered
        assert "key" not in lowered
        assert "wallet" not in lowered
        assert "ledger" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert "sol" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, deferred=None)
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ACCEPTED]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_registry_independence" in dumped
    assert "registry_independence" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "not_standalone", node_standalone=False)
    _refuses(conn, "klaw_required", klaw_required=True)
    _refuses(conn, "deferred", deferred="key_recovery")
    _refuses(conn, "retired_ledger", deferred="commerce_ledger")
    _refuses(conn, "bad_deferred", deferred="registry-independence-secret")
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_registry_independence"
    ).fetchone()[0]
    assert count == 0
    assert "key_recovery" not in before
    assert "registry-independence-secret" not in before


def test_a_result_that_is_not_the_independence_writes_nothing() -> None:
    original = live.check_registry_independence
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "independence"
        return result

    live.check_registry_independence = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_registry_independence = original
    assert created["kind"] == "independence"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_registry_independence
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_registry_independence = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_registry_independence = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_registry_independence
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_registry_independence = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_registry_independence = original
    assert _tables(conn) == []


def test_a_missing_node_standalone_bit_is_history_rewrite() -> None:
    original = live.check_registry_independence
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["node_standalone"]
        return result

    live.check_registry_independence = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_registry_independence = original
    assert _tables(conn) == []


def test_a_node_standalone_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    original = live.check_registry_independence
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["node_standalone"] = 1
        return result

    live.check_registry_independence = noisy
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_registry_independence = original
    assert _tables(conn) == []


def test_a_node_that_is_not_standalone_is_history_rewrite() -> None:
    original = live.check_registry_independence
    conn = _private()

    def dependent(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["node_standalone"] = False
        return result

    live.check_registry_independence = dependent
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_registry_independence = original
    assert _tables(conn) == []


def test_a_missing_registry_standalone_bit_is_history_rewrite() -> None:
    original = live.check_registry_independence
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["registry_standalone"]
        return result

    live.check_registry_independence = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_registry_independence = original
    assert _tables(conn) == []


def test_a_registry_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    original = live.check_registry_independence
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["registry_standalone"] = 1
        return result

    live.check_registry_independence = noisy
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_registry_independence = original
    assert _tables(conn) == []


def test_a_registry_that_is_not_standalone_is_history_rewrite() -> None:
    original = live.check_registry_independence
    conn = _private()

    def dependent(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["registry_standalone"] = False
        return result

    live.check_registry_independence = dependent
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_registry_independence = original
    assert _tables(conn) == []


def test_a_missing_klaw_bit_is_history_rewrite() -> None:
    original = live.check_registry_independence
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["klaw_required"]
        return result

    live.check_registry_independence = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_registry_independence = original
    assert _tables(conn) == []


def test_a_klaw_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    original = live.check_registry_independence
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["klaw_required"] = 0
        return result

    live.check_registry_independence = noisy
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_registry_independence = original
    assert _tables(conn) == []


def test_a_required_klaw_is_history_rewrite() -> None:
    original = live.check_registry_independence
    conn = _private()

    def required(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["klaw_required"] = True
        return result

    live.check_registry_independence = required
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_registry_independence = original
    assert _tables(conn) == []


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_registry_independence
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_registry_independence = noisy
    try:
        created = _store(conn)
    finally:
        live.check_registry_independence = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_registry_independence
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_registry_independence = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_registry_independence = original
    assert _tables(conn) == []


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_registry_independence (
            kind, node_standalone, registry_standalone,
            klaw_required, readable
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_a_different_node_standalone_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("registry_independence", 0, 1, 0, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_registry_standalone_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("registry_independence", 1, 0, 0, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_klaw_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("registry_independence", 1, 1, 1, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("registry_independence", 1, 1, 0, 0)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_leaked_deferred_name_stays_off_the_row() -> None:
    original = live.check_registry_independence
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["deferred"] = "key_recovery"
        result["secret"] = "registry-independence-secret"
        return result

    live.check_registry_independence = leaked
    try:
        created = _store(conn)
    finally:
        live.check_registry_independence = original
    assert created["kind"] == "registry_independence"
    assert created["node_standalone"] is True
    assert created["registry_standalone"] is True
    assert created["klaw_required"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [ACCEPTED]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_registry_independence SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_registry_independence")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ACCEPTED]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_registry_independence(  # type: ignore[misc]
            conn,
            True,
            True,
            False,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
