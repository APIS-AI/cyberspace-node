"""A vault failure is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_vault_failure as live  # noqa: E402
import sprawl_vault_failure as failure_check  # noqa: E402


COLUMNS = [
    "kind",
    "home_id",
    "failure",
    "recovery",
    "ownership_intact",
    "readable",
]

ROW = (
    "vault_failure",
    "home-1",
    "world",
    "export",
    1,
    1,
)
BLANK_HOME = (
    "vault_failure",
    " ",
    "world",
    "export",
    1,
    1,
)
VAULT = (
    "vault_failure",
    "home-1",
    "vault",
    "export",
    1,
    1,
)
REPLICATION = (
    "vault_failure",
    "home-1",
    "world",
    "replication",
    1,
    1,
)
OTHER_HOME = (
    "vault_failure",
    "home-2",
    "world",
    "export",
    1,
    1,
)
FAR = (
    "vault_failure",
    "home-3",
    "abuse",
    "partner",
    1,
    1,
)
STORED = [
    BLANK_HOME,
    VAULT,
    ROW,
    REPLICATION,
    OTHER_HOME,
    FAR,
]


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "home_id": "home-1",
        "failure": "world",
        "recovery": "export",
        "destroys_canonical": False,
        "steals_ownership": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-vault-failure-")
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
    return live.store_vault_failure(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, home_id, failure, recovery, ownership_intact, readable
            FROM live_vault_failure
            ORDER BY home_id, failure, recovery
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except failure_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    home_id: str = "home-1",
    failure: str = "world",
    recovery: str = "export",
) -> None:
    assert result == {
        "kind": "vault_failure",
        "readable": True,
        "stored": False,
        "ownership_intact": True,
        "failure": failure,
        "recovery": recovery,
        "home_id": home_id,
    }
    assert "destroys_canonical" not in result
    assert "steals_ownership" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "session_id" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "failure-secret" not in rendered
    assert "failure-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "failure-secret" not in dumped
    assert "failure-unstored" not in dumped
    assert "destroys_canonical" not in dumped
    assert "steals_ownership" not in dumped
    assert "destroys_inventory" not in dumped
    assert "bad_failure" not in dumped
    assert "bad_recovery" not in dumped
    assert "bad_home" not in dumped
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
    _refuses(
        conn,
        "bad_home",
        home_id="",
        destroys_canonical=1,
    )
    _refuses(conn, "bad_home", home_id=None)
    _refuses(conn, "bad_home", home_id=1)
    _refuses(conn, "bad_home", home_id=b"home-1")
    _refuses(conn, "bad_failure", failure="")
    _refuses(conn, "bad_failure", failure=None)
    _refuses(conn, "bad_failure", failure=1)
    _refuses(conn, "bad_failure", failure=b"world")
    _refuses(conn, "bad_failure", failure="local")
    _refuses(conn, "bad_failure", failure="World")
    _refuses(conn, "bad_recovery", recovery="")
    _refuses(conn, "bad_recovery", recovery=None)
    _refuses(conn, "bad_recovery", recovery=1)
    _refuses(conn, "bad_recovery", recovery=b"export")
    _refuses(conn, "bad_recovery", recovery="local")
    _refuses(conn, "bad_recovery", recovery="Export")
    _refuses(conn, "destroys_inventory", destroys_canonical=True)
    _refuses(conn, "steals_ownership", steals_ownership=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", destroys_canonical=1)
    _refuses(conn, "dishonest_claim", destroys_canonical="failure-secret")
    _refuses(conn, "dishonest_claim", steals_ownership="failure-unstored")
    _refuses(conn, "dishonest_claim", steals_ownership=1)
    _refuses(conn, "dishonest_claim", steals_ownership=None)
    _refuses(conn, "dishonest_claim", holds_sol="yes")
    _refuses(conn, "dishonest_claim", writes_balance=None)
    _refuses(conn, "dishonest_claim", routes_sol=0)
    _refuses(
        conn,
        "bad_failure",
        failure="local",
        destroys_canonical=True,
    )
    _refuses(
        conn,
        "bad_recovery",
        recovery="local",
        steals_ownership=True,
    )
    _refuses(
        conn,
        "destroys_inventory",
        destroys_canonical=True,
        steals_ownership=True,
    )
    _refuses(
        conn,
        "steals_ownership",
        steals_ownership=True,
        holds_sol=True,
    )
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)


def _record_each(conn: sqlite3.Connection) -> None:
    blank = _store(conn, home_id=" ")
    _quiet(blank, " ")
    vault = _store(conn, failure="vault")
    _quiet(vault, failure="vault")
    replication = _store(conn, recovery="replication")
    _quiet(replication, recovery="replication")
    other = _store(conn, home_id="home-2", destroys_canonical=False)
    _quiet(other, "home-2")
    far = _store(
        conn,
        home_id="home-3",
        failure="abuse",
        recovery="partner",
    )
    _quiet(far, "home-3", "abuse", "partner")


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_vault_failure"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_vault_failure)")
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
        assert "destroy" not in lowered
        assert "steal" not in lowered
        assert "canonical" not in lowered
        assert "inventory" not in lowered
        assert "merchant" not in lowered
        assert "forever" not in lowered
        assert "destination" not in lowered
        assert "vault" not in lowered
        assert "ref" not in lowered
        assert "sol" not in lowered
        assert "export" not in lowered
        assert "partner" not in lowered
        assert "world" not in lowered
        assert "abuse" not in lowered
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        destroys_canonical=False,
        steals_ownership=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_vault_failure(
        conn,
        home_id="home-1",
        failure="world",
    )
    _quiet(omitted)
    same_recovery = _store(conn, recovery="export", steals_ownership=False)
    _quiet(same_recovery)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _record_each(conn)
    repeat = _store(
        conn,
        home_id="home-3",
        failure="abuse",
        recovery="partner",
        holds_sol=False,
        routes_sol=False,
    )
    _quiet(repeat, "home-3", "abuse", "partner")
    blank_again = _store(conn, home_id=" ", destroys_canonical=False)
    _quiet(blank_again, " ")
    vault_again = _store(
        conn,
        failure="vault",
        recovery="export",
        steals_ownership=False,
    )
    _quiet(vault_again, failure="vault")
    replication_again = _store(
        conn,
        failure="world",
        recovery="replication",
        holds_sol=False,
    )
    _quiet(replication_again, recovery="replication")
    _refuse_all(conn)
    assert _rows(conn) == STORED
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_vault_failure" in dumped
    assert "vault_failure" in dumped
    assert "home-1" in dumped
    assert "home-2" in dumped
    assert "home-3" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_home", home_id="")
    _refuses(conn, "bad_failure", failure="local")
    _refuses(conn, "bad_recovery", recovery="local")
    _refuses(conn, "destroys_inventory", destroys_canonical=True)
    _refuses(conn, "steals_ownership", steals_ownership=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", destroys_canonical="failure-secret")
    _refuses(conn, "dishonest_claim", steals_ownership=1)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_vault_failure").fetchone()[0]
    assert count == 0
    assert "failure-secret" not in before
    assert "failure-unstored" not in before


def test_a_result_that_is_not_a_failure_writes_nothing() -> None:
    original = live.check_vault_failure
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "failure"
        return result

    live.check_vault_failure = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_vault_failure = original
    assert created["kind"] == "failure"
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_vault_failure
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_vault_failure = missing
    try:
        created = _store(conn)
    finally:
        live.check_vault_failure = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_vault_failure
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_vault_failure = noisy
    try:
        created = _store(conn)
    finally:
        live.check_vault_failure = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_vault_failure
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_vault_failure = missing
    try:
        created = _store(conn)
    finally:
        live.check_vault_failure = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_vault_failure
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_vault_failure = noisy
    try:
        created = _store(conn)
    finally:
        live.check_vault_failure = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_vault_failure
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_vault_failure = missing
    try:
        created = _store(conn)
    finally:
        live.check_vault_failure = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_vault_failure
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_vault_failure = noisy
    try:
        created = _store(conn)
    finally:
        live.check_vault_failure = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_vault_failure

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_vault_failure = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_vault_failure = original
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


def test_a_missing_home_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["home_id"]

    _swap(conn, missing)


def test_an_empty_home_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["home_id"] = ""

    _swap(conn, empty)


def test_a_home_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("home-1",), b"home-1"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["home_id"] = value

        _swap(conn, noisy)


def test_a_missing_failure_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["failure"]

    _swap(conn, missing)


def test_a_failure_that_is_not_a_member_is_history_rewrite() -> None:
    for bad in ("local", "", "World"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["failure"] = value

        _swap(conn, noisy)


def test_a_failure_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("world",), b"world"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["failure"] = value

        _swap(conn, noisy)


def test_a_missing_recovery_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["recovery"]

    _swap(conn, missing)


def test_a_recovery_that_is_not_a_member_is_history_rewrite() -> None:
    for bad in ("local", "", "Export"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["recovery"] = value

        _swap(conn, noisy)


def test_a_recovery_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("export",), b"export"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["recovery"] = value

        _swap(conn, noisy)


def test_a_missing_ownership_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["ownership_intact"]

    _swap(conn, missing)


def test_a_false_ownership_bit_is_history_rewrite() -> None:
    conn = _private()

    def broken(result: dict[str, object]) -> None:
        result["ownership_intact"] = False

    _swap(conn, broken)


def test_an_ownership_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["ownership_intact"] = value

        _swap(conn, noisy)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "destroys_canonical",
        "steals_ownership",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    )
    for name in names:
        conn = _private()

        def named(result: dict[str, object], flag: str = name) -> None:
            result[flag] = True

        _swap(conn, named)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["destroys_canonical"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_vault_failure (
            kind, home_id, failure, recovery, ownership_intact, readable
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
    omitted = live.store_vault_failure(
        conn,
        home_id="home-1",
        failure="world",
    )
    _quiet(omitted)
    explicit = _store(
        conn,
        destroys_canonical=False,
        steals_ownership=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    assert "failure-secret" not in before
    assert "failure-unstored" not in before


def test_a_different_ownership_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "vault_failure",
        "home-1",
        "world",
        "export",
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
        "vault_failure",
        "home-1",
        "world",
        "export",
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


def test_a_whitespace_home_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, home_id=" ")
    _quiet(created, " ")
    again = _store(conn, home_id=" ", destroys_canonical=False)
    _quiet(again, " ")
    assert _rows(conn) == [BLANK_HOME, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_failure_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, failure="vault")
    _quiet(created, failure="vault")
    again = _store(
        conn,
        failure="vault",
        recovery="export",
        steals_ownership=False,
        holds_sol=False,
    )
    _quiet(again, failure="vault")
    assert _rows(conn) == [VAULT, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_recovery_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, recovery="replication")
    _quiet(created, recovery="replication")
    again = _store(
        conn,
        failure="world",
        recovery="replication",
        destroys_canonical=False,
        holds_sol=False,
    )
    _quiet(again, recovery="replication")
    assert _rows(conn) == [ROW, REPLICATION]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_home_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, home_id="home-2", steals_ownership=False)
    _quiet(created, "home-2")
    again = _store(conn, home_id="home-2", routes_sol=False)
    _quiet(again, "home-2")
    assert _rows(conn) == [ROW, OTHER_HOME]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_home_is_the_row() -> None:
    original = live.check_vault_failure
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["home_id"] = "home-2"
        return result

    live.check_vault_failure = marked
    try:
        seen = _store(conn)
        _quiet(seen, "home-2")
    finally:
        live.check_vault_failure = original
    assert _rows(conn) == [OTHER_HOME]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_failure_is_the_row() -> None:
    original = live.check_vault_failure
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["failure"] = "vault"
        return result

    live.check_vault_failure = marked
    try:
        seen = _store(conn)
        _quiet(seen, failure="vault")
    finally:
        live.check_vault_failure = original
    assert _rows(conn) == [VAULT]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_recovery_is_the_row() -> None:
    original = live.check_vault_failure
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["recovery"] = "replication"
        return result

    live.check_vault_failure = marked
    try:
        seen = _store(conn)
        _quiet(seen, recovery="replication")
    finally:
        live.check_vault_failure = original
    assert _rows(conn) == [REPLICATION]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_vault_failure
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "failure-secret"
        result["note"] = "failure-unstored"
        result["destroys_canonical"] = False
        result["steals_ownership"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_vault_failure = leaked
    try:
        created = _store(conn)
        other = _store(
            conn,
            home_id="home-3",
            failure="abuse",
            recovery="partner",
        )
    finally:
        live.check_vault_failure = original
    assert created["kind"] == "vault_failure"
    assert created["home_id"] == "home-1"
    assert created["failure"] == "world"
    assert created["recovery"] == "export"
    assert created["ownership_intact"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["home_id"] == "home-3"
    assert other["failure"] == "abuse"
    assert other["recovery"] == "partner"
    assert other["ownership_intact"] is True
    assert other["stored"] is False
    assert _rows(conn) == [ROW, FAR]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "vault_failure" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_vault_failure SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_vault_failure")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_a_body_is_not_a_parameter() -> None:
    conn = _private()
    try:
        live.store_vault_failure(  # type: ignore[call-arg]
            conn,
            home_id="home-1",
            failure="world",
            body="failure-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_home_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_failure(conn, failure="world")  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("home")
    assert _tables(conn) == []


def test_a_missing_failure_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_failure(conn, home_id="home-1")  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("failure")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_failure(  # type: ignore[misc]
            conn,
            "home-1",
            "world",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_failure(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
