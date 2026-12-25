"""A vault nonloss is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_vault_nonloss as live  # noqa: E402
import sprawl_vault_nonloss as nonloss_check  # noqa: E402


COLUMNS = [
    "kind",
    "subject_id",
    "portable",
    "apis_hosts_all",
    "readable",
]

ROW = (
    "vault_nonloss",
    "subject-1",
    1,
    0,
    1,
)
BLANK = (
    "vault_nonloss",
    " ",
    1,
    0,
    1,
)
OTHER = (
    "vault_nonloss",
    "subject-2",
    1,
    0,
    1,
)
STORED = [
    BLANK,
    ROW,
    OTHER,
]


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "subject_id": "subject-1",
        "exportable": True,
        "self_host": False,
        "user_chooses": True,
        "world_only": False,
        "trap_migration": False,
        "apis_mandatory": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-vault-nonloss-")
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
    return live.store_vault_nonloss(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, subject_id, portable, apis_hosts_all, readable
            FROM live_vault_nonloss
            ORDER BY subject_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except nonloss_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], subject_id: str = "subject-1") -> None:
    assert result == {
        "kind": "vault_nonloss",
        "readable": True,
        "stored": False,
        "portable": True,
        "apis_hosts_all": False,
        "subject_id": subject_id,
    }
    assert "exportable" not in result
    assert "self_host" not in result
    assert "user_chooses" not in result
    assert "world_only" not in result
    assert "trap_migration" not in result
    assert "apis_mandatory" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "session_id" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "nonloss-secret" not in rendered
    assert "nonloss-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "nonloss-secret" not in dumped
    assert "nonloss-unstored" not in dumped
    assert "exportable" not in dumped
    assert "self_host" not in dumped
    assert "user_chooses" not in dumped
    assert "world_only" not in dumped
    assert "trap_migration" not in dumped
    assert "apis_mandatory" not in dumped
    assert "no_choice" not in dumped
    assert "not_exportable" not in dumped
    assert "bad_subject" not in dumped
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
    _refuses(conn, "bad_subject", subject_id="")
    _refuses(conn, "bad_subject", subject_id=None)
    _refuses(conn, "bad_subject", subject_id=1)
    _refuses(conn, "bad_subject", subject_id=b"subject-1")
    _refuses(conn, "not_exportable", exportable=False)
    _refuses(conn, "world_only", world_only=True)
    _refuses(conn, "trap_migration", trap_migration=True)
    _refuses(conn, "apis_mandatory", apis_mandatory=True)
    _refuses(conn, "no_choice", self_host=False, user_chooses=False)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", exportable=1)
    _refuses(conn, "dishonest_claim", exportable="nonloss-secret")
    _refuses(conn, "dishonest_claim", exportable=None)
    _refuses(conn, "dishonest_claim", self_host=1)
    _refuses(conn, "dishonest_claim", self_host="nonloss-unstored")
    _refuses(conn, "dishonest_claim", self_host=None)
    _refuses(conn, "dishonest_claim", user_chooses=1)
    _refuses(conn, "dishonest_claim", user_chooses="nonloss-secret")
    _refuses(conn, "dishonest_claim", user_chooses=None)
    _refuses(conn, "dishonest_claim", world_only=1)
    _refuses(conn, "dishonest_claim", world_only="nonloss-unstored")
    _refuses(conn, "dishonest_claim", world_only=None)
    _refuses(conn, "dishonest_claim", trap_migration="yes")
    _refuses(conn, "dishonest_claim", apis_mandatory=None)
    _refuses(conn, "dishonest_claim", holds_sol=0)
    _refuses(conn, "dishonest_claim", writes_balance="nonloss-secret")
    _refuses(conn, "dishonest_claim", routes_sol=1)
    _refuses(conn, "bad_subject", subject_id="", exportable=False)
    _refuses(conn, "not_exportable", exportable=False, world_only=True)
    _refuses(conn, "world_only", world_only=True, trap_migration=True)
    _refuses(
        conn,
        "no_choice",
        self_host=False,
        user_chooses=False,
        holds_sol=True,
    )
    _refuses(conn, "dishonest_claim", exportable=1, holds_sol=True)
    _refuses(conn, "world_only", world_only=True, holds_sol=True)
    _refuses(conn, "apis_mandatory", apis_mandatory=True, routes_sol=True)
    _refuses(conn, "trap_migration", trap_migration=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)


def _record_each(conn: sqlite3.Connection) -> None:
    blank = _store(conn, subject_id=" ")
    _quiet(blank, " ")
    other = _store(
        conn,
        subject_id="subject-2",
        self_host=True,
        user_chooses=True,
        exportable=True,
    )
    _quiet(other, "subject-2")


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_vault_nonloss"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_vault_nonloss)")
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
        if lowered != "apis_hosts_all":
            assert "host" not in lowered
        assert "transfer" not in lowered
        assert "owner" not in lowered
        assert "canonical" not in lowered
        assert "world" not in lowered
        assert "merchant" not in lowered
        assert "destination" not in lowered
        assert "vault" not in lowered
        assert "ref" not in lowered
        assert "sol" not in lowered
        assert "home" not in lowered
        assert "route" not in lowered
        assert "export" not in lowered
        assert "choice" not in lowered
        assert "trap" not in lowered
        assert "mandatory" not in lowered
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        exportable=True,
        self_host=False,
        user_chooses=True,
        world_only=False,
        trap_migration=False,
        apis_mandatory=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_vault_nonloss(
        conn,
        subject_id="subject-1",
    )
    _quiet(omitted)
    hosted = _store(conn, self_host=True, user_chooses=False)
    _quiet(hosted)
    chosen = _store(conn, self_host=False, user_chooses=True)
    _quiet(chosen)
    both = _store(conn, self_host=True, user_chooses=True, exportable=True)
    _quiet(both)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _record_each(conn)
    blank_again = _store(conn, subject_id=" ", exportable=True)
    _quiet(blank_again, " ")
    hosted_again = _store(
        conn,
        self_host=True,
        user_chooses=False,
        holds_sol=False,
        routes_sol=False,
    )
    _quiet(hosted_again)
    other_again = _store(
        conn,
        subject_id="subject-2",
        self_host=False,
        user_chooses=True,
        world_only=False,
    )
    _quiet(other_again, "subject-2")
    _refuse_all(conn)
    assert _rows(conn) == STORED
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_vault_nonloss" in dumped
    assert "vault_nonloss" in dumped
    assert "subject-1" in dumped
    assert "subject-2" in dumped
    assert "portable" in dumped
    assert "apis_hosts_all" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_subject", subject_id="")
    _refuses(conn, "not_exportable", exportable=False)
    _refuses(conn, "world_only", world_only=True)
    _refuses(conn, "trap_migration", trap_migration=True)
    _refuses(conn, "apis_mandatory", apis_mandatory=True)
    _refuses(conn, "no_choice", self_host=False, user_chooses=False)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", exportable="nonloss-secret")
    _refuses(conn, "dishonest_claim", self_host=1)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_vault_nonloss").fetchone()[0]
    assert count == 0
    assert "nonloss-secret" not in before
    assert "nonloss-unstored" not in before


def test_a_result_that_is_not_a_nonloss_writes_nothing() -> None:
    original = live.check_vault_nonloss
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "nonloss"
        return result

    live.check_vault_nonloss = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_vault_nonloss = original
    assert created["kind"] == "nonloss"
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_vault_nonloss
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_vault_nonloss = missing
    try:
        created = _store(conn)
    finally:
        live.check_vault_nonloss = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_vault_nonloss
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_vault_nonloss = noisy
    try:
        created = _store(conn)
    finally:
        live.check_vault_nonloss = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_vault_nonloss
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_vault_nonloss = missing
    try:
        created = _store(conn)
    finally:
        live.check_vault_nonloss = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_vault_nonloss
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_vault_nonloss = noisy
    try:
        created = _store(conn)
    finally:
        live.check_vault_nonloss = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_vault_nonloss
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_vault_nonloss = missing
    try:
        created = _store(conn)
    finally:
        live.check_vault_nonloss = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_vault_nonloss
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_vault_nonloss = noisy
    try:
        created = _store(conn)
    finally:
        live.check_vault_nonloss = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_vault_nonloss

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_vault_nonloss = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_vault_nonloss = original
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


def test_a_missing_subject_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["subject_id"]

    _swap(conn, missing)


def test_an_empty_subject_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["subject_id"] = ""

    _swap(conn, empty)


def test_a_subject_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("subject-1",), b"subject-1"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["subject_id"] = value

        _swap(conn, noisy)


def test_a_missing_portable_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["portable"]

    _swap(conn, missing)


def test_a_false_portable_bit_is_history_rewrite() -> None:
    conn = _private()

    def closed(result: dict[str, object]) -> None:
        result["portable"] = False

    _swap(conn, closed)


def test_a_portable_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["portable"] = value

        _swap(conn, noisy)


def test_a_missing_apis_host_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["apis_hosts_all"]

    _swap(conn, missing)


def test_a_true_apis_host_bit_is_history_rewrite() -> None:
    conn = _private()

    def hosted(result: dict[str, object]) -> None:
        result["apis_hosts_all"] = True

    _swap(conn, hosted)


def test_an_apis_host_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["apis_hosts_all"] = value

        _swap(conn, noisy)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "self_host",
        "user_chooses",
        "world_only",
        "trap_migration",
        "apis_mandatory",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    )
    for name in names:
        conn = _private()

        def named(result: dict[str, object], flag: str = name) -> None:
            result[flag] = True

        _swap(conn, named)


def test_an_exportable_bit_that_is_not_true_is_history_rewrite() -> None:
    for bad in (False, 0, 1, "yes", None):
        conn = _private()

        def closed(result: dict[str, object], value: object = bad) -> None:
            result["exportable"] = value

        _swap(conn, closed)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["world_only"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_vault_nonloss (
            kind, subject_id, portable, apis_hosts_all, readable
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
    omitted = live.store_vault_nonloss(
        conn,
        subject_id="subject-1",
    )
    _quiet(omitted)
    explicit = _store(
        conn,
        exportable=True,
        self_host=True,
        user_chooses=False,
        world_only=False,
        trap_migration=False,
        apis_mandatory=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    assert "nonloss-secret" not in before
    assert "nonloss-unstored" not in before


def test_a_different_portable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "vault_nonloss",
        "subject-1",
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


def test_a_different_apis_host_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "vault_nonloss",
        "subject-1",
        1,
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
        "vault_nonloss",
        "subject-1",
        1,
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


def test_a_whitespace_subject_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, subject_id=" ")
    _quiet(created, " ")
    again = _store(conn, subject_id=" ", exportable=True)
    _quiet(again, " ")
    assert _rows(conn) == [BLANK, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_subject_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(
        conn,
        subject_id="subject-2",
        self_host=True,
        user_chooses=False,
    )
    _quiet(created, "subject-2")
    again = _store(conn, subject_id="subject-2", routes_sol=False)
    _quiet(again, "subject-2")
    assert _rows(conn) == [ROW, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_subject_is_the_row() -> None:
    original = live.check_vault_nonloss
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["subject_id"] = "subject-2"
        return result

    live.check_vault_nonloss = marked
    try:
        seen = _store(conn)
        _quiet(seen, "subject-2")
    finally:
        live.check_vault_nonloss = original
    assert _rows(conn) == [OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_vault_nonloss
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "nonloss-secret"
        result["note"] = "nonloss-unstored"
        result["exportable"] = True
        result["self_host"] = False
        result["user_chooses"] = False
        result["world_only"] = False
        result["trap_migration"] = False
        result["apis_mandatory"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_vault_nonloss = leaked
    try:
        created = _store(conn)
        other = _store(conn, subject_id="subject-2", self_host=True)
    finally:
        live.check_vault_nonloss = original
    assert created["kind"] == "vault_nonloss"
    assert created["subject_id"] == "subject-1"
    assert created["portable"] is True
    assert created["apis_hosts_all"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["subject_id"] == "subject-2"
    assert other["portable"] is True
    assert other["apis_hosts_all"] is False
    assert other["stored"] is False
    assert _rows(conn) == [ROW, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "vault_nonloss" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_vault_nonloss SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_vault_nonloss")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_a_body_is_not_a_parameter() -> None:
    conn = _private()
    try:
        live.store_vault_nonloss(  # type: ignore[call-arg]
            conn,
            subject_id="subject-1",
            body="nonloss-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_subject_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_nonloss(conn, exportable=True)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("subject")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_nonloss(  # type: ignore[misc]
            conn,
            "subject-1",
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
        live.store_vault_nonloss(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
