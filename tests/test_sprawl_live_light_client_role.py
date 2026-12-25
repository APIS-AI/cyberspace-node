"""A light-client-role claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_light_client_role as role_check  # noqa: E402
import sprawl_live_light_client_role as live  # noqa: E402


COLUMNS = [
    "kind",
    "standalone",
    "readable",
]

ROW = ("light_client_role", 1, 1)

_INPUT = {
    "runs_without_klaw": True,
    "headless": True,
    "coupled_to_platform": False,
    "renders_world": False,
    "interprets_objects": False,
    "enforces_economy": False,
    "simulates_physics": False,
    "registry_authority": False,
    "invents_world_command": False,
    "klaw_replaces_client": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-light-client-role-")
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
    return live.store_light_client_role(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, standalone, readable
            FROM live_light_client_role
            ORDER BY kind
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except role_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result == {
        "kind": "light_client_role",
        "readable": True,
        "stored": False,
        "standalone": True,
    }
    assert "runs_without_klaw" not in result
    assert "headless" not in result
    assert "coupled_to_platform" not in result
    assert "renders_world" not in result
    assert "interprets_objects" not in result
    assert "enforces_economy" not in result
    assert "simulates_physics" not in result
    assert "registry_authority" not in result
    assert "invents_world_command" not in result
    assert "klaw_replaces_client" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "light-client-role-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "runs_without_klaw" not in dumped
    assert "headless" not in dumped
    assert "coupled_to_platform" not in dumped
    assert "renders_world" not in dumped
    assert "interprets_objects" not in dumped
    assert "enforces_economy" not in dumped
    assert "simulates_physics" not in dumped
    assert "registry_authority" not in dumped
    assert "invents_world_command" not in dumped
    assert "klaw_replaces_client" not in dumped
    assert "light-client-role-secret" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "live_presence_heartbeat" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "requires_klaw", runs_without_klaw=False)
    _refuses(conn, "requires_gui", headless=False)
    _refuses(conn, "coupled", coupled_to_platform=True)
    _refuses(conn, "renders_world", renders_world=True)
    _refuses(conn, "interprets_objects", interprets_objects=True)
    _refuses(conn, "enforces_economy", enforces_economy=True)
    _refuses(conn, "simulates_physics", simulates_physics=True)
    _refuses(conn, "registry_authority", registry_authority=True)
    _refuses(conn, "invented_command", invents_world_command=True)
    _refuses(conn, "klaw_replaces", klaw_replaces_client=True)
    _refuses(
        conn,
        "dishonest_claim",
        runs_without_klaw="light-client-role-secret",
    )
    _refuses(conn, "dishonest_claim", headless=None)
    _refuses(conn, "dishonest_claim", coupled_to_platform=1)
    _refuses(conn, "dishonest_claim", renders_world="yes")
    _refuses(conn, "dishonest_claim", interprets_objects=0)
    _refuses(conn, "dishonest_claim", enforces_economy=None)
    _refuses(conn, "dishonest_claim", simulates_physics=1)
    _refuses(conn, "dishonest_claim", registry_authority="yes")
    _refuses(conn, "dishonest_claim", invents_world_command=0)
    _refuses(conn, "dishonest_claim", klaw_replaces_client=None)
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
    assert _tables(conn) == ["live_light_client_role"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_light_client_role)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "klaw" not in lowered
        assert "headless" not in lowered
        assert "coupled" not in lowered
        assert "render" not in lowered
        assert "object" not in lowered
        assert "economy" not in lowered
        assert "physics" not in lowered
        assert "registry" not in lowered
        assert "command" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert "sol" not in lowered
        assert "private" not in lowered
        assert "key" not in lowered
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        coupled_to_platform=False,
        renders_world=False,
        interprets_objects=False,
        enforces_economy=False,
        simulates_physics=False,
        registry_authority=False,
        invents_world_command=False,
        klaw_replaces_client=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_light_client_role" in dumped
    assert "light_client_role" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "requires_klaw", runs_without_klaw=False)
    _refuses(conn, "requires_gui", headless=False)
    _refuses(conn, "coupled", coupled_to_platform=True)
    _refuses(conn, "renders_world", renders_world=True)
    _refuses(conn, "interprets_objects", interprets_objects=True)
    _refuses(conn, "enforces_economy", enforces_economy=True)
    _refuses(conn, "simulates_physics", simulates_physics=True)
    _refuses(conn, "registry_authority", registry_authority=True)
    _refuses(conn, "invented_command", invents_world_command=True)
    _refuses(conn, "klaw_replaces", klaw_replaces_client=True)
    _refuses(
        conn,
        "dishonest_claim",
        runs_without_klaw="light-client-role-secret",
    )
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_light_client_role"
    ).fetchone()[0]
    assert count == 0
    assert "light-client-role-secret" not in before
    assert "runs_without_klaw" not in before
    assert "headless" not in before


def test_a_result_that_is_not_a_light_client_role_writes_nothing() -> None:
    original = live.check_light_client_role
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "role"
        return result

    live.check_light_client_role = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_light_client_role = original
    assert created["kind"] == "role"
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_light_client_role
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_light_client_role = missing
    try:
        created = _store(conn)
    finally:
        live.check_light_client_role = original
    assert "kind" not in created
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_light_client_role

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_light_client_role = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_light_client_role = original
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


def test_a_standalone_bit_that_is_not_true_is_history_rewrite() -> None:
    conn = _private()

    def quiet(result: dict[str, object]) -> None:
        result["standalone"] = False

    _swap(conn, quiet)


def test_a_missing_standalone_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["standalone"]

    _swap(conn, missing)


def test_a_standalone_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["standalone"] = value

        _swap(conn, noisy)


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_light_client_role
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_light_client_role = noisy
    try:
        created = _store(conn)
    finally:
        live.check_light_client_role = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_light_client_role
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_light_client_role = noisy
    try:
        created = _store(conn)
    finally:
        live.check_light_client_role = original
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
        ("runs_without_klaw", True),
        ("headless", True),
        ("coupled_to_platform", True),
        ("renders_world", True),
        ("interprets_objects", True),
        ("enforces_economy", True),
        ("simulates_physics", True),
        ("registry_authority", True),
        ("invents_world_command", True),
        ("klaw_replaces_client", True),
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
        result["coupled_to_platform"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_light_client_role (
            kind, standalone, readable
        ) VALUES (?, ?, ?)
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
    explicit = _store(conn, renders_world=False, headless=True)
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]


def test_a_different_standalone_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("light_client_role", 0, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("light_client_role", 1, 0)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_light_client_role
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "light-client-role-secret"
        result["runs_without_klaw"] = False
        result["headless"] = False
        result["coupled_to_platform"] = False
        result["renders_world"] = False
        result["interprets_objects"] = False
        result["enforces_economy"] = False
        result["simulates_physics"] = False
        result["registry_authority"] = False
        result["invents_world_command"] = False
        result["klaw_replaces_client"] = False
        result["holds_sol"] = False
        return result

    live.check_light_client_role = leaked
    try:
        created = _store(conn)
    finally:
        live.check_light_client_role = original
    assert created["kind"] == "light_client_role"
    assert created["standalone"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [ROW]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "light_client_role" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_light_client_role SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_light_client_role")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_light_client_role(  # type: ignore[misc]
            conn,
            True,
            True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_light_client_role(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
