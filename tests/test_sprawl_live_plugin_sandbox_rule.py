"""A plugin-sandbox-rule claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_sandbox_rule as live  # noqa: E402
import sprawl_plugin_sandbox_rule as rule_check  # noqa: E402


COLUMNS = [
    "kind",
    "plugin_id",
    "sandboxed",
    "available",
    "backend",
    "readable",
]

ROW = ("plugin_sandbox_rule", "plugin-1", 1, 1, "bubblewrap", 1)
MANIFEST = ("plugin_sandbox_rule", "plugin-1", 0, 1, "none", 1)

_PLUGINS = ("plugin-2",)

_INPUT = {
    "plugin_id": "plugin-1",
    "execution_mode": "executable",
    "sandbox_ready": True,
    "modifies_core": False,
    "reads_sibling": False,
    "writes_outside": False,
    "side_channel": False,
    "runs_unsandboxed": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-sandbox-rule-")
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
    fields = dict(_INPUT)
    fields.update(overrides)
    return live.store_plugin_sandbox_rule(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, plugin_id, sandboxed, available, backend, readable
            FROM live_plugin_sandbox_rule
            ORDER BY plugin_id, sandboxed
            """
        )
    ]


def _row(plugin_id: str, sandboxed: bool = True) -> tuple[object, ...]:
    return (
        "plugin_sandbox_rule",
        plugin_id,
        1 if sandboxed else 0,
        1,
        "bubblewrap" if sandboxed else "none",
        1,
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except rule_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    plugin_id: str = "plugin-1",
    *,
    sandboxed: bool = True,
) -> None:
    assert result == {
        "kind": "plugin_sandbox_rule",
        "readable": True,
        "stored": False,
        "available": True,
        "sandboxed": sandboxed,
        "backend": "bubblewrap" if sandboxed else "none",
        "plugin_id": plugin_id,
    }
    assert "execution_mode" not in result
    assert "sandbox_ready" not in result
    assert "modifies_core" not in result
    assert "reads_sibling" not in result
    assert "writes_outside" not in result
    assert "side_channel" not in result
    assert "runs_unsandboxed" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "sandbox-rule-secret" not in rendered
    assert "mode-unstored" not in rendered
    assert "host_python" not in rendered


