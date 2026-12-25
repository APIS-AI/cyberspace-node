"""A local key-storage claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_local_key_storage as live  # noqa: E402
import sprawl_local_key_storage as storage_check  # noqa: E402


COLUMNS = [
    "mode",
    "encrypted",
    "file_written",
    "prefers_encrypted",
    "readable",
]

MODE_400 = (0o400, 0, 0, 1, 1)
MODE_600 = (0o600, 0, 0, 1, 1)
MODE_600_ENC = (0o600, 1, 0, 1, 1)

_FIELDS = {
    "location": "local",
    "mode": 0o600,
    "filename": "file-storage-secret.key",
    "encrypted": False,
    "unlinked_wallet_deletes_file": False,
    "registry_can_restore": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-local-key-storage-")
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
    return live.store_local_key_storage(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT mode, encrypted, file_written, prefers_encrypted, readable
            FROM live_local_key_storage
            ORDER BY mode, encrypted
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


def _quiet(result: dict[str, object], mode: int, encrypted: bool) -> None:
    assert result == {
        "kind": "local_key_storage",
        "readable": True,
        "stored": False,
        "file_written": False,
        "prefers_encrypted": True,
        "encrypted": encrypted,
        "mode": mode,
    }
    assert "filename" not in result
    assert "location" not in result
    rendered = repr(result)
    assert "file-storage-secret" not in rendered
    assert "file-storage-again" not in rendered
    assert "file-storage-encrypted" not in rendered
    assert "file-storage-mode" not in rendered
    assert "file-storage-remote" not in rendered
    assert "cloud-storage-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "file-storage-secret" not in dumped
    assert "file-storage-again" not in dumped
    assert "file-storage-encrypted" not in dumped
    assert "file-storage-mode" not in dumped
    assert "file-storage-remote" not in dumped
    assert "cloud-storage-secret" not in dumped
    assert "key.txt" not in dumped
    assert "filename" not in dumped
    assert "location" not in dumped
    assert "lamport" not in dumped
    assert "balance" not in dumped
    assert "live_key_rotation" not in dumped
    assert "participant_positions" not in dumped


def test_a_mode_records_the_claim_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created, 0o600, False)
    assert _tables(conn) == ["live_local_key_storage"]
    names = [
        row[1] for row in conn.execute("PRAGMA table_info(live_local_key_storage)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "filename" not in lowered
        assert "location" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert "private" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, filename="file-storage-again.key")
    _quiet(again, 0o600, False)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    encrypted = _store(
        conn,
        encrypted=True,
        filename="file-storage-encrypted.key",
    )
    _quiet(encrypted, 0o600, True)
    before = _dump(conn)
    changes = conn.total_changes
    again_encrypted = _store(
        conn,
        encrypted=True,
        filename="file-storage-again.key",
    )
    _quiet(again_encrypted, 0o600, True)
    other = _store(conn, mode=0o400, filename="file-storage-mode.key")
    _quiet(other, 0o400, False)
    again_other = _store(conn, mode=0o400, filename="file-storage-secret.key")
    _quiet(again_other, 0o400, False)
    again_first = _store(conn, filename="file-storage-mode.key")
    _quiet(again_first, 0o600, False)
    assert conn.total_changes == changes + 1
    _refuses(conn, "not_local", location="cloud-storage-secret")
    _refuses(conn, "not_local", location="Local")
    _refuses(conn, "not_local", location="")
    _refuses(conn, "not_local", location=None)
    _refuses(conn, "bad_mode", mode=True)
    _refuses(conn, "bad_mode", mode=False)
    _refuses(conn, "bad_mode", mode=-1)
    _refuses(conn, "bad_mode", mode=0o1000)
    _refuses(conn, "bad_mode", mode=1.5)
    _refuses(conn, "bad_mode", mode="600")
    _refuses(conn, "bad_mode", mode=None)
    _refuses(conn, "world_readable", mode=0o644)
    _refuses(conn, "world_readable", mode=0o666)
    _refuses(conn, "group_readable", mode=0o640)
    _refuses(conn, "bad_filename", filename="")
    _refuses(conn, "bad_filename", filename=None)
    _refuses(conn, "bad_filename", filename=1)
    _refuses(conn, "key_txt", filename="key.txt")
    _refuses(conn, "deleted_on_unlink", unlinked_wallet_deletes_file=True)
    _refuses(conn, "registry_restore", registry_can_restore=True)
    _refuses(conn, "bad_encrypted", encrypted=None)
    _refuses(conn, "bad_encrypted", encrypted=1)
    _refuses(conn, "bad_encrypted", encrypted="yes")
    _refuses(conn, "bad_encrypted", encrypted=0)
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=1)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "dishonest_claim", holds_sol=0)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert conn.total_changes == changes + 1
    assert _rows(conn) == [MODE_400, MODE_600, MODE_600_ENC]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_local_key_storage" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("not_local", {"location": "cloud-storage-secret"}),
        ("not_local", {"location": "Local"}),
        ("not_local", {"location": ""}),
        ("not_local", {"location": None}),
        ("bad_mode", {"mode": True}),
        ("bad_mode", {"mode": False}),
        ("bad_mode", {"mode": -1}),
        ("bad_mode", {"mode": 0o1000}),
        ("bad_mode", {"mode": 1.5}),
        ("bad_mode", {"mode": "600"}),
        ("bad_mode", {"mode": None}),
        ("world_readable", {"mode": 0o644}),
        ("world_readable", {"mode": 0o666}),
        ("group_readable", {"mode": 0o640}),
        ("bad_filename", {"filename": ""}),
        ("bad_filename", {"filename": None}),
        ("bad_filename", {"filename": 1}),
        ("key_txt", {"filename": "key.txt"}),
        ("deleted_on_unlink", {"unlinked_wallet_deletes_file": True}),
        ("registry_restore", {"registry_can_restore": True}),
        ("bad_encrypted", {"encrypted": None}),
        ("bad_encrypted", {"encrypted": 1}),
        ("bad_encrypted", {"encrypted": "yes"}),
        ("bad_encrypted", {"encrypted": 0}),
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
    _refuses(conn, "not_local", location="cloud-storage-secret")
    _refuses(conn, "key_txt", filename="key.txt")
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_local_key_storage"
    ).fetchone()[0]
    assert count == 0
    assert "file-storage-secret" not in before


def test_a_result_that_is_not_storage_writes_nothing() -> None:
    original = live.check_local_key_storage
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "storage"
        return result

    live.check_local_key_storage = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_local_key_storage = original
    assert created["kind"] == "storage"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_local_key_storage
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_local_key_storage = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_local_key_storage = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_local_key_storage
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_local_key_storage = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_local_key_storage = original
    assert _tables(conn) == []


def test_a_missing_mode_is_history_rewrite() -> None:
    original = live.check_local_key_storage
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["mode"]
        return result

    live.check_local_key_storage = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_local_key_storage = original
    assert _tables(conn) == []


def test_a_mode_that_is_not_an_integer_is_history_rewrite() -> None:
    original = live.check_local_key_storage
    conn = _private()

    def boolean(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["mode"] = True
        return result

    def text(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["mode"] = "384"
        return result

    live.check_local_key_storage = boolean
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_local_key_storage = original
    live.check_local_key_storage = text
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_local_key_storage = original
    assert _tables(conn) == []


def test_a_written_bit_that_is_not_false_is_history_rewrite() -> None:
    original = live.check_local_key_storage
    conn = _private()

    def written(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["file_written"] = True
        return result

    live.check_local_key_storage = written
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_local_key_storage = original
    assert _tables(conn) == []


def test_a_preferred_bit_that_is_not_true_is_history_rewrite() -> None:
    original = live.check_local_key_storage
    conn = _private()

    def plain(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["prefers_encrypted"] = False
        return result

    live.check_local_key_storage = plain
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_local_key_storage = original
    assert _tables(conn) == []


def test_a_missing_written_bit_writes_nothing() -> None:
    original = live.check_local_key_storage
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["file_written"]
        return result

    live.check_local_key_storage = missing
    try:
        created = _store(conn)
    finally:
        live.check_local_key_storage = original
    assert "file_written" not in created
    assert _tables(conn) == []


def test_a_missing_preferred_bit_writes_nothing() -> None:
    original = live.check_local_key_storage
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["prefers_encrypted"]
        return result

    live.check_local_key_storage = missing
    try:
        created = _store(conn)
    finally:
        live.check_local_key_storage = original
    assert "prefers_encrypted" not in created
    assert _tables(conn) == []


def test_a_missing_encrypted_bit_writes_nothing() -> None:
    original = live.check_local_key_storage
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["encrypted"]
        return result

    live.check_local_key_storage = missing
    try:
        created = _store(conn)
    finally:
        live.check_local_key_storage = original
    assert "encrypted" not in created
    assert _tables(conn) == []


def test_an_encrypted_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_local_key_storage
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["encrypted"] = "yes"
        return result

    live.check_local_key_storage = noisy
    try:
        created = _store(conn)
    finally:
        live.check_local_key_storage = original
    assert created["encrypted"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_local_key_storage
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_local_key_storage = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_local_key_storage = original
    assert _tables(conn) == []


def test_a_different_written_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_local_key_storage (
            mode, encrypted, file_written, prefers_encrypted, readable
        ) VALUES (?, 0, 1, 1, 1)
        """,
        (0o600,),
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [(0o600, 0, 1, 1, 1)]


