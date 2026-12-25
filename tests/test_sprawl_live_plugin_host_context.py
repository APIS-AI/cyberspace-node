"""A plugin-host-context claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_host_context as live  # noqa: E402
import sprawl_plugin_host_context as host_check  # noqa: E402


COLUMNS = [
    "kind",
    "plugin_id",
    "execution_mode",
    "trust_tier",
    "authority",
    "readable",
]

ROW = (
    "plugin_host_context",
    "room-bouncer",
    "executable",
    "local_dev",
    0,
    1,
)
MANIFEST = (
    "plugin_host_context",
    "room-bouncer",
    "manifest_only",
    "local_dev",
    0,
    1,
)
HOSTED = (
    "plugin_host_context",
    "room-bouncer",
    "executable",
    "self_hosted",
    0,
    1,
)
SHARED = (
    "plugin_host_context",
    "room-bouncer",
    "executable",
    "distributable",
    0,
    1,
)
OTHER = (
    "plugin_host_context",
    "door-greeter",
    "executable",
    "local_dev",
    0,
    1,
)

_TIERS = ("local_dev", "self_hosted", "distributable")


def _paths(plugin_id: str) -> tuple[str, str]:
    data_dir = (
        "/var/lib/host-dir-secret/plugins/installed/"
        f"{plugin_id}/data"
    )
    state_db = (
        "/var/lib/host-db-secret/plugins/installed/"
        f"{plugin_id}/data/state.sqlite"
    )
    return data_dir, state_db


def _input(**overrides: object) -> dict[str, object]:
    plugin_id = overrides.get("plugin_id", "room-bouncer")
    if not isinstance(plugin_id, str) or plugin_id == "":
        plugin_id = "room-bouncer"
    data_dir, state_db = _paths(plugin_id)
    fields: dict[str, object] = {
        "plugin_id": "room-bouncer",
        "plugin_version": "host-version-unstored",
        "execution_mode": "executable",
        "trust_tier": "local_dev",
        "sandbox_backend": "bubblewrap",
        "sandbox_status": "operational",
        "data_dir": data_dir,
        "state_db_path": state_db,
        "leaks_session": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-host-context-")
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
    return live.store_plugin_host_context(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, plugin_id, execution_mode, trust_tier, authority,
                   readable
            FROM live_plugin_host_context
            ORDER BY plugin_id, execution_mode, trust_tier
            """
        )
    ]


def _row(
    plugin_id: str = "room-bouncer",
    execution_mode: str = "executable",
    trust_tier: str = "local_dev",
) -> tuple[object, ...]:
    return (
        "plugin_host_context",
        plugin_id,
        execution_mode,
        trust_tier,
        0,
        1,
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except host_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    plugin_id: str = "room-bouncer",
    *,
    execution_mode: str = "executable",
    trust_tier: str = "local_dev",
) -> None:
    assert result == {
        "kind": "plugin_host_context",
        "readable": True,
        "stored": False,
        "authority": False,
        "plugin_id": plugin_id,
        "execution_mode": execution_mode,
        "trust_tier": trust_tier,
    }
    assert "plugin_version" not in result
    assert "sandbox_backend" not in result
    assert "sandbox_status" not in result
    assert "data_dir" not in result
    assert "state_db_path" not in result
    assert "leaks_session" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "session_id" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "host-version-unstored" not in rendered
    assert "host-version-other" not in rendered
    assert "host-dir-secret" not in rendered
    assert "host-db-secret" not in rendered
    assert "host-context-unstored" not in rendered
    assert "host-session-secret" not in rendered
    assert "state.sqlite" not in rendered
    assert "bubblewrap" not in rendered