def _stays_off(dumped: str) -> None:
    assert "sandbox-rule-secret" not in dumped
    assert "mode-unstored" not in dumped
    assert "execution_mode" not in dumped
    assert "sandbox_ready" not in dumped
    assert "modifies_core" not in dumped
    assert "reads_sibling" not in dumped
    assert "writes_outside" not in dumped
    assert "side_channel" not in dumped
    assert "runs_unsandboxed" not in dumped
    assert "host_python" not in dumped
    assert "core_code" not in dumped
    assert "sibling_storage" not in dumped
    assert "outside_dir" not in dumped
    assert "unsandboxed" not in dumped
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
        execution_mode="nope",
        sandbox_ready=1,
        runs_unsandboxed=True,
    )
    _refuses(conn, "bad_mode", execution_mode="")
    _refuses(conn, "bad_mode", execution_mode="host_python")
    _refuses(conn, "bad_mode", execution_mode="debug")
    _refuses(conn, "bad_mode", execution_mode=None)
    _refuses(conn, "bad_mode", execution_mode="Executable")
    _refuses(conn, "bad_mode", execution_mode="mode-unstored")
    _refuses(conn, "bad_mode", execution_mode="debug", sandbox_ready="yes")
    _refuses(conn, "dishonest_claim", sandbox_ready=1)
    _refuses(conn, "dishonest_claim", sandbox_ready=0)
    _refuses(conn, "dishonest_claim", sandbox_ready=None)
    _refuses(conn, "dishonest_claim", sandbox_ready="yes")
    _refuses(conn, "dishonest_claim", sandbox_ready=1, runs_unsandboxed=True)
    _refuses(conn, "unsandboxed", runs_unsandboxed=True)
    _refuses(
        conn,
        "unsandboxed",
        execution_mode="manifest_only",
        sandbox_ready=False,
        runs_unsandboxed=True,
    )
    _refuses(conn, "unsandboxed", sandbox_ready=False, runs_unsandboxed=True)
    _refuses(conn, "unavailable", sandbox_ready=False)
    _refuses(conn, "unavailable", sandbox_ready=False, modifies_core=True)
    _refuses(conn, "core_code", modifies_core=True)
    _refuses(conn, "sibling_storage", reads_sibling=True)
    _refuses(conn, "outside_dir", writes_outside=True)
    _refuses(conn, "side_channel", side_channel=True)
    _refuses(conn, "dishonest_claim", runs_unsandboxed=1)
    _refuses(conn, "dishonest_claim", sandbox_ready=False, runs_unsandboxed=1)
    _refuses(conn, "dishonest_claim", modifies_core=1)
    _refuses(conn, "dishonest_claim", reads_sibling=0)
    _refuses(conn, "dishonest_claim", writes_outside=None)
    _refuses(conn, "dishonest_claim", side_channel="yes")
    _refuses(conn, "dishonest_claim", modifies_core="sandbox-rule-secret")
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol=None)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_plugin_sandbox_rule"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_plugin_sandbox_rule)")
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
        assert "mode" not in lowered
        assert "ready" not in lowered
        assert "core" not in lowered
        assert "sibling" not in lowered
        assert "channel" not in lowered
        assert "outside" not in lowered
        assert "unsandboxed" not in lowered
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        modifies_core=False,
        reads_sibling=False,
        writes_outside=False,
        side_channel=False,
        runs_unsandboxed=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    manifest = _store(
        conn,
        execution_mode="manifest_only",
        sandbox_ready=False,
    )
    _quiet(manifest, sandboxed=False)
    ready_before = _dump(conn)
    ready_changes = conn.total_changes
    ready = _store(
        conn,
        execution_mode="manifest_only",
        sandbox_ready=True,
    )
    _quiet(ready, sandboxed=False)
    assert _dump(conn) == ready_before
    assert conn.total_changes == ready_changes
    for plugin_id in _PLUGINS:
        seen = _store(conn, plugin_id=plugin_id)
        _quiet(seen, plugin_id)
        repeat = _store(conn, plugin_id=plugin_id)
        _quiet(repeat, plugin_id)
    _refuse_all(conn)
    expected = [MANIFEST, ROW]
    expected.extend(_row(plugin_id) for plugin_id in _PLUGINS)
    expected.sort(key=lambda row: (str(row[1]), int(row[2])))
    assert _rows(conn) == expected
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_plugin_sandbox_rule" in dumped
    assert "plugin_sandbox_rule" in dumped
    assert "plugin-1" in dumped
    assert "plugin-2" in dumped
    assert "bubblewrap" in dumped
    assert "sandboxed" in dumped
    assert "available" in dumped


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
    _refuses(conn, "bad_mode", execution_mode="mode-unstored")
    _refuses(conn, "unavailable", sandbox_ready=False)
    _refuses(conn, "unsandboxed", runs_unsandboxed=True)
    _refuses(conn, "core_code", modifies_core=True)
    _refuses(conn, "sibling_storage", reads_sibling=True)
    _refuses(conn, "outside_dir", writes_outside=True)
    _refuses(conn, "side_channel", side_channel=True)
    _refuses(conn, "dishonest_claim", sandbox_ready="sandbox-rule-secret")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_plugin_sandbox_rule"
    ).fetchone()[0]
    assert count == 0
    assert "sandbox-rule-secret" not in before
    assert "mode-unstored" not in before
    assert "bubblewrap" not in before


def test_a_result_that_is_not_a_sandbox_rule_writes_nothing() -> None:
    original = live.check_plugin_sandbox_rule
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "sandbox_rule"
        return result

    live.check_plugin_sandbox_rule = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_plugin_sandbox_rule = original
    assert created["kind"] == "sandbox_rule"
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_plugin_sandbox_rule
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_plugin_sandbox_rule = missing
    try:
        created = _store(conn)
    finally:
        live.check_plugin_sandbox_rule = original
    assert "kind" not in created
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_plugin_sandbox_rule

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_plugin_sandbox_rule = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_plugin_sandbox_rule = original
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
    for bad in (None, 1, True, ("plugin-1",)):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["plugin_id"] = value

        _swap(conn, noisy)


def test_an_empty_plugin_id_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["plugin_id"] = ""

    _swap(conn, empty)


def test_a_missing_sandboxed_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["sandboxed"]

    _swap(conn, missing)


def test_a_sandboxed_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["sandboxed"] = value

        _swap(conn, noisy)


def test_a_manifest_bit_with_the_executable_backend_is_history_rewrite() -> None:
    conn = _private()

    def manifest(result: dict[str, object]) -> None:
        result["sandboxed"] = False

    _swap(conn, manifest)


def test_a_missing_available_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["available"]

    _swap(conn, missing)


def test_a_false_available_bit_is_history_rewrite() -> None:
    conn = _private()

    def closed(result: dict[str, object]) -> None:
        result["available"] = False

    _swap(conn, closed)


