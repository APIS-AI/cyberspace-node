"""A plugin-local-storage claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_local_storage as live  # noqa: E402
import sprawl_plugin_local_storage as storage_check  # noqa: E402


COLUMNS = [
    "kind",
    "plugin_id",
    "isolated",
    "authority",
    "data_env",
    "db_env",
    "readable",
]

ROW = (
    "plugin_local_storage",
    "room-bouncer",
    1,
    0,
    "SPRAWL_PLUGIN_DATA_DIR",
    "SPRAWL_PLUGIN_STATE_DB_PATH",
    1,
)
OTHER = (
    "plugin_local_storage",
    "door-greeter",
    1,
    0,
    "SPRAWL_PLUGIN_DATA_DIR",
    "SPRAWL_PLUGIN_STATE_DB_PATH",
    1,
)


def _dir(plugin_id: str, suffix: str = "") -> str:
    return (
        "/var/lib/storage-dir-secret/plugins/installed/"
        f"{plugin_id}/data{suffix}"
    )


def _input(**overrides: object) -> dict[str, object]:
    plugin_id = overrides.get("plugin_id", "room-bouncer")
    if not isinstance(plugin_id, str) or plugin_id == "":
        plugin_id = "room-bouncer"
    fields: dict[str, object] = {
        "plugin_id": "room-bouncer",
        "data_dir": _dir(plugin_id),
        "owns_schema": True,
        "core_table": False,
        "sibling_read": False,
        "canonical_history": False,
        "upgrade_specified": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-local-storage-")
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
    fields = _input(**overrides)
    return live.store_plugin_local_storage(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, plugin_id, isolated, authority, data_env, db_env,
                   readable
            FROM live_plugin_local_storage
            ORDER BY plugin_id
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


def _quiet(result: dict[str, object], plugin_id: str = "room-bouncer") -> None:
    assert result == {
        "kind": "plugin_local_storage",
        "readable": True,
        "stored": False,
        "isolated": True,
        "authority": False,
        "data_env": "SPRAWL_PLUGIN_DATA_DIR",
        "db_env": "SPRAWL_PLUGIN_STATE_DB_PATH",
        "plugin_id": plugin_id,
    }
    assert "data_dir" not in result
    assert "owns_schema" not in result
    assert "core_table" not in result
    assert "sibling_read" not in result
    assert "canonical_history" not in result
    assert "upgrade_specified" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "session_id" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "storage-dir-secret" not in rendered
    assert "storage-dir-other" not in rendered
    assert "storage-plugin-unstored" not in rendered
    assert "sibling-plugin" not in rendered
    assert "node.sqlite" not in rendered


def _stays_off(dumped: str) -> None:
    assert "storage-dir-secret" not in dumped
    assert "storage-dir-other" not in dumped
    assert "storage-plugin-unstored" not in dumped
    assert "sibling-plugin" not in dumped
    assert "node.sqlite" not in dumped
    assert "data_dir" not in dumped
    assert "owns_schema" not in dumped
    assert "core_table" not in dumped
    assert "sibling_read" not in dumped
    assert "canonical_history" not in dumped
    assert "upgrade_specified" not in dumped
    assert "session_id" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_plugin", plugin_id="")
    _refuses(conn, "bad_plugin", plugin_id=None)
    _refuses(conn, "bad_plugin", plugin_id=1)
    _refuses(conn, "bad_plugin", plugin_id="", data_dir=None)
    _refuses(conn, "bad_dir", data_dir=None)
    _refuses(conn, "bad_dir", data_dir="")
    _refuses(conn, "bad_dir", data_dir=1)
    _refuses(conn, "bad_dir", data_dir="/var/lib/storage-dir-secret/core/node.sqlite")
    _refuses(
        conn,
        "bad_dir",
        data_dir=(
            "/var/lib/storage-dir-secret/plugins/installed/room-bouncer/cache"
        ),
    )
    _refuses(
        conn,
        "bad_dir",
        data_dir=(
            "/var/lib/storage-dir-secret/plugins/installed/sibling-plugin/data"
        ),
    )
    _refuses(
        conn,
        "bad_dir",
        plugin_id="storage-plugin-unstored",
        data_dir=_dir("room-bouncer"),
    )
    _refuses(conn, "host_schema", owns_schema=False)
    _refuses(conn, "core_table", core_table=True)
    _refuses(conn, "sibling_storage", sibling_read=True)
    _refuses(conn, "canonical_history", canonical_history=True)
    _refuses(conn, "deferred", upgrade_specified=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", owns_schema=1)
    _refuses(conn, "dishonest_claim", owns_schema=None)
    _refuses(conn, "dishonest_claim", owns_schema="yes")
    _refuses(conn, "dishonest_claim", core_table=1)
    _refuses(conn, "dishonest_claim", core_table=None)
    _refuses(conn, "dishonest_claim", sibling_read=0)
    _refuses(conn, "dishonest_claim", sibling_read="yes")
    _refuses(conn, "dishonest_claim", canonical_history=1)
    _refuses(conn, "dishonest_claim", canonical_history=None)
    _refuses(conn, "dishonest_claim", upgrade_specified=0)
    _refuses(conn, "dishonest_claim", upgrade_specified="yes")
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol=None)
    _refuses(conn, "dishonest_claim", owns_schema=1, holds_sol=True)


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_plugin_local_storage"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_plugin_local_storage)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert lowered == "isolated" or "sol" not in lowered
        assert "key" not in lowered
        assert "version" not in lowered
        assert "sandbox" not in lowered
        assert "session" not in lowered
        assert "path" not in lowered
        assert "dir" not in lowered
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        owns_schema=True,
        core_table=False,
        sibling_read=False,
        canonical_history=False,
        upgrade_specified=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    slashed = _store(conn, data_dir=_dir("room-bouncer", "/"))
    _quiet(slashed)
    other_dir = _store(
        conn,
        data_dir=(
            "/opt/storage-dir-other/plugins/installed/room-bouncer/data"
        ),
    )
    _quiet(other_dir)
    nested = _store(conn, data_dir=_dir("room-bouncer", "/extra"))
    _quiet(nested)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    other = _store(conn, plugin_id="door-greeter")
    _quiet(other, "door-greeter")
    other_again = _store(
        conn,
        plugin_id="door-greeter",
        data_dir=_dir("door-greeter", "/"),
    )
    _quiet(other_again, "door-greeter")
    _refuse_all(conn)
    assert _rows(conn) == [OTHER, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_plugin_local_storage" in dumped
    assert "plugin_local_storage" in dumped
    assert "room-bouncer" in dumped
    assert "door-greeter" in dumped
    assert "SPRAWL_PLUGIN_DATA_DIR" in dumped
    assert "SPRAWL_PLUGIN_STATE_DB_PATH" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_plugin", plugin_id="")
    _refuses(conn, "bad_dir", data_dir="")
    _refuses(
        conn,
        "bad_dir",
        plugin_id="storage-plugin-unstored",
        data_dir=_dir("room-bouncer"),
    )
    _refuses(
        conn,
        "bad_dir",
        data_dir=(
            "/var/lib/storage-dir-secret/plugins/installed/sibling-plugin/data"
        ),
    )
    _refuses(conn, "host_schema", owns_schema=False)
    _refuses(conn, "core_table", core_table=True)
    _refuses(conn, "sibling_storage", sibling_read=True)
    _refuses(conn, "canonical_history", canonical_history=True)
    _refuses(conn, "deferred", upgrade_specified=True)
    _refuses(conn, "dishonest_claim", owns_schema="yes")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_plugin_local_storage"
    ).fetchone()[0]
    assert count == 0
    assert "storage-dir-secret" not in before


def test_a_result_that_is_not_local_storage_writes_nothing() -> None:
    original = live.check_plugin_local_storage
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "local_storage"
        return result

    live.check_plugin_local_storage = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_plugin_local_storage = original
    assert created["kind"] == "local_storage"
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_plugin_local_storage
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_plugin_local_storage = missing
    try:
        created = _store(conn)
    finally:
        live.check_plugin_local_storage = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_plugin_local_storage
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_plugin_local_storage = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_local_storage = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_plugin_local_storage

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_plugin_local_storage = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_plugin_local_storage = original
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    conn = _private()

    def unreadable(result: dict[str, object]) -> None:
        result["readable"] = False

    _swap(conn, unreadable)


def test_a_stored_result_is_history_rewrite() -> None:
    conn = _private()

    def stored(result: dict[str, object]) -> None:
        result["stored"] = True

    _swap(conn, stored)


def test_a_missing_plugin_id_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["plugin_id"]

    _swap(conn, missing)


def test_a_plugin_id_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("room-bouncer",)):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["plugin_id"] = value

        _swap(conn, noisy)


def test_an_empty_plugin_id_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["plugin_id"] = ""

    _swap(conn, empty)


def test_a_missing_isolated_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["isolated"]

    _swap(conn, missing)


def test_a_false_isolated_bit_is_history_rewrite() -> None:
    conn = _private()

    def open_storage(result: dict[str, object]) -> None:
        result["isolated"] = False

    _swap(conn, open_storage)


def test_an_isolated_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["isolated"] = value

        _swap(conn, noisy)


def test_a_missing_authority_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["authority"]

    _swap(conn, missing)


def test_a_true_authority_bit_is_history_rewrite() -> None:
    conn = _private()

    def granted(result: dict[str, object]) -> None:
        result["authority"] = True

    _swap(conn, granted)


def test_an_authority_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["authority"] = value

        _swap(conn, noisy)


def test_a_missing_data_env_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["data_env"]

    _swap(conn, missing)


def test_a_data_env_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["data_env"] = value

        _swap(conn, noisy)


def test_a_wrong_data_env_is_history_rewrite() -> None:
    conn = _private()

    def renamed(result: dict[str, object]) -> None:
        result["data_env"] = "storage-dir-secret"

    _swap(conn, renamed)


def test_a_missing_db_env_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["db_env"]

    _swap(conn, missing)


def test_a_db_env_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["db_env"] = value

        _swap(conn, noisy)


def test_a_wrong_db_env_is_history_rewrite() -> None:
    conn = _private()

    def renamed(result: dict[str, object]) -> None:
        result["db_env"] = "storage-dir-secret"

    _swap(conn, renamed)


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_plugin_local_storage
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 1
        return result

    live.check_plugin_local_storage = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_local_storage = original
    assert created["stored"] == 1
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_plugin_local_storage
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_plugin_local_storage = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_local_storage = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def test_a_directory_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def leaked(result: dict[str, object]) -> None:
        result["data_dir"] = _dir("room-bouncer")

    _swap(conn, leaked)


def test_schema_ownership_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def owned(result: dict[str, object]) -> None:
        result["owns_schema"] = True

    _swap(conn, owned)


def test_a_closed_flag_on_the_result_is_history_rewrite() -> None:
    leaked = (
        ("core_table", True),
        ("sibling_read", True),
        ("canonical_history", True),
        ("upgrade_specified", True),
    )
    for name, value in leaked:
        conn = _private()

        def shown(
            result: dict[str, object],
            flag: str = name,
            bit: object = value,
        ) -> None:
            result[flag] = bit

        _swap(conn, shown)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["data_dir"] = 0

    _swap(conn, noisy)


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["holds_sol"] = True

    _swap(conn, funded)


def test_a_written_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def written(result: dict[str, object]) -> None:
        result["writes_balance"] = True

    _swap(conn, written)


def test_a_routed_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def routed(result: dict[str, object]) -> None:
        result["routes_sol"] = True

    _swap(conn, routed)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_plugin_local_storage (
            kind, plugin_id, isolated, authority, data_env, db_env, readable
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, ROW)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        data_dir=_dir("room-bouncer", "/"),
        core_table=False,
        sibling_read=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    assert "storage-dir-secret" not in before


def test_a_different_isolated_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "plugin_local_storage",
        "room-bouncer",
        0,
        0,
        "SPRAWL_PLUGIN_DATA_DIR",
        "SPRAWL_PLUGIN_STATE_DB_PATH",
        1,
    )
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_authority_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "plugin_local_storage",
        "room-bouncer",
        1,
        1,
        "SPRAWL_PLUGIN_DATA_DIR",
        "SPRAWL_PLUGIN_STATE_DB_PATH",
        1,
    )
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_data_env_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "plugin_local_storage",
        "room-bouncer",
        1,
        0,
        "SPRAWL_OTHER_DATA",
        "SPRAWL_PLUGIN_STATE_DB_PATH",
        1,
    )
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_db_env_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "plugin_local_storage",
        "room-bouncer",
        1,
        0,
        "SPRAWL_PLUGIN_DATA_DIR",
        "SPRAWL_OTHER_DB",
        1,
    )
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "plugin_local_storage",
        "room-bouncer",
        1,
        0,
        "SPRAWL_PLUGIN_DATA_DIR",
        "SPRAWL_PLUGIN_STATE_DB_PATH",
        0,
    )
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_plugin_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    other = _store(conn, plugin_id="door-greeter")
    _quiet(other, "door-greeter")
    assert _rows(conn) == [OTHER, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_plugin_is_the_row() -> None:
    original = live.check_plugin_local_storage
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["plugin_id"] = "door-greeter"
        return result

    live.check_plugin_local_storage = marked
    try:
        seen = _store(conn)
        _quiet(seen, "door-greeter")
    finally:
        live.check_plugin_local_storage = original
    assert _rows(conn) == [OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_plugin_local_storage
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "storage-dir-secret"
        result["note"] = "storage-plugin-unstored"
        result["data_dir"] = False
        result["owns_schema"] = False
        result["core_table"] = False
        result["sibling_read"] = False
        result["canonical_history"] = False
        result["upgrade_specified"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_plugin_local_storage = leaked
    try:
        created = _store(conn)
        other = _store(conn, plugin_id="door-greeter")
    finally:
        live.check_plugin_local_storage = original
    assert created["kind"] == "plugin_local_storage"
    assert created["plugin_id"] == "room-bouncer"
    assert created["isolated"] is True
    assert created["authority"] is False
    assert created["data_env"] == "SPRAWL_PLUGIN_DATA_DIR"
    assert created["db_env"] == "SPRAWL_PLUGIN_STATE_DB_PATH"
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["plugin_id"] == "door-greeter"
    assert other["stored"] is False
    assert _rows(conn) == [OTHER, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "plugin_local_storage" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_local_storage SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_local_storage")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_plugin_local_storage(  # type: ignore[misc]
            conn,
            "room-bouncer",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_plugin_local_storage(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
