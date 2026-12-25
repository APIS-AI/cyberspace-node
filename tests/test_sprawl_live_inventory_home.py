"""An inventory home is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_inventory_home as home_check  # noqa: E402
import sprawl_live_inventory_home as live  # noqa: E402


COLUMNS = [
    "kind",
    "subject_id",
    "home_id",
    "canonical",
    "durable",
    "readable",
]

ROW = (
    "inventory_home",
    "subject-1",
    "home-1",
    1,
    1,
    1,
)
BLANK_SUBJECT = (
    "inventory_home",
    " ",
    "home-1",
    1,
    1,
    1,
)
BLANK_HOME = (
    "inventory_home",
    "subject-1",
    " ",
    1,
    1,
    1,
)
OTHER_HOME = (
    "inventory_home",
    "subject-1",
    "home-2",
    1,
    1,
    1,
)
OTHER_SUBJECT = (
    "inventory_home",
    "subject-2",
    "home-1",
    1,
    1,
    1,
)
STORED = [
    BLANK_SUBJECT,
    BLANK_HOME,
    ROW,
    OTHER_HOME,
    OTHER_SUBJECT,
]


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "subject_id": "subject-1",
        "home_id": "home-1",
        "world_default": False,
        "collapses_roles": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-inventory-home-")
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
    return live.store_inventory_home(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, subject_id, home_id, canonical, durable, readable
            FROM live_inventory_home
            ORDER BY subject_id, home_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except home_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    subject_id: str = "subject-1",
    home_id: str = "home-1",
) -> None:
    assert result == {
        "kind": "inventory_home",
        "readable": True,
        "stored": False,
        "canonical": True,
        "durable": True,
        "subject_id": subject_id,
        "home_id": home_id,
    }
    assert "world_default" not in result
    assert "collapses_roles" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "session_id" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "home-subject-secret" not in rendered
    assert "home-id-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "home-subject-secret" not in dumped
    assert "home-id-unstored" not in dumped
    assert "world_default" not in dumped
    assert "collapses_roles" not in dumped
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
    _refuses(conn, "bad_subject", subject_id="", home_id="", world_default=1)
    _refuses(conn, "bad_subject", subject_id=None)
    _refuses(conn, "bad_subject", subject_id=1)
    _refuses(conn, "bad_subject", subject_id=b"subject-1")
    _refuses(conn, "bad_home", home_id="")
    _refuses(conn, "bad_home", home_id=None)
    _refuses(conn, "bad_home", home_id=1)
    _refuses(conn, "bad_home", home_id=b"home-1")
    _refuses(conn, "bad_home", home_id="", world_default=True)
    _refuses(conn, "dishonest_claim", world_default=1)
    _refuses(conn, "dishonest_claim", world_default="home-subject-secret")
    _refuses(conn, "dishonest_claim", world_default=None)
    _refuses(conn, "dishonest_claim", collapses_roles="home-id-unstored")
    _refuses(conn, "dishonest_claim", collapses_roles=0)
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance="yes")
    _refuses(conn, "dishonest_claim", routes_sol=0)
    _refuses(conn, "world_default", world_default=True, collapses_roles=True)
    _refuses(conn, "collapsed_roles", collapses_roles=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def _record_each(conn: sqlite3.Connection) -> None:
    blank_subject = _store(conn, subject_id=" ")
    _quiet(blank_subject, " ")
    blank_home = _store(conn, home_id=" ")
    _quiet(blank_home, home_id=" ")
    other_home = _store(conn, home_id="home-2")
    _quiet(other_home, home_id="home-2")
    other_subject = _store(conn, subject_id="subject-2")
    _quiet(other_subject, "subject-2")


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_inventory_home"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_inventory_home)")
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
        assert "world" not in lowered
        assert "role" not in lowered
        assert "path" not in lowered
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        world_default=False,
        collapses_roles=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _record_each(conn)
    repeat = _store(conn, subject_id="subject-2", holds_sol=False, routes_sol=False)
    _quiet(repeat, "subject-2")
    blank_again = _store(conn, subject_id=" ", world_default=False)
    _quiet(blank_again, " ")
    home_again = _store(conn, home_id=" ", collapses_roles=False)
    _quiet(home_again, home_id=" ")
    _refuse_all(conn)
    assert _rows(conn) == STORED
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_inventory_home" in dumped
    assert "inventory_home" in dumped
    assert "subject-1" in dumped
    assert "subject-2" in dumped
    assert "home-1" in dumped
    assert "home-2" in dumped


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
    _refuses(conn, "bad_home", home_id="")
    _refuses(conn, "world_default", world_default=True)
    _refuses(conn, "collapsed_roles", collapses_roles=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", world_default="home-subject-secret")
    _refuses(conn, "dishonest_claim", collapses_roles="home-id-unstored")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_inventory_home").fetchone()[0]
    assert count == 0
    assert "home-subject-secret" not in before
    assert "home-id-unstored" not in before


def test_a_result_that_is_not_a_home_writes_nothing() -> None:
    original = live.check_inventory_home
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "home"
        return result

    live.check_inventory_home = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_inventory_home = original
    assert created["kind"] == "home"
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_inventory_home
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_inventory_home = missing
    try:
        created = _store(conn)
    finally:
        live.check_inventory_home = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_inventory_home
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_inventory_home = noisy
    try:
        created = _store(conn)
    finally:
        live.check_inventory_home = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_inventory_home
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_inventory_home = missing
    try:
        created = _store(conn)
    finally:
        live.check_inventory_home = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_inventory_home
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_inventory_home = noisy
    try:
        created = _store(conn)
    finally:
        live.check_inventory_home = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_inventory_home
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_inventory_home = missing
    try:
        created = _store(conn)
    finally:
        live.check_inventory_home = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_inventory_home
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_inventory_home = noisy
    try:
        created = _store(conn)
    finally:
        live.check_inventory_home = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_inventory_home

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_inventory_home = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_inventory_home = original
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


def test_a_missing_subject_before_a_false_canonical_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["subject_id"]
        result["canonical"] = False

    _swap(conn, missing)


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


def test_a_missing_canonical_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["canonical"]

    _swap(conn, missing)


def test_a_false_canonical_bit_is_history_rewrite() -> None:
    conn = _private()

    def local(result: dict[str, object]) -> None:
        result["canonical"] = False

    _swap(conn, local)


def test_a_canonical_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["canonical"] = value

        _swap(conn, noisy)


def test_a_missing_durable_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["durable"]

    _swap(conn, missing)


def test_a_false_durable_bit_is_history_rewrite() -> None:
    conn = _private()

    def fleeting(result: dict[str, object]) -> None:
        result["durable"] = False

    _swap(conn, fleeting)


def test_a_durable_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["durable"] = value

        _swap(conn, noisy)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "world_default",
        "collapses_roles",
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
        result["world_default"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_inventory_home (
            kind, subject_id, home_id, canonical, durable, readable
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
        world_default=False,
        collapses_roles=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    assert "home-subject-secret" not in before
    assert "home-id-unstored" not in before


def test_a_different_canonical_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "inventory_home",
        "subject-1",
        "home-1",
        0,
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


def test_a_different_durable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "inventory_home",
        "subject-1",
        "home-1",
        1,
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
        "inventory_home",
        "subject-1",
        "home-1",
        1,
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


def test_a_whitespace_subject_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, subject_id=" ")
    _quiet(created, " ")
    again = _store(conn, subject_id=" ", holds_sol=False)
    _quiet(again, " ")
    assert _rows(conn) == [BLANK_SUBJECT, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_whitespace_home_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, home_id=" ")
    _quiet(created, home_id=" ")
    again = _store(conn, home_id=" ", routes_sol=False)
    _quiet(again, home_id=" ")
    assert _rows(conn) == [BLANK_HOME, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_home_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, home_id="home-2")
    _quiet(created, home_id="home-2")
    again = _store(conn, home_id="home-2", world_default=False)
    _quiet(again, home_id="home-2")
    assert _rows(conn) == [ROW, OTHER_HOME]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_subject_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, subject_id="subject-2")
    _quiet(created, "subject-2")
    again = _store(conn, subject_id="subject-2", collapses_roles=False)
    _quiet(again, "subject-2")
    assert _rows(conn) == [ROW, OTHER_SUBJECT]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_subject_is_the_row() -> None:
    original = live.check_inventory_home
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["subject_id"] = "subject-2"
        return result

    live.check_inventory_home = marked
    try:
        seen = _store(conn)
        _quiet(seen, "subject-2")
    finally:
        live.check_inventory_home = original
    assert _rows(conn) == [OTHER_SUBJECT]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_home_is_the_row() -> None:
    original = live.check_inventory_home
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["home_id"] = "home-2"
        return result

    live.check_inventory_home = marked
    try:
        seen = _store(conn)
        _quiet(seen, home_id="home-2")
    finally:
        live.check_inventory_home = original
    assert _rows(conn) == [OTHER_HOME]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_inventory_home
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "home-subject-secret"
        result["note"] = "home-id-unstored"
        result["world_default"] = False
        result["collapses_roles"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_inventory_home = leaked
    try:
        created = _store(conn)
        other = _store(conn, subject_id="subject-2")
    finally:
        live.check_inventory_home = original
    assert created["kind"] == "inventory_home"
    assert created["subject_id"] == "subject-1"
    assert created["home_id"] == "home-1"
    assert created["canonical"] is True
    assert created["durable"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["subject_id"] == "subject-2"
    assert other["canonical"] is True
    assert other["stored"] is False
    assert _rows(conn) == [ROW, OTHER_SUBJECT]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "inventory_home" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_inventory_home SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_inventory_home")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_a_body_is_not_a_parameter() -> None:
    conn = _private()
    try:
        live.store_inventory_home(  # type: ignore[call-arg]
            conn,
            subject_id="subject-1",
            home_id="home-1",
            body="home-subject-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_subject_is_type_error() -> None:
    conn = _private()
    try:
        live.store_inventory_home(  # type: ignore[call-arg]
            conn,
            home_id="home-1",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("subject")
    assert _tables(conn) == []


def test_a_missing_home_is_type_error() -> None:
    conn = _private()
    try:
        live.store_inventory_home(  # type: ignore[call-arg]
            conn,
            subject_id="subject-1",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("home")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_inventory_home(  # type: ignore[misc]
            conn,
            "subject-1",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_inventory_home(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
