"""A vault topology is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_vault_topology as live  # noqa: E402
import sprawl_vault_topology as topology_check  # noqa: E402


COLUMNS = [
    "kind",
    "deployment_id",
    "same_process",
    "distinct",
    "readable",
]

ROW = (
    "vault_topology",
    "deploy-1",
    0,
    1,
    1,
)
BLANK = (
    "vault_topology",
    " ",
    0,
    1,
    1,
)
SAME = (
    "vault_topology",
    "deploy-1",
    1,
    1,
    1,
)
OTHER = (
    "vault_topology",
    "deploy-2",
    0,
    1,
    1,
)
FAR = (
    "vault_topology",
    "deploy-3",
    1,
    1,
    1,
)
STORED = [
    BLANK,
    ROW,
    SAME,
    OTHER,
    FAR,
]


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "deployment_id": "deploy-1",
        "same_process": False,
        "roles_distinct": True,
        "world_redefines_authority": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-vault-topology-")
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
    return live.store_vault_topology(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, deployment_id, same_process, "distinct", readable
            FROM live_vault_topology
            ORDER BY deployment_id, same_process
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except topology_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    deployment_id: str = "deploy-1",
    same_process: bool = False,
) -> None:
    assert result == {
        "kind": "vault_topology",
        "readable": True,
        "stored": False,
        "distinct": True,
        "same_process": same_process,
        "deployment_id": deployment_id,
    }
    assert "roles_distinct" not in result
    assert "world_redefines_authority" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "session_id" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "topology-secret" not in rendered
    assert "topology-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "topology-secret" not in dumped
    assert "topology-unstored" not in dumped
    assert "roles_distinct" not in dumped
    assert "world_redefines_authority" not in dumped
    assert "collapsed_roles" not in dumped
    assert "redefines_authority" not in dumped
    assert "bad_deployment" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "session_id" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_deployment", deployment_id="")
    _refuses(conn, "bad_deployment", deployment_id=None)
    _refuses(conn, "bad_deployment", deployment_id=1)
    _refuses(conn, "bad_deployment", deployment_id=b"deploy-1")
    _refuses(conn, "collapsed_roles", roles_distinct=False)
    _refuses(conn, "redefines_authority", world_redefines_authority=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", same_process=1)
    _refuses(conn, "dishonest_claim", same_process="topology-secret")
    _refuses(conn, "dishonest_claim", same_process=None)
    _refuses(conn, "dishonest_claim", roles_distinct=1)
    _refuses(conn, "dishonest_claim", roles_distinct="topology-unstored")
    _refuses(conn, "dishonest_claim", roles_distinct=None)
    _refuses(conn, "dishonest_claim", world_redefines_authority=1)
    _refuses(conn, "dishonest_claim", world_redefines_authority="topology-secret")
    _refuses(conn, "dishonest_claim", world_redefines_authority=None)
    _refuses(conn, "dishonest_claim", holds_sol="yes")
    _refuses(conn, "dishonest_claim", writes_balance=None)
    _refuses(conn, "dishonest_claim", routes_sol=0)
    _refuses(
        conn,
        "bad_deployment",
        deployment_id="",
        roles_distinct=False,
    )
    _refuses(
        conn,
        "collapsed_roles",
        roles_distinct=False,
        world_redefines_authority=True,
    )
    _refuses(
        conn,
        "collapsed_roles",
        roles_distinct=False,
        same_process=1,
    )
    _refuses(
        conn,
        "dishonest_claim",
        same_process=1,
        world_redefines_authority=True,
    )
    _refuses(
        conn,
        "redefines_authority",
        world_redefines_authority=True,
        holds_sol=True,
    )
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)


def _record_each(conn: sqlite3.Connection) -> None:
    blank = _store(conn, deployment_id=" ")
    _quiet(blank, " ")
    same = _store(conn, same_process=True, roles_distinct=True)
    _quiet(same, same_process=True)
    other = _store(conn, deployment_id="deploy-2", world_redefines_authority=False)
    _quiet(other, "deploy-2")
    far = _store(conn, deployment_id="deploy-3", same_process=True)
    _quiet(far, "deploy-3", True)


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_vault_topology"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_vault_topology)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "key" not in lowered
        assert "balance" not in lowered
        assert "solana" not in lowered
        assert "session" not in lowered
        assert "sale" not in lowered
        assert "payload" not in lowered
        assert "byte" not in lowered
        assert "host" not in lowered
        assert "transfer" not in lowered
        assert "hot" not in lowered
        assert "forever" not in lowered
        assert "lineage" not in lowered
        assert "role" not in lowered
        assert "collapse" not in lowered
        assert "authority" not in lowered
        assert "world" not in lowered
        assert "merchant" not in lowered
        assert "destination" not in lowered
        assert "vault" not in lowered
        assert "ref" not in lowered
        assert "sol" not in lowered
        assert "home" not in lowered
        assert "route" not in lowered
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        same_process=False,
        roles_distinct=True,
        world_redefines_authority=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_vault_topology(
        conn,
        deployment_id="deploy-1",
    )
    _quiet(omitted)
    same_process = _store(conn, same_process=False, roles_distinct=True)
    _quiet(same_process)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _record_each(conn)
    repeat = _store(
        conn,
        deployment_id="deploy-3",
        same_process=True,
        holds_sol=False,
        routes_sol=False,
    )
    _quiet(repeat, "deploy-3", True)
    blank_again = _store(conn, deployment_id=" ", roles_distinct=True)
    _quiet(blank_again, " ")
    same_again = _store(
        conn,
        deployment_id="deploy-1",
        same_process=True,
        world_redefines_authority=False,
    )
    _quiet(same_again, same_process=True)
    other_again = _store(
        conn,
        deployment_id="deploy-2",
        same_process=False,
        holds_sol=False,
    )
    _quiet(other_again, "deploy-2")
    _refuse_all(conn)
    assert _rows(conn) == STORED
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_vault_topology" in dumped
    assert "vault_topology" in dumped
    assert "deploy-1" in dumped
    assert "deploy-2" in dumped
    assert "deploy-3" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_deployment", deployment_id="")
    _refuses(conn, "collapsed_roles", roles_distinct=False)
    _refuses(conn, "redefines_authority", world_redefines_authority=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", same_process="topology-secret")
    _refuses(conn, "dishonest_claim", roles_distinct=1)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_vault_topology").fetchone()[0]
    assert count == 0
    assert "topology-secret" not in before
    assert "topology-unstored" not in before


def test_a_result_that_is_not_a_topology_writes_nothing() -> None:
    original = live.check_vault_topology
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "topology"
        return result

    live.check_vault_topology = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_vault_topology = original
    assert created["kind"] == "topology"
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_vault_topology
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_vault_topology = missing
    try:
        created = _store(conn)
    finally:
        live.check_vault_topology = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_vault_topology
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_vault_topology = noisy
    try:
        created = _store(conn)
    finally:
        live.check_vault_topology = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_vault_topology
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_vault_topology = missing
    try:
        created = _store(conn)
    finally:
        live.check_vault_topology = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_vault_topology
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_vault_topology = noisy
    try:
        created = _store(conn)
    finally:
        live.check_vault_topology = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_vault_topology
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_vault_topology = missing
    try:
        created = _store(conn)
    finally:
        live.check_vault_topology = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_vault_topology
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_vault_topology = noisy
    try:
        created = _store(conn)
    finally:
        live.check_vault_topology = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_vault_topology

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_vault_topology = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_vault_topology = original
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


def test_a_missing_deployment_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["deployment_id"]

    _swap(conn, missing)


def test_an_empty_deployment_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["deployment_id"] = ""

    _swap(conn, empty)


def test_a_deployment_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("deploy-1",), b"deploy-1"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["deployment_id"] = value

        _swap(conn, noisy)


def test_a_missing_same_process_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["same_process"]

    _swap(conn, missing)


def test_a_same_process_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["same_process"] = value

        _swap(conn, noisy)


def test_a_missing_distinct_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["distinct"]

    _swap(conn, missing)


def test_a_false_distinct_bit_is_history_rewrite() -> None:
    conn = _private()

    def collapsed(result: dict[str, object]) -> None:
        result["distinct"] = False

    _swap(conn, collapsed)


def test_a_distinct_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["distinct"] = value

        _swap(conn, noisy)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "world_redefines_authority",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    )
    for name in names:
        conn = _private()

        def named(result: dict[str, object], flag: str = name) -> None:
            result[flag] = True

        _swap(conn, named)


def test_a_collapsed_roles_bit_on_the_result_is_history_rewrite() -> None:
    for bad in (False, 0, 1, "yes", None):
        conn = _private()

        def collapsed(result: dict[str, object], value: object = bad) -> None:
            result["roles_distinct"] = value

        _swap(conn, collapsed)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["world_redefines_authority"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_vault_topology (
            kind, deployment_id, same_process, "distinct", readable
        ) VALUES (?, ?, ?, ?, ?)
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
    omitted = live.store_vault_topology(
        conn,
        deployment_id="deploy-1",
    )
    _quiet(omitted)
    explicit = _store(
        conn,
        same_process=False,
        roles_distinct=True,
        world_redefines_authority=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    assert "topology-secret" not in before
    assert "topology-unstored" not in before


def test_a_different_distinct_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "vault_topology",
        "deploy-1",
        0,
        0,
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
        "vault_topology",
        "deploy-1",
        0,
        1,
        0,
    )
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_whitespace_deployment_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, deployment_id=" ")
    _quiet(created, " ")
    again = _store(conn, deployment_id=" ", roles_distinct=True)
    _quiet(again, " ")
    assert _rows(conn) == [BLANK, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_same_process_bit_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, same_process=True, roles_distinct=True)
    _quiet(created, same_process=True)
    again = _store(
        conn,
        deployment_id="deploy-1",
        same_process=True,
        world_redefines_authority=False,
        holds_sol=False,
    )
    _quiet(again, same_process=True)
    assert _rows(conn) == [ROW, SAME]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_deployment_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, deployment_id="deploy-2", world_redefines_authority=False)
    _quiet(created, "deploy-2")
    again = _store(conn, deployment_id="deploy-2", routes_sol=False)
    _quiet(again, "deploy-2")
    assert _rows(conn) == [ROW, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_deployment_is_the_row() -> None:
    original = live.check_vault_topology
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["deployment_id"] = "deploy-2"
        return result

    live.check_vault_topology = marked
    try:
        seen = _store(conn)
        _quiet(seen, "deploy-2")
    finally:
        live.check_vault_topology = original
    assert _rows(conn) == [OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_same_process_bit_is_the_row() -> None:
    original = live.check_vault_topology
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["same_process"] = True
        return result

    live.check_vault_topology = marked
    try:
        seen = _store(conn)
        _quiet(seen, same_process=True)
    finally:
        live.check_vault_topology = original
    assert _rows(conn) == [SAME]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_vault_topology
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "topology-secret"
        result["note"] = "topology-unstored"
        result["roles_distinct"] = True
        result["world_redefines_authority"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_vault_topology = leaked
    try:
        created = _store(conn)
        other = _store(
            conn,
            deployment_id="deploy-3",
            same_process=True,
        )
    finally:
        live.check_vault_topology = original
    assert created["kind"] == "vault_topology"
    assert created["deployment_id"] == "deploy-1"
    assert created["same_process"] is False
    assert created["distinct"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["deployment_id"] == "deploy-3"
    assert other["same_process"] is True
    assert other["distinct"] is True
    assert other["stored"] is False
    assert _rows(conn) == [ROW, FAR]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "vault_topology" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_vault_topology SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_vault_topology")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_a_body_is_not_a_parameter() -> None:
    conn = _private()
    try:
        live.store_vault_topology(  # type: ignore[call-arg]
            conn,
            deployment_id="deploy-1",
            body="topology-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_deployment_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_topology(conn, same_process=False)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("deployment")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_topology(  # type: ignore[misc]
            conn,
            "deploy-1",
            False,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_topology(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