def _stays_off(dumped: str) -> None:
    assert "host-version-unstored" not in dumped
    assert "host-version-other" not in dumped
    assert "host-dir-secret" not in dumped
    assert "host-db-secret" not in dumped
    assert "host-context-unstored" not in dumped
    assert "host-session-secret" not in dumped
    assert "state.sqlite" not in dumped
    assert "node.sqlite" not in dumped
    assert "bubblewrap" not in dumped
    assert "session_id" not in dumped
    assert "private_key" not in dumped
    assert "leaks_session" not in dumped
    assert "plugin_version" not in dumped
    assert "sandbox_backend" not in dumped
    assert "sandbox_status" not in dumped
    assert "data_dir" not in dumped
    assert "state_db_path" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_plugin", plugin_id="")
    _refuses(conn, "bad_plugin", plugin_id=None)
    _refuses(conn, "bad_plugin", plugin_id=1)
    _refuses(
        conn,
        "bad_plugin",
        plugin_id="",
        plugin_version="",
        execution_mode="nope",
        trust_tier="",
        sandbox_backend="",
        sandbox_status="",
        data_dir="",
        state_db_path="",
        leaks_session=True,
        holds_sol=True,
    )
    _refuses(conn, "bad_version", plugin_version="")
    _refuses(conn, "bad_version", plugin_version=None)
    _refuses(conn, "bad_version", plugin_version=1)
    _refuses(conn, "bad_dir", data_dir="")
    _refuses(conn, "bad_dir", data_dir=None)
    _refuses(conn, "bad_dir", data_dir=1)
    _refuses(conn, "bad_dir", data_dir="/var/lib/host-dir-secret/room-bouncer/data")
    _refuses(
        conn,
        "bad_dir",
        data_dir=(
            "/var/lib/host-dir-secret/plugins/installed/room-bouncer/cache"
        ),
    )
    _refuses(
        conn,
        "bad_dir",
        plugin_id="host-context-unstored",
        data_dir=(
            "/var/lib/host-dir-secret/plugins/installed/room-bouncer/data"
        ),
        state_db_path=(
            "/var/lib/host-db-secret/plugins/installed/"
            "room-bouncer/data/state.sqlite"
        ),
    )
    _refuses(conn, "bad_db", state_db_path="")
    _refuses(conn, "bad_db", state_db_path=None)
    _refuses(conn, "bad_db", state_db_path=1)
    _refuses(
        conn,
        "bad_db",
        state_db_path=(
            "/var/lib/host-db-secret/plugins/installed/"
            "room-bouncer/data/state.db"
        ),
    )
    _refuses(conn, "bad_mode", execution_mode="")
    _refuses(conn, "bad_mode", execution_mode=None)
    _refuses(conn, "bad_mode", execution_mode="subprocess_json_pipe")
    _refuses(conn, "bad_tier", trust_tier="")
    _refuses(conn, "bad_tier", trust_tier=None)
    _refuses(conn, "bad_tier", trust_tier="public")
    _refuses(conn, "bad_sandbox", sandbox_status="")
    _refuses(conn, "bad_sandbox", sandbox_status=None)
    _refuses(conn, "bad_sandbox", sandbox_status="available")
    _refuses(conn, "unavailable", sandbox_backend="none")
    _refuses(conn, "unavailable", sandbox_backend="bwrap")
    _refuses(conn, "unavailable", sandbox_status="unavailable")
    _refuses(
        conn,
        "unavailable",
        execution_mode="manifest_only",
        sandbox_backend="bubblewrap",
    )
    _refuses(
        conn,
        "core_dir",
        data_dir=(
            "/var/lib/host-dir-secret/core/plugins/installed/"
            "room-bouncer/data"
        ),
    )
    _refuses(conn, "core_db", state_db_path="/var/lib/node.sqlite")
    _refuses(
        conn,
        "core_db",
        state_db_path=(
            "/var/lib/node.sqlite/plugins/installed/room-bouncer/state.sqlite"
        ),
    )
    _refuses(conn, "session_leak", leaks_session=True)
    _refuses(
        conn,
        "session_leak",
        leaks_session=True,
        holds_sol=True,
        routes_sol=True,
    )
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", leaks_session=1)
    _refuses(conn, "dishonest_claim", leaks_session=None)
    _refuses(conn, "dishonest_claim", leaks_session="host-session-secret")
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance=None)
    _refuses(conn, "dishonest_claim", routes_sol=0)
    _refuses(conn, "dishonest_claim", leaks_session=1, holds_sol=True)


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_plugin_host_context"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_plugin_host_context)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert "sol" not in lowered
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
        leaks_session=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    other_version = _store(conn, plugin_version="host-version-other")
    _quiet(other_version)
    other_dir = _store(
        conn,
        data_dir="/var/lib/host-dir-secret/plugins/installed/room-bouncer/data/",
    )
    _quiet(other_dir)
    same_db = _store(conn, state_db_path=_paths("room-bouncer")[1])
    _quiet(same_db)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    manifest = _store(
        conn,
        execution_mode="manifest_only",
        sandbox_backend="none",
        sandbox_status="unavailable",
    )
    _quiet(manifest, execution_mode="manifest_only")
    manifest_again = _store(
        conn,
        execution_mode="manifest_only",
        sandbox_backend="none",
        sandbox_status="operational",
        plugin_version="host-version-other",
    )
    _quiet(manifest_again, execution_mode="manifest_only")
    for tier in ("self_hosted", "distributable"):
        seen = _store(conn, trust_tier=tier)
        _quiet(seen, trust_tier=tier)
        repeat = _store(conn, trust_tier=tier, plugin_version="host-version-other")
        _quiet(repeat, trust_tier=tier)
    other = _store(conn, plugin_id="door-greeter")
    _quiet(other, "door-greeter")
    other_again = _store(
        conn,
        plugin_id="door-greeter",
        plugin_version="host-version-other",
    )
    _quiet(other_again, "door-greeter")
    _refuse_all(conn)
    assert _rows(conn) == [OTHER, SHARED, ROW, HOSTED, MANIFEST]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_plugin_host_context" in dumped
    assert "plugin_host_context" in dumped
    assert "room-bouncer" in dumped
    assert "door-greeter" in dumped
    assert "executable" in dumped
    assert "manifest_only" in dumped
    assert "local_dev" in dumped
    assert "self_hosted" in dumped
    assert "distributable" in dumped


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
    _refuses(conn, "bad_version", plugin_version="")
    _refuses(conn, "bad_mode", execution_mode="subprocess_json_pipe")
    _refuses(conn, "bad_tier", trust_tier="public")
    _refuses(conn, "bad_sandbox", sandbox_status="available")
    _refuses(conn, "unavailable", sandbox_backend="none")
    _refuses(
        conn,
        "bad_dir",
        plugin_id="host-context-unstored",
        data_dir=(
            "/var/lib/host-dir-secret/plugins/installed/room-bouncer/data"
        ),
        state_db_path=(
            "/var/lib/host-db-secret/plugins/installed/"
            "room-bouncer/data/state.sqlite"
        ),
    )
    _refuses(
        conn,
        "core_dir",
        data_dir=(
            "/var/lib/host-dir-secret/core/plugins/installed/room-bouncer/data"
        ),
    )
    _refuses(conn, "bad_db", state_db_path="state.db")
    _refuses(conn, "core_db", state_db_path="/var/lib/node.sqlite")
    _refuses(conn, "session_leak", leaks_session=True)
    _refuses(conn, "dishonest_claim", leaks_session="host-session-secret")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_plugin_host_context"
    ).fetchone()[0]
    assert count == 0
    assert "host-version-unstored" not in before
    assert "host-dir-secret" not in before
    assert "host-db-secret" not in before
    assert "room-bouncer" not in before
    assert "executable" not in before