def test_a_different_preferred_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_local_key_storage (
            mode, encrypted, file_written, prefers_encrypted, readable
        ) VALUES (?, 1, 0, 0, 1)
        """,
        (0o600,),
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", encrypted=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [(0o600, 1, 0, 0, 1)]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_local_key_storage (
            mode, encrypted, file_written, prefers_encrypted, readable
        ) VALUES (?, 0, 0, 1, 0)
        """,
        (0o400,),
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", mode=0o400)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [(0o400, 0, 0, 1, 0)]


def test_a_leaked_filename_stays_off_the_row() -> None:
    original = live.check_local_key_storage
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["filename"] = "file-storage-secret.key"
        result["location"] = "file-storage-remote"
        return result

    live.check_local_key_storage = leaked
    try:
        created = _store(conn, mode=0o400, filename="file-storage-mode.key")
    finally:
        live.check_local_key_storage = original
    assert created["kind"] == "local_key_storage"
    assert created["filename"] == "file-storage-secret.key"
    assert created["location"] == "file-storage-remote"
    assert created["mode"] == 0o400
    assert created["encrypted"] is False
    assert created["file_written"] is False
    assert created["prefers_encrypted"] is True
    assert _rows(conn) == [MODE_400]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_local_key_storage SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_local_key_storage")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [MODE_600]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_local_key_storage(conn, "local")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
