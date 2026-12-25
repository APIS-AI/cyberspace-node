"""A plugin-boundary claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_boundary as live  # noqa: E402
import sprawl_plugin_boundary as boundary_check  # noqa: E402


COLUMNS = [
    "kind",
    "plugin_id",
    "mutates_kernel",
    "readable",
]

ROW = ("plugin_boundary", "plugin-1", 0, 1)

_PLUGINS = ("plugin-2",)

_INPUT = {
    "plugin_id": "plugin-1",
    "uses_engine_surface": True,
    "edits_core_schema": False,
    "edits_persistence": False,
    "hidden_enforcement": False,
    "changes_envelope": False,
    "adds_core_table": False,
    "custom_route": False,
    "hardcoded_client": False,
    "forces_private_transport": False,
    "kernel_proposal": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-boundary-")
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
    return live.store_plugin_boundary(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, plugin_id, mutates_kernel, readable
            FROM live_plugin_boundary
            ORDER BY plugin_id
            """
        )
    ]


def _row(plugin_id: str) -> tuple[object, ...]:
    return ("plugin_boundary", plugin_id, 0, 1)


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except boundary_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], plugin_id: str = "plugin-1") -> None:
    assert result == {
        "kind": "plugin_boundary",
        "readable": True,
        "stored": False,
        "mutates_kernel": False,
        "plugin_id": plugin_id,
    }
    assert "uses_engine_surface" not in result
    assert "edits_core_schema" not in result
    assert "edits_persistence" not in result
    assert "hidden_enforcement" not in result
    assert "changes_envelope" not in result
    assert "adds_core_table" not in result
    assert "custom_route" not in result
    assert "hardcoded_client" not in result
    assert "forces_private_transport" not in result
    assert "kernel_proposal" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "plugin-boundary-secret" not in rendered
    assert "not-engine-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "plugin-boundary-secret" not in dumped
    assert "not-engine-unstored" not in dumped
    assert "uses_engine_surface" not in dumped
    assert "edits_core_schema" not in dumped
    assert "edits_persistence" not in dumped
    assert "hidden_enforcement" not in dumped
    assert "changes_envelope" not in dumped
    assert "adds_core_table" not in dumped
    assert "custom_route" not in dumped
    assert "hardcoded_client" not in dumped
    assert "forces_private_transport" not in dumped
    assert "kernel_proposal" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "live_private_transport" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_plugin", plugin_id="")
    _refuses(conn, "bad_plugin", plugin_id=None)
    _refuses(conn, "bad_plugin", plugin_id=True)
    _refuses(conn, "bad_plugin", plugin_id=1)
    _refuses(conn, "not_a_plugin", uses_engine_surface=False)
    _refuses(conn, "core_schema", edits_core_schema=True)
    _refuses(conn, "persistence", edits_persistence=True)
    _refuses(conn, "hidden_enforcement", hidden_enforcement=True)
    _refuses(conn, "envelope", changes_envelope=True)
    _refuses(conn, "core_table", adds_core_table=True)
    _refuses(conn, "custom_route", custom_route=True)
    _refuses(conn, "hardcoded_client", hardcoded_client=True)
    _refuses(conn, "private_transport", forces_private_transport=True)
    _refuses(conn, "kernel_proposal", kernel_proposal=True)
    _refuses(conn, "dishonest_claim", uses_engine_surface=None)
    _refuses(conn, "dishonest_claim", uses_engine_surface=1)
    _refuses(conn, "dishonest_claim", uses_engine_surface="yes")
    _refuses(
        conn,
        "dishonest_claim",
        edits_core_schema="plugin-boundary-secret",
    )
    _refuses(conn, "dishonest_claim", edits_persistence=None)
    _refuses(conn, "dishonest_claim", hidden_enforcement=1)
    _refuses(conn, "dishonest_claim", changes_envelope=0)
    _refuses(conn, "dishonest_claim", adds_core_table="yes")
    _refuses(conn, "dishonest_claim", custom_route=None)
    _refuses(conn, "dishonest_claim", hardcoded_client=0)
    _refuses(conn, "dishonest_claim", forces_private_transport="yes")
    _refuses(conn, "dishonest_claim", kernel_proposal=1)
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance=None)
    _refuses(conn, "dishonest_claim", routes_sol="yes")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_plugin_boundary"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_plugin_boundary)")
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
        assert "schema" not in lowered
        assert "persistence" not in lowered
        assert "envelope" not in lowered
        assert "route" not in lowered
        assert "engine" not in lowered
        assert "proposal" not in lowered
        assert "enforcement" not in lowered
        assert "client" not in lowered
        assert "transport" not in lowered
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        uses_engine_surface=True,
        edits_core_schema=False,
        edits_persistence=False,
        hidden_enforcement=False,
        changes_envelope=False,
        adds_core_table=False,
        custom_route=False,
        hardcoded_client=False,
        forces_private_transport=False,
        kernel_proposal=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    for plugin_id in _PLUGINS:
        seen = _store(conn, plugin_id=plugin_id)
        _quiet(seen, plugin_id)
        repeat = _store(conn, plugin_id=plugin_id)
        _quiet(repeat, plugin_id)
    _refuse_all(conn)
    expected = [ROW]
    expected.extend(_row(plugin_id) for plugin_id in _PLUGINS)
    expected.sort(key=lambda row: str(row[1]))
    assert _rows(conn) == expected
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_plugin_boundary" in dumped
    assert "plugin_boundary" in dumped
    assert "plugin-1" in dumped
    assert "plugin-2" in dumped
    assert "mutates_kernel" in dumped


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
    _refuses(conn, "not_a_plugin", uses_engine_surface=False)
    _refuses(conn, "core_schema", edits_core_schema=True)
    _refuses(conn, "persistence", edits_persistence=True)
    _refuses(conn, "hidden_enforcement", hidden_enforcement=True)
    _refuses(conn, "envelope", changes_envelope=True)
    _refuses(conn, "core_table", adds_core_table=True)
    _refuses(conn, "custom_route", custom_route=True)
    _refuses(conn, "hardcoded_client", hardcoded_client=True)
    _refuses(conn, "private_transport", forces_private_transport=True)
    _refuses(conn, "kernel_proposal", kernel_proposal=True)
    _refuses(
        conn,
        "dishonest_claim",
        edits_core_schema="plugin-boundary-secret",
    )
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_plugin_boundary"
    ).fetchone()[0]
    assert count == 0
    assert "plugin-boundary-secret" not in before
    assert "not-engine-unstored" not in before