def test_a_result_that_is_not_host_context_writes_nothing() -> None:
    original = live.check_plugin_host_context
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "host_context"
        return result

    live.check_plugin_host_context = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_plugin_host_context = original
    assert created["kind"] == "host_context"
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_plugin_host_context
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_plugin_host_context = missing
    try:
        created = _store(conn)
    finally:
        live.check_plugin_host_context = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_plugin_host_context
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_plugin_host_context = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_host_context = original
    assert created["kind"] == 1
    assert _tables(conn) == []

def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_plugin_host_context

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_plugin_host_context = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_plugin_host_context = original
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


def test_a_missing_mode_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["execution_mode"]

    _swap(conn, missing)


def test_a_mode_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("executable",)):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["execution_mode"] = value

        _swap(conn, noisy)


def test_a_mode_outside_the_pair_is_history_rewrite() -> None:
    conn = _private()

    def outside(result: dict[str, object]) -> None:
        result["execution_mode"] = "subprocess_json_pipe"

    _swap(conn, outside)


def test_a_missing_tier_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["trust_tier"]

    _swap(conn, missing)


def test_a_tier_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("local_dev",)):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["trust_tier"] = value

        _swap(conn, noisy)


def test_a_tier_outside_the_three_is_history_rewrite() -> None:
    conn = _private()

    def outside(result: dict[str, object]) -> None:
        result["trust_tier"] = "public"

    _swap(conn, outside)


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


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_plugin_host_context
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_plugin_host_context = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_host_context = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_plugin_host_context
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_plugin_host_context = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_host_context = original
    assert created["readable"] == "yes"
    assert _tables(conn) == []


def test_a_version_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def shown(result: dict[str, object]) -> None:
        result["plugin_version"] = "host-version-unstored"

    _swap(conn, shown)