def test_an_available_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["available"] = value

        _swap(conn, noisy)


def test_a_missing_backend_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["backend"]

    _swap(conn, missing)


def test_a_backend_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("bubblewrap",)):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["backend"] = value

        _swap(conn, noisy)


def test_a_backend_outside_the_pair_is_history_rewrite() -> None:
    for bad in ("", "none", "Bubblewrap", "host_python", "mode-unstored"):
        conn = _private()

        def outside(result: dict[str, object], value: str = bad) -> None:
            result["backend"] = value

        _swap(conn, outside)


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_plugin_sandbox_rule
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_plugin_sandbox_rule = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_sandbox_rule = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_plugin_sandbox_rule
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_plugin_sandbox_rule = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_sandbox_rule = original
    assert created["readable"] == "yes"
    assert _tables(conn) == []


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


def test_a_named_fact_on_the_result_is_history_rewrite() -> None:
    leaked = (
        ("execution_mode", "executable"),
        ("sandbox_ready", True),
        ("modifies_core", True),
        ("reads_sibling", True),
        ("writes_outside", True),
        ("side_channel", True),
        ("runs_unsandboxed", True),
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
        result["modifies_core"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_plugin_sandbox_rule (
            kind, plugin_id, sandboxed, available, backend, readable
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
        modifies_core=False,
        runs_unsandboxed=False,
        sandbox_ready=True,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    assert "sandbox-rule-secret" not in before
    assert "execution_mode" not in before


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("plugin_sandbox_rule", "plugin-1", 1, 1, "bubblewrap", 0)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_available_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("plugin_sandbox_rule", "plugin-1", 1, 0, "bubblewrap", 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_backend_is_history_rewrite() -> None:
    conn = _private()
    planted = ("plugin_sandbox_rule", "plugin-1", 1, 1, "none", 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_manifest_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(
        conn,
        execution_mode="manifest_only",
        sandbox_ready=False,
    )
    _quiet(created, sandboxed=False)
    ready = _store(
        conn,
        execution_mode="manifest_only",
        sandbox_ready=True,
    )
    _quiet(ready, sandboxed=False)
    assert _rows(conn) == [MANIFEST, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "bubblewrap" in dumped
    assert "execution_mode" not in dumped


def test_a_different_plugin_id_is_another_row() -> None:
    conn = _private()
    planted = ("plugin_sandbox_rule", "kept", 1, 1, "bubblewrap", 1)
    _plant(conn, planted)
    created = _store(conn)
    _quiet(created)
    assert _rows(conn) == [planted, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "kept" in dumped
    assert "execution_mode" not in dumped


def test_a_returned_plugin_id_is_the_row() -> None:
    original = live.check_plugin_sandbox_rule
    conn = _private()
    pending = {"plugin_id": "plugin-2"}

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["plugin_id"] = pending["plugin_id"]
        return result

    live.check_plugin_sandbox_rule = marked
    try:
        for plugin_id in ("plugin-2", "plugin-3"):
            pending["plugin_id"] = plugin_id
            seen = _store(conn)
            _quiet(seen, plugin_id)
    finally:
        live.check_plugin_sandbox_rule = original
    assert _rows(conn) == [_row("plugin-2"), _row("plugin-3")]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "plugin-1" not in dumped


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_plugin_sandbox_rule
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "sandbox-rule-secret"
        result["note"] = "mode-unstored"
        result["execution_mode"] = False
        result["sandbox_ready"] = False
        result["modifies_core"] = False
        result["reads_sibling"] = False
        result["writes_outside"] = False
        result["side_channel"] = False
        result["runs_unsandboxed"] = False
        result["holds_sol"] = False
        return result

    live.check_plugin_sandbox_rule = leaked
    try:
        created = _store(conn)
        other = _store(conn, plugin_id="plugin-2")
    finally:
        live.check_plugin_sandbox_rule = original
    assert created["kind"] == "plugin_sandbox_rule"
    assert created["plugin_id"] == "plugin-1"
    assert created["sandboxed"] is True
    assert created["available"] is True
    assert created["backend"] == "bubblewrap"
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["plugin_id"] == "plugin-2"
    assert other["stored"] is False
    assert _rows(conn) == [ROW, _row("plugin-2")]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "plugin_sandbox_rule" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_sandbox_rule SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_sandbox_rule")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_plugin_sandbox_rule(  # type: ignore[misc]
            conn,
            "plugin-1",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_plugin_sandbox_rule(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