def test_a_result_that_is_not_plugin_boundary_writes_nothing() -> None:
    original = live.check_plugin_boundary
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "boundary"
        return result

    live.check_plugin_boundary = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_plugin_boundary = original
    assert created["kind"] == "boundary"
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_plugin_boundary
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_plugin_boundary = missing
    try:
        created = _store(conn)
    finally:
        live.check_plugin_boundary = original
    assert "kind" not in created
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_plugin_boundary

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_plugin_boundary = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_plugin_boundary = original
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


def test_a_missing_mutates_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["mutates_kernel"]

    _swap(conn, missing)


def test_a_true_mutates_bit_is_history_rewrite() -> None:
    conn = _private()

    def mutates(result: dict[str, object]) -> None:
        result["mutates_kernel"] = True

    _swap(conn, mutates)


def test_a_mutates_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, "no", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["mutates_kernel"] = value

        _swap(conn, noisy)


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_plugin_boundary
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_plugin_boundary = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_boundary = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_plugin_boundary
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_plugin_boundary = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_boundary = original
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
        ("uses_engine_surface", True),
        ("edits_core_schema", True),
        ("edits_persistence", True),
        ("hidden_enforcement", True),
        ("changes_envelope", True),
        ("adds_core_table", True),
        ("custom_route", True),
        ("hardcoded_client", True),
        ("forces_private_transport", True),
        ("kernel_proposal", True),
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
        result["edits_core_schema"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_plugin_boundary (
            kind, plugin_id, mutates_kernel, readable
        ) VALUES (?, ?, ?, ?)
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
        uses_engine_surface=True,
        edits_core_schema=False,
        kernel_proposal=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    assert "plugin-boundary-secret" not in before
    assert "uses_engine_surface" not in before


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("plugin_boundary", "plugin-1", 0, 0)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_mutates_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("plugin_boundary", "plugin-1", 1, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_plugin_id_is_another_row() -> None:
    conn = _private()
    planted = ("plugin_boundary", "kept", 0, 1)
    _plant(conn, planted)
    created = _store(conn)
    _quiet(created)
    assert _rows(conn) == [planted, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "kept" in dumped
    assert "uses_engine_surface" not in dumped


def test_a_returned_plugin_id_is_the_row() -> None:
    original = live.check_plugin_boundary
    conn = _private()
    pending = {"plugin_id": "plugin-2"}

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["plugin_id"] = pending["plugin_id"]
        return result

    live.check_plugin_boundary = marked
    try:
        for plugin_id in ("plugin-2", "plugin-3"):
            pending["plugin_id"] = plugin_id
            seen = _store(conn)
            _quiet(seen, plugin_id)
    finally:
        live.check_plugin_boundary = original
    assert _rows(conn) == [_row("plugin-2"), _row("plugin-3")]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "plugin-1" not in dumped


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_plugin_boundary
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "plugin-boundary-secret"
        result["note"] = "not-engine-unstored"
        result["uses_engine_surface"] = False
        result["edits_core_schema"] = False
        result["edits_persistence"] = False
        result["hidden_enforcement"] = False
        result["changes_envelope"] = False
        result["adds_core_table"] = False
        result["custom_route"] = False
        result["hardcoded_client"] = False
        result["forces_private_transport"] = False
        result["kernel_proposal"] = False
        result["holds_sol"] = False
        return result

    live.check_plugin_boundary = leaked
    try:
        created = _store(conn)
        other = _store(conn, plugin_id="plugin-2")
    finally:
        live.check_plugin_boundary = original
    assert created["kind"] == "plugin_boundary"
    assert created["plugin_id"] == "plugin-1"
    assert created["mutates_kernel"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["plugin_id"] == "plugin-2"
    assert other["stored"] is False
    assert _rows(conn) == [ROW, _row("plugin-2")]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "plugin_boundary" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_boundary SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_boundary")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_plugin_boundary(  # type: ignore[misc]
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
        live.store_plugin_boundary(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
