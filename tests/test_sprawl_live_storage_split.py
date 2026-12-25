"""A storage-split claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_storage_split as live  # noqa: E402
import sprawl_storage_split as split_check  # noqa: E402


COLUMNS = [
    "kind",
    "filesystem_kind",
    "separate",
    "sol_writes_commerce",
    "readable",
]

LOGS = ("storage_split", "logs", 1, 0, 1)
ARCHIVED = ("storage_split", "archived_transcript", 1, 0, 1)
ARTIFACT = ("storage_split", "artifact_file", 1, 0, 1)
PAYLOAD = ("storage_split", "payload_dir", 1, 0, 1)

_FIELDS = {
    "canonical_backend": "sqlite",
    "runtime_backend": "sqlite",
    "filesystem_kind": "logs",
    "same_database": False,
    "writes_commerce_for_sol": False,
    "stores_dm_body": False,
    "stores_private_key": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-storage-split-")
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
    return live.store_storage_split(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, filesystem_kind, separate, sol_writes_commerce,
                readable
            FROM live_storage_split
            ORDER BY filesystem_kind
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except split_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], filesystem_kind: str) -> None:
    assert result == {
        "kind": "storage_split",
        "readable": True,
        "stored": False,
        "separate": True,
        "sol_writes_commerce": False,
        "filesystem_kind": filesystem_kind,
    }
    assert "canonical_backend" not in result
    assert "runtime_backend" not in result
    assert "same_database" not in result
    assert "writes_commerce_for_sol" not in result
    assert "stores_dm_body" not in result
    assert "stores_private_key" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "postgres-backend-secret" not in rendered
    assert "runtime-backend-secret" not in rendered
    assert "dm-body-secret" not in rendered
    assert "private-key-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "postgres-backend-secret" not in dumped
    assert "runtime-backend-secret" not in dumped
    assert "dm-body-secret" not in dumped
    assert "private-key-secret" not in dumped
    assert "canonical_backend" not in dumped
    assert "runtime_backend" not in dumped
    assert "same_database" not in dumped
    assert "writes_commerce_for_sol" not in dumped
    assert "stores_dm_body" not in dumped
    assert "stores_private_key" not in dumped
    assert "registry_db" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "lamport" not in dumped
    assert "live_commerce_registry" not in dumped
    assert "participant_positions" not in dumped


def test_a_claim_records_the_split_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created, "logs")
    assert _tables(conn) == ["live_storage_split"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_storage_split)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "backend" not in lowered
        assert "database" not in lowered
        assert "private" not in lowered
        assert "canonical" not in lowered
        assert "runtime" not in lowered
        assert "path" not in lowered
        assert "key" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        if lowered != "sol_writes_commerce":
            assert "sol" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        canonical_backend="sqlite",
        runtime_backend="sqlite",
        filesystem_kind="logs",
    )
    _quiet(again, "logs")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    archived = _store(conn, filesystem_kind="archived_transcript")
    _quiet(archived, "archived_transcript")
    artifact = _store(conn, filesystem_kind="artifact_file")
    _quiet(artifact, "artifact_file")
    payload = _store(conn, filesystem_kind="payload_dir")
    _quiet(payload, "payload_dir")
    before = _dump(conn)
    changes = conn.total_changes
    for filesystem_kind in (
        "logs",
        "archived_transcript",
        "artifact_file",
        "payload_dir",
    ):
        repeated = _store(conn, filesystem_kind=filesystem_kind)
        _quiet(repeated, filesystem_kind)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "bad_backend", canonical_backend="postgres-backend-secret")
    _refuses(conn, "bad_backend", runtime_backend="runtime-backend-secret")
    _refuses(conn, "shared_database", same_database=True)
    _refuses(conn, "bad_filesystem", filesystem_kind="registry_db")
    _refuses(conn, "bad_filesystem", filesystem_kind="")
    _refuses(conn, "bad_filesystem", filesystem_kind=None)
    _refuses(conn, "retired_ledger", writes_commerce_for_sol=True)
    _refuses(conn, "dm_body", stores_dm_body=True)
    _refuses(conn, "private_key", stores_private_key=True)
    _refuses(conn, "dishonest_claim", same_database=None)
    _refuses(conn, "dishonest_claim", writes_commerce_for_sol=0)
    _refuses(conn, "dishonest_claim", stores_dm_body="yes")
    _refuses(conn, "dishonest_claim", stores_private_key=1)
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ARCHIVED, ARTIFACT, LOGS, PAYLOAD]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_storage_split" in dumped
    assert "logs" in dumped
    assert "archived_transcript" in dumped
    assert "artifact_file" in dumped
    assert "payload_dir" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("bad_backend", {"canonical_backend": "postgres-backend-secret"}),
        ("bad_backend", {"runtime_backend": "runtime-backend-secret"}),
        ("shared_database", {"same_database": True}),
        ("bad_filesystem", {"filesystem_kind": "registry_db"}),
        ("bad_filesystem", {"filesystem_kind": ""}),
        ("bad_filesystem", {"filesystem_kind": None}),
        ("retired_ledger", {"writes_commerce_for_sol": True}),
        ("dm_body", {"stores_dm_body": True}),
        ("private_key", {"stores_private_key": True}),
        ("dishonest_claim", {"same_database": None}),
        ("dishonest_claim", {"writes_commerce_for_sol": 0}),
        ("dishonest_claim", {"stores_dm_body": "yes"}),
        ("dishonest_claim", {"stores_private_key": 1}),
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
    _refuses(conn, "bad_backend", canonical_backend="postgres-backend-secret")
    _refuses(conn, "shared_database", same_database=True)
    _refuses(conn, "private_key", stores_private_key=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_storage_split"
    ).fetchone()[0]
    assert count == 0
    assert "postgres-backend-secret" not in before
    assert "private-key-secret" not in before


def test_a_result_that_is_not_the_split_writes_nothing() -> None:
    original = live.check_storage_split
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "storage"
        return result

    live.check_storage_split = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_storage_split = original
    assert created["kind"] == "storage"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_storage_split
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_storage_split = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_storage_split = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_storage_split
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_storage_split = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_storage_split = original
    assert _tables(conn) == []


def test_a_missing_filesystem_kind_is_history_rewrite() -> None:
    original = live.check_storage_split
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["filesystem_kind"]
        return result

    live.check_storage_split = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_storage_split = original
    assert _tables(conn) == []


def test_a_filesystem_kind_that_is_not_a_string_is_history_rewrite() -> None:
    original = live.check_storage_split
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["filesystem_kind"] = 1
        return result

    live.check_storage_split = noisy
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_storage_split = original
    assert _tables(conn) == []


def test_an_unknown_filesystem_kind_is_history_rewrite() -> None:
    original = live.check_storage_split
    conn = _private()

    def unknown(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["filesystem_kind"] = "registry_db"
        return result

    live.check_storage_split = unknown
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_storage_split = original
    assert _tables(conn) == []


def test_a_missing_separate_bit_writes_nothing() -> None:
    original = live.check_storage_split
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["separate"]
        return result

    live.check_storage_split = missing
    try:
        created = _store(conn)
    finally:
        live.check_storage_split = original
    assert "separate" not in created
    assert _tables(conn) == []


def test_a_separate_bit_that_is_not_true_is_history_rewrite() -> None:
    original = live.check_storage_split
    conn = _private()

    def shared(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["separate"] = False
        return result

    live.check_storage_split = shared
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_storage_split = original
    assert _tables(conn) == []


def test_a_separate_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_storage_split
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["separate"] = "yes"
        return result

    live.check_storage_split = noisy
    try:
        created = _store(conn)
    finally:
        live.check_storage_split = original
    assert created["separate"] == "yes"
    assert _tables(conn) == []


def test_a_missing_sol_writes_commerce_bit_writes_nothing() -> None:
    original = live.check_storage_split
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["sol_writes_commerce"]
        return result

    live.check_storage_split = missing
    try:
        created = _store(conn)
    finally:
        live.check_storage_split = original
    assert "sol_writes_commerce" not in created
    assert _tables(conn) == []


def test_a_sol_writes_commerce_bit_that_is_not_false_is_history_rewrite() -> None:
    original = live.check_storage_split
    conn = _private()

    def writing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["sol_writes_commerce"] = True
        return result

    live.check_storage_split = writing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_storage_split = original
    assert _tables(conn) == []


def test_a_sol_writes_commerce_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_storage_split
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["sol_writes_commerce"] = "yes"
        return result

    live.check_storage_split = noisy
    try:
        created = _store(conn)
    finally:
        live.check_storage_split = original
    assert created["sol_writes_commerce"] == "yes"
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_storage_split
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_storage_split = missing
    try:
        created = _store(conn)
    finally:
        live.check_storage_split = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_storage_split
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_storage_split = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_storage_split = original
    assert _tables(conn) == []


def test_a_different_separate_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_storage_split (
            kind, filesystem_kind, separate, sol_writes_commerce, readable
        ) VALUES ('storage_split', 'logs', 0, 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("storage_split", "logs", 0, 0, 1)]
    created = _store(conn, filesystem_kind="payload_dir")
    _quiet(created, "payload_dir")
    assert _rows(conn) == [
        ("storage_split", "logs", 0, 0, 1),
        PAYLOAD,
    ]


def test_a_different_sol_writes_commerce_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_storage_split (
            kind, filesystem_kind, separate, sol_writes_commerce, readable
        ) VALUES ('storage_split', 'logs', 1, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("storage_split", "logs", 1, 1, 1)]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_storage_split (
            kind, filesystem_kind, separate, sol_writes_commerce, readable
        ) VALUES ('storage_split', 'logs', 1, 0, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("storage_split", "logs", 1, 0, 0)]


def test_a_leaked_record_stays_off_the_row() -> None:
    original = live.check_storage_split
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["canonical_backend"] = "postgres-backend-secret"
        result["runtime_backend"] = "runtime-backend-secret"
        result["dm_body"] = "dm-body-secret"
        result["private_key"] = "private-key-secret"
        result["same_database"] = True
        result["stores_private_key"] = True
        return result

    live.check_storage_split = leaked
    try:
        created = _store(conn)
    finally:
        live.check_storage_split = original
    assert created["kind"] == "storage_split"
    assert created["filesystem_kind"] == "logs"
    assert created["separate"] is True
    assert created["sol_writes_commerce"] is False
    assert created["readable"] is True
    assert _rows(conn) == [LOGS]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_storage_split SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_storage_split")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [LOGS]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_storage_split(  # type: ignore[misc]
            conn,
            "sqlite",
            "sqlite",
            "logs",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
