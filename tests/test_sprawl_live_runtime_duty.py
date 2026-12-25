"""A runtime duty is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_runtime_duty as live  # noqa: E402
import sprawl_runtime_duty as runtime_duty  # noqa: E402


class _Text(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "duty",
    "accepted",
    "readable",
]

DUTIES = (
    "session_login",
    "room_lifecycle",
    "participant_membership",
    "message_routing",
    "object_registration",
    "position_tracking",
    "artifact_registration",
    "artifact_lock",
    "room_archival",
)

NOT_RESPONSIBLE = (
    "rendering",
    "world_rules",
    "prompt_logic",
    "client_ux",
    "internal_balance",
    "stream_federation",
)

RETIRED = (
    "commerce_account",
    "commerce_credit",
    "commerce_transfer",
    "commerce_escrow",
)

LOGIN = (
    "runtime_duty",
    "session_login",
    1,
    1,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-runtime-duty-")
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


def _fields(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {"duty": "session_login"}
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_runtime_duty(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, duty, accepted, readable
            FROM live_runtime_duty
            ORDER BY duty
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except runtime_duty.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(result: dict[str, object], duty: str = "session_login") -> None:
    assert result == {"accepted": True, "duty": duty}
    assert type(result["duty"]) is str
    assert type(result["accepted"]) is bool
    assert result["accepted"] is True
    assert "kind" not in result
    assert "readable" not in result
    assert "stored" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "internal_economy" not in result
    assert "plugin_object_semantics" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "duty-secret" not in rendered
    assert "duty-unstored" not in rendered
    assert "duty-subclass-print" not in rendered


def _row(duty: str) -> tuple[object, ...]:
    return (
        "runtime_duty",
        duty,
        1,
        1,
    )


def _stays_off(dumped: str) -> None:
    assert "duty-secret" not in dumped
    assert "duty-unstored" not in dumped
    assert "duty-subclass-print" not in dumped
    assert "duty_missing" not in dumped
    assert "not_responsible" not in dumped
    assert "retired_ledger" not in dumped
    assert "duty_unknown" not in dumped
    assert "dishonest_claim" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "fee" not in dumped
    for name in NOT_RESPONSIBLE:
        assert name not in dumped
    for name in RETIRED:
        assert name not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "duty_missing", duty="")
    _refuses(conn, "duty_missing", duty=_Text(""))
    _refuses(conn, "duty_missing", duty=None)
    _refuses(conn, "duty_missing", duty=0)
    _refuses(conn, "duty_missing", duty=True)
    _refuses(conn, "duty_missing", duty=b"session_login")
    for name in NOT_RESPONSIBLE:
        _refuses(conn, "not_responsible", duty=name)
        _refuses(conn, "not_responsible", duty=_Text(name))
    for name in RETIRED:
        _refuses(conn, "retired_ledger", duty=name)
        _refuses(conn, "retired_ledger", duty=_Text(name))
    _refuses(conn, "duty_unknown", duty="Session_login")
    _refuses(conn, "duty_unknown", duty=" ")
    _refuses(conn, "duty_unknown", duty="session_login ")
    _refuses(conn, "duty_unknown", duty="relay")
    _refuses(conn, "duty_unknown", duty=_Text("relay"))
    _refuses(conn, "duty_unknown", duty=_Text(" "))


def test_a_duty_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _rows(conn) == [LOGIN]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [LOGIN]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_runtime_duty)")
    ]
    assert columns == COLUMNS
    _stays_off(before)
    assert _tables(conn) == ["live_runtime_duty"]


def test_each_duty_is_another_row() -> None:
    conn = _private()
    expected = []
    for duty in DUTIES:
        stored = _store(conn, duty=duty)
        _claim(stored, duty)
        expected.append(_row(duty))
    expected.sort(key=lambda row: row[1])
    assert _rows(conn) == expected
    assert len(expected) == 9
    before = _dump(conn)
    changes = conn.total_changes
    for duty in DUTIES:
        _store(conn, duty=duty)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == expected


def test_the_check_accepts_a_subclass_and_the_store_refuses_it() -> None:
    conn = _private()
    subclass = _Text("session_login")
    seen = runtime_duty.check_runtime_duty(duty=subclass)
    assert seen["accepted"] is True
    assert seen["duty"] == "session_login"
    assert type(seen["duty"]) is not str
    _refuses(conn, "history_rewrite", duty=subclass)
    assert _tables(conn) == []


def test_a_subclass_after_a_row_leaves_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", duty=_Text("session_login"))
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [LOGIN]


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    assert "dishonest_claim" not in _dump(conn)


def test_a_refusal_after_a_row_leaves_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    before = _dump(conn)
    changes = conn.total_changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [LOGIN]


def test_internal_balance_is_not_the_retired_ledger() -> None:
    conn = _private()
    _refuses(conn, "not_responsible", duty="internal_balance")
    _refuses(conn, "retired_ledger", duty="commerce_account")
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_runtime_duty
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_runtime_duty = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_duty = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_runtime_duty_writes_nothing() -> None:
    original = live.check_runtime_duty
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "runtime_login"
        return result

    live.check_runtime_duty = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_duty = original
    assert created["kind"] == "runtime_login"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(conn) == [LOGIN]


def test_a_plain_kind_on_the_result_is_the_same_row() -> None:
    original = live.check_runtime_duty
    conn = _private()

    def named(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "runtime_duty"
        return result

    live.check_runtime_duty = named
    try:
        created = _store(conn)
        again = _store(conn)
    finally:
        live.check_runtime_duty = original
    assert created["kind"] == "runtime_duty"
    assert created["duty"] == "session_login"
    assert again["duty"] == "session_login"
    assert _rows(conn) == [LOGIN]


def test_a_kind_subclass_of_runtime_duty_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _KindName("runtime_duty")

    _swap(conn, named)


def test_a_kind_subclass_of_another_word_writes_nothing() -> None:
    original = live.check_runtime_duty
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("runtime_login")
        return result

    live.check_runtime_duty = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_duty = original
    assert created["kind"] == "runtime_login"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_runtime_duty
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_runtime_duty = missing
    try:
        created = _store(conn)
    finally:
        live.check_runtime_duty = original
    assert "stored" not in created
    _claim(created)
    assert _rows(conn) == [LOGIN]


def test_a_stored_bit_that_is_false_still_records_the_row() -> None:
    original = live.check_runtime_duty
    conn = _private()

    def clear(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = False
        return result

    live.check_runtime_duty = clear
    try:
        created = _store(conn)
    finally:
        live.check_runtime_duty = original
    assert created["stored"] is False
    assert created["duty"] == "session_login"
    assert _rows(conn) == [LOGIN]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_runtime_duty)")
    ]
    assert "stored" not in columns


def test_a_missing_readable_bit_still_records_the_row() -> None:
    original = live.check_runtime_duty
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("readable", None)
        return result

    live.check_runtime_duty = missing
    try:
        created = _store(conn)
    finally:
        live.check_runtime_duty = original
    assert "readable" not in created
    _claim(created)
    assert _rows(conn) == [LOGIN]


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_runtime_duty
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_runtime_duty = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_duty = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_runtime_duty
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_runtime_duty = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_duty = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_runtime_duty

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_runtime_duty = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_runtime_duty = original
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


def test_a_missing_duty_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("duty", None)

    _swap(conn, missing)


def test_an_empty_duty_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["duty"] = ""

    _swap(conn, empty)


def test_a_duty_that_is_not_a_string_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["duty"] = 1

    _swap(conn, other)


def test_a_returned_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["duty"] = _Text("session_login")

    _swap(conn, named)


def test_a_returned_duty_outside_the_nine_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["duty"] = "rendering"

    _swap(conn, other)


def test_a_missing_accepted_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("accepted")

    _swap(conn, missing)


def test_an_accepted_bit_that_is_false_is_history_rewrite() -> None:
    conn = _private()

    def denied(result: dict[str, object]) -> None:
        result["accepted"] = False

    _swap(conn, denied)


def test_an_accepted_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["accepted"] = 1

    _swap(conn, noisy)


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["balance"] = "duty-secret"

    _swap(conn, named)


def test_a_sol_hold_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["holds_sol"] = True

    _swap(conn, named)


def test_a_written_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["writes_balance"] = True

    _swap(conn, named)


def test_a_routed_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["routes_sol"] = True

    _swap(conn, named)


def test_an_internal_economy_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["internal_economy"] = True

    _swap(conn, named)


def test_plugin_object_semantics_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["plugin_object_semantics"] = True

    _swap(conn, named)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["holds_sol"] = 0

    _swap(conn, noisy)


def test_a_closed_flag_subclass_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["balance"] = _Text("duty-subclass-print")

    _swap(conn, named)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_runtime_duty
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        for name in (
            "balance",
            "holds_sol",
            "writes_balance",
            "routes_sol",
            "internal_economy",
            "plugin_object_semantics",
        ):
            result[name] = False
        return result

    live.check_runtime_duty = marked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_duty = original
    assert created["holds_sol"] is False
    assert created["balance"] is False
    assert created["duty"] == "session_login"
    assert _rows(conn) == [LOGIN]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "balance" not in dumped
    assert "plugin_object_semantics" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_runtime_duty (
            kind, duty, accepted, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_duty_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, LOGIN)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def _planted_differs(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    _plant(conn, row)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [row]


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("runtime_duty", "session_login", 0, 1))


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("runtime_duty", "session_login", 1, 0))


def test_a_leaked_flag_stays_off_the_row() -> None:
    original = live.check_runtime_duty
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "duty-secret"
        result["note"] = "duty-unstored"
        result["balance"] = False
        result["holds_sol"] = False
        return result

    live.check_runtime_duty = leaked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_duty = original
    assert created["duty"] == "session_login"
    assert _rows(conn) == [LOGIN]
    dumped = _dump(conn)
    assert "duty-secret" not in dumped
    assert "duty-unstored" not in dumped
    assert "holds_sol" not in dumped
    assert "session_login" in dumped


def test_a_rewritten_result_after_a_row_leaves_the_row() -> None:
    original = live.check_runtime_duty
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes

    def denied(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepted"] = False
        result["holds_sol"] = "duty-secret"
        return result

    live.check_runtime_duty = denied
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_runtime_duty = original
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [LOGIN]
    _stays_off(before)


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_runtime_duty SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_runtime_duty")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [LOGIN]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_runtime_duty(  # type: ignore[call-arg]
            conn,
            **_fields(body="duty-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_runtime_duty(  # type: ignore[call-arg]
            conn,
            **_fields(holds_sol=True),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("holds_sol")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_runtime_duty(conn, "session_login")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_runtime_duty(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