def test_a_sandbox_on_the_result_is_history_rewrite() -> None:
    leaked = (
        ("sandbox_backend", "bubblewrap"),
        ("sandbox_status", "operational"),
        ("data_dir", "/var/lib/host-dir-secret/plugins/installed/room-bouncer/data"),
        (
            "state_db_path",
            "/var/lib/host-db-secret/plugins/installed/room-bouncer/data/state.sqlite",
        ),
        ("leaks_session", True),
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
        INSERT INTO live_plugin_host_context (
            kind, plugin_id, execution_mode, trust_tier, authority, readable
        ) VALUES (?, ?, ?, ?, ?, ?)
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
        leaks_session=False,
        plugin_version="host-version-other",
        data_dir=(
            "/var/lib/host-dir-secret/plugins/installed/room-bouncer/data/"
        ),
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    assert "host-version-other" not in before
    assert "host-dir-secret" not in before
    assert "host-db-secret" not in before


def test_a_different_authority_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "plugin_host_context",
        "room-bouncer",
        "executable",
        "local_dev",
        1,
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
        "plugin_host_context",
        "room-bouncer",
        "executable",
        "local_dev",
        0,
        0,
    )
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_mode_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(
        conn,
        execution_mode="manifest_only",
        sandbox_backend="none",
        sandbox_status="unavailable",
    )
    _quiet(created, execution_mode="manifest_only")
    again = _store(
        conn,
        execution_mode="manifest_only",
        sandbox_backend="none",
        sandbox_status="operational",
    )
    _quiet(again, execution_mode="manifest_only")
    assert _rows(conn) == [ROW, MANIFEST]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "executable" in dumped
    assert "manifest_only" in dumped


def test_a_different_tier_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    for tier in ("self_hosted", "distributable"):
        created = _store(conn, trust_tier=tier)
        _quiet(created, trust_tier=tier)
    assert _rows(conn) == [SHARED, ROW, HOSTED]
    dumped = _dump(conn)
    _stays_off(dumped)
    for tier in _TIERS:
        assert tier in dumped


def test_a_different_plugin_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, plugin_id="door-greeter")
    _quiet(created, "door-greeter")
    again = _store(conn, plugin_id="door-greeter", plugin_version="host-version-other")
    _quiet(again, "door-greeter")
    assert _rows(conn) == [OTHER, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "door-greeter" in dumped
    assert "room-bouncer" in dumped


def test_a_returned_plugin_is_the_row() -> None:
    original = live.check_plugin_host_context
    conn = _private()
    pending = {"plugin_id": "door-greeter"}

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["plugin_id"] = pending["plugin_id"]
        return result

    live.check_plugin_host_context = marked
    try:
        seen = _store(conn)
        _quiet(seen, "door-greeter")
        pending["plugin_id"] = "room-bouncer"
        other = _store(conn, plugin_id="door-greeter")
        _quiet(other, "room-bouncer")
    finally:
        live.check_plugin_host_context = original
    assert _rows(conn) == [OTHER, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_mode_is_the_row() -> None:
    original = live.check_plugin_host_context
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["execution_mode"] = "manifest_only"
        return result

    live.check_plugin_host_context = marked
    try:
        seen = _store(conn)
        _quiet(seen, execution_mode="manifest_only")
    finally:
        live.check_plugin_host_context = original
    assert _rows(conn) == [MANIFEST]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "bubblewrap" not in dumped


def test_a_returned_tier_is_the_row() -> None:
    original = live.check_plugin_host_context
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["trust_tier"] = "distributable"
        return result

    live.check_plugin_host_context = marked
    try:
        seen = _store(conn)
        _quiet(seen, trust_tier="distributable")
    finally:
        live.check_plugin_host_context = original
    assert _rows(conn) == [SHARED]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_plugin_host_context
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "host-dir-secret"
        result["note"] = "host-version-unstored"
        result["plugin_version"] = False
        result["sandbox_backend"] = False
        result["sandbox_status"] = False
        result["data_dir"] = False
        result["state_db_path"] = False
        result["leaks_session"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_plugin_host_context = leaked
    try:
        created = _store(conn)
        other = _store(conn, plugin_id="door-greeter")
    finally:
        live.check_plugin_host_context = original
    assert created["kind"] == "plugin_host_context"
    assert created["plugin_id"] == "room-bouncer"
    assert created["execution_mode"] == "executable"
    assert created["trust_tier"] == "local_dev"
    assert created["authority"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["plugin_id"] == "door-greeter"
    assert other["stored"] is False
    assert _rows(conn) == [OTHER, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "plugin_host_context" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_host_context SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_host_context")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_plugin_host_context(  # type: ignore[misc]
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
        live.store_plugin_host_context(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
