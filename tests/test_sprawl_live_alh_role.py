"""An ALH role is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_alh_role as role_check  # noqa: E402
import sprawl_live_alh_role as live  # noqa: E402


class _SubjectName(str):
    pass


COLUMNS = [
    "kind",
    "subject_id",
    "execution_contract",
    "hardware_agnostic",
    "readable",
]

PAIR = (
    "alh_role",
    "subject-1",
    1,
    1,
    1,
)
BLANK = (
    "alh_role",
    " ",
    1,
    1,
    1,
)
LEAD = (
    "alh_role",
    " subject-1",
    1,
    1,
    1,
)
OTHER = (
    "alh_role",
    "subject-2",
    1,
    1,
    1,
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "subject_id": "subject-1",
        "world_engine": False,
        "marketplace": False,
        "hardware_locked": False,
        "outside_contract": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-alh-role-")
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
    return live.store_alh_role(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, subject_id, execution_contract, hardware_agnostic,
                readable
            FROM live_alh_role
            ORDER BY subject_id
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


def _quiet(result: dict[str, object], subject_id: str = "subject-1") -> None:
    assert result == {
        "kind": "alh_role",
        "readable": True,
        "stored": False,
        "execution_contract": True,
        "world_engine": False,
        "marketplace": False,
        "hardware_agnostic": True,
        "subject_id": subject_id,
    }
    assert type(result["execution_contract"]) is bool
    assert type(result["hardware_agnostic"]) is bool
    assert type(result["world_engine"]) is bool
    assert type(result["marketplace"]) is bool
    assert "hardware_locked" not in result
    assert "outside_contract" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "role-secret" not in rendered
    assert "role-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "role-secret" not in dumped
    assert "role-unstored" not in dumped
    assert "world_engine" not in dumped
    assert "marketplace" not in dumped
    assert "hardware_locked" not in dumped
    assert "outside_contract" not in dumped
    assert "bad_subject" not in dumped
    assert "dishonest_claim" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_subject", subject_id="")
    _refuses(conn, "bad_subject", subject_id=None)
    _refuses(conn, "bad_subject", subject_id=1)
    _refuses(conn, "bad_subject", subject_id=True)
    _refuses(conn, "bad_subject", subject_id=False)
    _refuses(conn, "bad_subject", subject_id=b"subject-1")
    _refuses(conn, "bad_subject", subject_id=_SubjectName(""))
    _refuses(conn, "world_engine", world_engine=True)
    _refuses(conn, "marketplace", marketplace=True)
    _refuses(conn, "hardware_locked", hardware_locked=True)
    _refuses(conn, "outside_contract", outside_contract=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", world_engine=1)
    _refuses(conn, "dishonest_claim", world_engine=None)
    _refuses(conn, "dishonest_claim", world_engine="role-secret")
    _refuses(conn, "dishonest_claim", marketplace=0)
    _refuses(conn, "dishonest_claim", marketplace="no")
    _refuses(conn, "dishonest_claim", hardware_locked=1)
    _refuses(conn, "dishonest_claim", hardware_locked="role-unstored")
    _refuses(conn, "dishonest_claim", outside_contract=0)
    _refuses(conn, "dishonest_claim", outside_contract="role-secret")
    _refuses(conn, "dishonest_claim", holds_sol=0)
    _refuses(conn, "dishonest_claim", writes_balance="no")
    _refuses(conn, "dishonest_claim", routes_sol="role-unstored")
    _refuses(conn, "bad_subject", subject_id="", world_engine=True)
    _refuses(conn, "world_engine", world_engine=True, marketplace=True)
    _refuses(conn, "marketplace", marketplace=True, hardware_locked=True)
    _refuses(conn, "hardware_locked", hardware_locked=True, outside_contract=True)
    _refuses(conn, "outside_contract", outside_contract=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "history_rewrite", subject_id=_SubjectName("subject-1"))


def test_a_claim_records_the_role_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_alh_role"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_alh_role)")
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
        assert "pending" not in lowered
        assert "sol" not in lowered
        assert "route" not in lowered
        assert "host" not in lowered
        assert "transfer" not in lowered
        assert "owner" not in lowered
        assert "sight" not in lowered
        assert "count" not in lowered
        assert "ids" not in lowered
        assert "home" not in lowered
        assert "presence" not in lowered
        assert "group" not in lowered
        assert "fog" not in lowered
        assert "render" not in lowered
        assert "law" not in lowered
        assert "plugin" not in lowered
        assert "world" not in lowered
        assert "market" not in lowered
        assert "engine" not in lowered
        assert "lock" not in lowered
        assert "outside" not in lowered
    assert _rows(conn) == [PAIR]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        world_engine=False,
        marketplace=False,
        hardware_locked=False,
        outside_contract=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_alh_role(
        conn,
        subject_id="subject-1",
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_false_flag_does_not_change_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        world_engine=False,
        marketplace=False,
        hardware_locked=False,
        outside_contract=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(again)
    assert "hardware_locked" not in again
    assert "outside_contract" not in again
    assert again["execution_contract"] is True
    assert again["hardware_agnostic"] is True
    assert again["world_engine"] is False
    assert again["marketplace"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_the_subject_is_another_row() -> None:
    conn = _private()
    pair = _store(conn)
    _quiet(pair)
    blank = _store(conn, subject_id=" ")
    _quiet(blank, subject_id=" ")
    lead = _store(conn, subject_id=" subject-1")
    _quiet(lead, subject_id=" subject-1")
    other = _store(conn, subject_id="subject-2")
    _quiet(other, subject_id="subject-2")
    again = _store(
        conn,
        world_engine=False,
        marketplace=False,
        hardware_locked=False,
        outside_contract=False,
    )
    _quiet(again)
    assert _rows(conn) == [
        BLANK,
        LEAD,
        PAIR,
        OTHER,
    ]
    _stays_off(_dump(conn))


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []


def test_a_refusal_after_a_row_leaves_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_alh_role
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_alh_role = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_role = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_alh_role
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_alh_role = noisy
    try:
        created = _store(conn)
    finally:
        live.check_alh_role = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_an_alh_role_writes_nothing() -> None:
    original = live.check_alh_role
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "zone_overlay"
        return result

    live.check_alh_role = other
    try:
        created = _store(conn)
    finally:
        live.check_alh_role = original
    assert created["kind"] == "zone_overlay"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_alh_role
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_alh_role = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_role = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_alh_role
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_alh_role = noisy
    try:
        created = _store(conn)
    finally:
        live.check_alh_role = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_alh_role
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_alh_role = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_role = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_alh_role
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_alh_role = noisy
    try:
        created = _store(conn)
    finally:
        live.check_alh_role = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_alh_role

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_alh_role = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_alh_role = original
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
    for bad in (None, 1, True, ("subject-1",), b"subject-1", _SubjectName("subject-1")):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["subject_id"] = value

        _swap(conn, noisy)


def test_a_missing_contract_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["execution_contract"]

    _swap(conn, missing)


def test_a_contract_that_is_not_true_is_history_rewrite() -> None:
    for bad in (False, 1, None, "role-secret"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["execution_contract"] = value

        _swap(conn, noisy)


def test_a_missing_hardware_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["hardware_agnostic"]

    _swap(conn, missing)


def test_a_hardware_bit_that_is_not_true_is_history_rewrite() -> None:
    for bad in (False, 1, None, "role-unstored"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["hardware_agnostic"] = value

        _swap(conn, noisy)


def test_a_true_world_engine_is_history_rewrite() -> None:
    conn = _private()

    def engine(result: dict[str, object]) -> None:
        result["world_engine"] = True

    _swap(conn, engine)


def test_a_true_marketplace_is_history_rewrite() -> None:
    conn = _private()

    def market(result: dict[str, object]) -> None:
        result["marketplace"] = True

    _swap(conn, market)


def test_a_true_balance_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["balance"] = True

    _swap(conn, funded)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "world_engine",
        "marketplace",
        "hardware_locked",
        "outside_contract",
        "balance",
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
        result["marketplace"] = 0

    _swap(conn, noisy)


def test_a_missing_world_engine_still_records_the_row() -> None:
    original = live.check_alh_role
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["world_engine"]
        return result

    live.check_alh_role = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_role = original
    assert "world_engine" not in created
    assert created["kind"] == "alh_role"
    assert created["subject_id"] == "subject-1"
    assert created["execution_contract"] is True
    assert created["hardware_agnostic"] is True
    assert created["marketplace"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    assert "world_engine" not in _dump(conn)


def test_a_missing_marketplace_still_records_the_row() -> None:
    original = live.check_alh_role
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["marketplace"]
        return result

    live.check_alh_role = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_role = original
    assert "marketplace" not in created
    assert created["world_engine"] is False
    assert created["execution_contract"] is True
    assert created["hardware_agnostic"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    assert "marketplace" not in _dump(conn)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_alh_role (
            kind, subject_id, execution_contract, hardware_agnostic, readable
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PAIR)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    omitted = live.store_alh_role(
        conn,
        subject_id="subject-1",
    )
    _quiet(omitted)
    explicit = _store(
        conn,
        world_engine=False,
        hardware_locked=False,
        holds_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "alh_role",
        "subject-1",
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


def test_a_planted_contract_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "alh_role",
        "subject-1",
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


def test_a_planted_hardware_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "alh_role",
        "subject-1",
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


def test_a_whitespace_subject_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, subject_id=" ")
    _quiet(created, subject_id=" ")
    again = _store(conn, subject_id=" ", holds_sol=False)
    _quiet(again, subject_id=" ")
    assert _rows(conn) == [BLANK, PAIR]
    _stays_off(_dump(conn))


def test_a_spaced_subject_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, subject_id=" subject-1")
    _quiet(created, subject_id=" subject-1")
    again = _store(conn, subject_id=" subject-1", routes_sol=False)
    _quiet(again, subject_id=" subject-1")
    assert _rows(conn) == [LEAD, PAIR]
    _stays_off(_dump(conn))


def test_a_different_subject_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, subject_id="subject-2")
    _quiet(created, subject_id="subject-2")
    again = _store(
        conn,
        subject_id="subject-2",
        world_engine=False,
        outside_contract=False,
    )
    _quiet(again, subject_id="subject-2")
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_returned_subject_is_the_row() -> None:
    original = live.check_alh_role
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["subject_id"] = "subject-2"
        return result

    live.check_alh_role = marked
    try:
        seen = _store(conn)
        _quiet(seen, subject_id="subject-2")
    finally:
        live.check_alh_role = original
    assert _rows(conn) == [OTHER]
    _stays_off(_dump(conn))


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_alh_role
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "role-secret"
        result["note"] = "role-unstored"
        result["world_engine"] = False
        result["marketplace"] = False
        result["hardware_locked"] = False
        result["outside_contract"] = False
        result["execution_contract"] = True
        result["hardware_agnostic"] = True
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_alh_role = leaked
    try:
        created = _store(conn)
        other = _store(conn, subject_id="subject-2")
    finally:
        live.check_alh_role = original
    assert created["kind"] == "alh_role"
    assert created["subject_id"] == "subject-1"
    assert created["execution_contract"] is True
    assert created["hardware_agnostic"] is True
    assert created["world_engine"] is False
    assert created["marketplace"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["subject_id"] == "subject-2"
    assert other["stored"] is False
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "alh_role" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_alh_role SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_alh_role")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_note_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_alh_role(  # type: ignore[call-arg]
            conn,
            subject_id="subject-1",
            body="role-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_subject_is_type_error() -> None:
    conn = _private()
    try:
        live.store_alh_role(  # type: ignore[call-arg]
            conn,
            world_engine=False,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("subject")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_alh_role(  # type: ignore[misc]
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
        live.store_alh_role(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
