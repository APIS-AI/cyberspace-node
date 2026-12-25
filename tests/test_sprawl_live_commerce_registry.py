"""A commerce-registry claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_commerce_registry as live  # noqa: E402
import sprawl_commerce_registry as commerce_check  # noqa: E402


COLUMNS = [
    "kind",
    "payment_path",
    "commerce_is_balance",
    "readable",
]

CLAIM = ("commerce_registry", 0, 0, 1)

_FIELDS = {
    "records_accounts": False,
    "records_balances": False,
    "records_transfers": False,
    "records_escrow": False,
    "payment_path": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-commerce-registry-")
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
    return live.store_commerce_registry(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, payment_path, commerce_is_balance, readable
            FROM live_commerce_registry
            ORDER BY kind
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except commerce_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result == {
        "kind": "commerce_registry",
        "readable": True,
        "stored": False,
        "payment_path": False,
        "commerce_is_balance": False,
    }
    assert "records_accounts" not in result
    assert "records_balances" not in result
    assert "records_transfers" not in result
    assert "records_escrow" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "account-commerce-secret" not in rendered
    assert "balance-commerce-secret" not in rendered
    assert "transfer-commerce-secret" not in rendered
    assert "escrow-commerce-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "account-commerce-secret" not in dumped
    assert "balance-commerce-secret" not in dumped
    assert "transfer-commerce-secret" not in dumped
    assert "escrow-commerce-secret" not in dumped
    assert "records_accounts" not in dumped
    assert "records_balances" not in dumped
    assert "records_transfers" not in dumped
    assert "records_escrow" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "lamport" not in dumped
    assert "live_object_registry" not in dumped
    assert "participant_positions" not in dumped


def test_a_claim_records_the_policy_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_commerce_registry"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_commerce_registry)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "account" not in lowered
        assert "transfer" not in lowered
        assert "escrow" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "signature" not in lowered
        assert lowered != "balance"
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        records_accounts=False,
        records_balances=False,
        records_transfers=False,
        records_escrow=False,
        payment_path=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "retired_ledger", records_accounts=True)
    _refuses(conn, "retired_ledger", records_balances=True)
    _refuses(conn, "retired_ledger", records_transfers=True)
    _refuses(conn, "retired_ledger", records_escrow=True)
    _refuses(conn, "retired_ledger", payment_path=True)
    _refuses(conn, "dishonest_claim", records_accounts=1)
    _refuses(conn, "dishonest_claim", records_balances=None)
    _refuses(conn, "dishonest_claim", records_transfers=0)
    _refuses(conn, "dishonest_claim", records_escrow="yes")
    _refuses(conn, "dishonest_claim", payment_path=None)
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [CLAIM]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_commerce_registry" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("retired_ledger", {"records_accounts": True}),
        ("retired_ledger", {"records_balances": True}),
        ("retired_ledger", {"records_transfers": True}),
        ("retired_ledger", {"records_escrow": True}),
        ("retired_ledger", {"payment_path": True}),
        ("dishonest_claim", {"records_accounts": 1}),
        ("dishonest_claim", {"records_balances": None}),
        ("dishonest_claim", {"records_transfers": 0}),
        ("dishonest_claim", {"records_escrow": "yes"}),
        ("dishonest_claim", {"payment_path": None}),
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
    _refuses(conn, "retired_ledger", records_accounts=True)
    _refuses(conn, "retired_ledger", payment_path=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_commerce_registry"
    ).fetchone()[0]
    assert count == 0
    assert "account-commerce-secret" not in before
    assert "commerce_accounts" not in before


def test_a_result_that_is_not_the_commerce_writes_nothing() -> None:
    original = live.check_commerce_registry
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "commerce"
        return result

    live.check_commerce_registry = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_commerce_registry = original
    assert created["kind"] == "commerce"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_commerce_registry
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_commerce_registry = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_commerce_registry = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_commerce_registry
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_commerce_registry = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_commerce_registry = original
    assert _tables(conn) == []


def test_a_missing_payment_path_bit_writes_nothing() -> None:
    original = live.check_commerce_registry
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["payment_path"]
        return result

    live.check_commerce_registry = missing
    try:
        created = _store(conn)
    finally:
        live.check_commerce_registry = original
    assert "payment_path" not in created
    assert _tables(conn) == []


def test_a_payment_path_bit_that_is_not_false_is_history_rewrite() -> None:
    original = live.check_commerce_registry
    conn = _private()

    def paying(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["payment_path"] = True
        return result

    live.check_commerce_registry = paying
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_commerce_registry = original
    assert _tables(conn) == []


def test_a_payment_path_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_commerce_registry
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["payment_path"] = "yes"
        return result

    live.check_commerce_registry = noisy
    try:
        created = _store(conn)
    finally:
        live.check_commerce_registry = original
    assert created["payment_path"] == "yes"
    assert _tables(conn) == []


def test_a_missing_commerce_is_balance_bit_writes_nothing() -> None:
    original = live.check_commerce_registry
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["commerce_is_balance"]
        return result

    live.check_commerce_registry = missing
    try:
        created = _store(conn)
    finally:
        live.check_commerce_registry = original
    assert "commerce_is_balance" not in created
    assert _tables(conn) == []


def test_a_commerce_is_balance_bit_that_is_not_false_is_history_rewrite() -> None:
    original = live.check_commerce_registry
    conn = _private()

    def balance(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["commerce_is_balance"] = True
        return result

    live.check_commerce_registry = balance
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_commerce_registry = original
    assert _tables(conn) == []


def test_a_commerce_is_balance_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_commerce_registry
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["commerce_is_balance"] = "yes"
        return result

    live.check_commerce_registry = noisy
    try:
        created = _store(conn)
    finally:
        live.check_commerce_registry = original
    assert created["commerce_is_balance"] == "yes"
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_commerce_registry
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_commerce_registry = missing
    try:
        created = _store(conn)
    finally:
        live.check_commerce_registry = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_commerce_registry
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_commerce_registry = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_commerce_registry = original
    assert _tables(conn) == []


def test_a_different_payment_path_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_commerce_registry (
            kind, payment_path, commerce_is_balance, readable
        ) VALUES ('commerce_registry', 1, 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("commerce_registry", 1, 0, 1)]


def test_a_different_commerce_is_balance_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_commerce_registry (
            kind, payment_path, commerce_is_balance, readable
        ) VALUES ('commerce_registry', 0, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("commerce_registry", 0, 1, 1)]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_commerce_registry (
            kind, payment_path, commerce_is_balance, readable
        ) VALUES ('commerce_registry', 0, 0, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("commerce_registry", 0, 0, 0)]


def test_a_leaked_record_stays_off_the_row() -> None:
    original = live.check_commerce_registry
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["account_id"] = "account-commerce-secret"
        result["balance"] = "balance-commerce-secret"
        result["transfer_id"] = "transfer-commerce-secret"
        result["escrow_id"] = "escrow-commerce-secret"
        result["records_accounts"] = True
        return result

    live.check_commerce_registry = leaked
    try:
        created = _store(conn)
    finally:
        live.check_commerce_registry = original
    assert created["kind"] == "commerce_registry"
    assert created["payment_path"] is False
    assert created["commerce_is_balance"] is False
    assert created["readable"] is True
    assert _rows(conn) == [CLAIM]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_commerce_registry SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_commerce_registry")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [CLAIM]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_commerce_registry(conn, True)  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
