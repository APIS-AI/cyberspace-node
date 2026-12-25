"""A runtime commerce claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_runtime_commerce as live  # noqa: E402
import sprawl_runtime_commerce as runtime_commerce  # noqa: E402


class _Text(str):
    pass


class _KindName(str):
    pass


class _Bit(int):
    pass


COLUMNS = [
    "kind",
    "method",
    "current",
    "accepted",
    "readable",
]

NONE = (
    "runtime_commerce",
    "none",
    0,
    1,
    1,
)

_RETIRED = (
    "ensure_commerce_account",
    "credit_account",
    "transfer_between_accounts",
    "create_escrow",
    "release_escrow",
    "list_accounts",
    "list_transfers",
    "list_escrows",
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-runtime-commerce-")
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
    method = overrides.pop("method", "none")
    return live.store_runtime_commerce(conn, method=method)


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, method, current, accepted, readable
            FROM live_runtime_commerce
            ORDER BY method
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except runtime_commerce.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(result: dict[str, object]) -> None:
    assert result == {"accepted": True, "current": False}
    assert type(result["accepted"]) is bool
    assert type(result["current"]) is bool
    assert result["current"] is False
    assert "method" not in result
    assert "kind" not in result
    assert "readable" not in result
    assert "stored" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "internal_economy" not in result
    assert "plugin_object_semantics" not in result
    assert "fee" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "commerce-secret" not in rendered
    assert "commerce-unstored" not in rendered
    assert "commerce-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "commerce-secret" not in dumped
    assert "commerce-unstored" not in dumped
    assert "commerce-subclass-print" not in dumped
    assert "method_missing" not in dumped
    assert "retired_ledger" not in dumped
    assert "method_unknown" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "fee" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "stored" not in dumped
    assert "ensure_commerce_account" not in dumped
    assert "create_escrow" not in dumped
    assert "create_room" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "method_missing", method="")
    _refuses(conn, "method_missing", method=_Text(""))
    _refuses(conn, "method_missing", method=None)
    _refuses(conn, "method_missing", method=0)
    _refuses(conn, "method_missing", method=True)
    _refuses(conn, "method_missing", method=b"none")
    for name in _RETIRED:
        _refuses(conn, "retired_ledger", method=name)
        _refuses(conn, "retired_ledger", method=_Text(name))
    _refuses(conn, "method_unknown", method="create_room")
    _refuses(conn, "method_unknown", method=_Text("create_room"))
    _refuses(conn, "method_unknown", method="ensure_local_node_record")
    _refuses(conn, "method_unknown", method="None")
    _refuses(conn, "method_unknown", method="NONE")
    _refuses(conn, "method_unknown", method="none ")
    _refuses(conn, "method_unknown", method=" ")


def test_none_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _rows(conn) == [NONE]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [NONE]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_runtime_commerce)")
    ]
    assert columns == COLUMNS
    _stays_off(before)
    assert _tables(conn) == ["live_runtime_commerce"]


def test_a_string_subclass_of_none_is_the_plain_row() -> None:
    conn = _private()
    created = _store(conn, method=_Text("none"))
    _claim(created)
    assert "method" not in created
    assert _rows(conn) == [NONE]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, method=_Text("none"))
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []


def test_a_retired_name_is_not_method_unknown() -> None:
    conn = _private()
    _refuses(conn, "retired_ledger", method="create_escrow")
    assert _tables(conn) == []


def test_a_kind_that_is_not_runtime_commerce_writes_nothing() -> None:
    original = live.check_runtime_commerce
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "runtime_login"
        return result

    live.check_runtime_commerce = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_commerce = original
    assert created["kind"] == "runtime_login"
    assert created["current"] is False
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_runtime_commerce
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 7
        return result

    live.check_runtime_commerce = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_commerce = original
    assert created["kind"] == 7
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(conn) == [NONE]


def test_a_plain_kind_on_the_result_is_the_same_row() -> None:
    original = live.check_runtime_commerce
    conn = _private()

    def named(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "runtime_commerce"
        return result

    live.check_runtime_commerce = named
    try:
        created = _store(conn)
        again = _store(conn)
    finally:
        live.check_runtime_commerce = original
    assert created["kind"] == "runtime_commerce"
    assert type(created["kind"]) is str
    assert created["current"] is False
    assert again["current"] is False
    assert _rows(conn) == [NONE]


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_runtime_commerce

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_runtime_commerce = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_runtime_commerce = original
    assert _tables(conn) == []


def test_a_kind_subclass_of_runtime_commerce_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _KindName("runtime_commerce")

    _swap(conn, named)


def test_a_kind_subclass_of_another_word_writes_nothing() -> None:
    original = live.check_runtime_commerce
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("runtime_login")
        return result

    live.check_runtime_commerce = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_commerce = original
    assert created["kind"] == "runtime_login"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_method_on_the_result_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert "method" not in created
    assert _rows(conn) == [NONE]


def test_a_plain_method_of_none_on_the_result_is_the_same_row() -> None:
    original = live.check_runtime_commerce
    conn = _private()

    def named(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["method"] = "none"
        return result

    live.check_runtime_commerce = named
    try:
        created = _store(conn)
        again = _store(conn)
    finally:
        live.check_runtime_commerce = original
    assert created["method"] == "none"
    assert type(created["method"]) is str
    assert created["current"] is False
    assert again["method"] == "none"
    assert _rows(conn) == [NONE]


def test_a_missing_stored_bit_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    assert "stored" not in created
    assert _rows(conn) == [NONE]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_runtime_commerce)")
    ]
    assert "stored" not in columns


def test_a_stored_bit_that_is_false_still_records_the_row() -> None:
    original = live.check_runtime_commerce
    conn = _private()

    def unmarked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = False
        return result

    live.check_runtime_commerce = unmarked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_commerce = original
    assert created["stored"] is False
    assert created["current"] is False
    assert _rows(conn) == [NONE]
    assert "stored" not in _dump(conn)


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_runtime_commerce
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_runtime_commerce = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_commerce = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_runtime_commerce
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_runtime_commerce = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_commerce = original
    assert created["stored"] == 0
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


def test_a_method_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["method"] = 1

    _swap(conn, other)


def test_an_empty_method_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["method"] = ""

    _swap(conn, empty)


def test_a_returned_method_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["method"] = _Text("none")

    _swap(conn, named)


def test_changing_the_method_to_runtime_commerce_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["method"] = "runtime_commerce"

    _swap(conn, other)


def test_changing_the_method_to_another_word_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["method"] = "create_room"

    _swap(conn, other)


def test_a_missing_current_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("current")

    _swap(conn, missing)


def test_a_current_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["current"] = 0

    _swap(conn, noisy)


def test_a_current_bit_subclass_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["current"] = _Bit(0)

    _swap(conn, noisy)


def test_a_current_bit_that_is_true_is_history_rewrite() -> None:
    conn = _private()

    def current(result: dict[str, object]) -> None:
        result["current"] = True

    _swap(conn, current)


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
        result["balance"] = "commerce-secret"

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


def test_a_fee_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["fee"] = True

    _swap(conn, named)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["holds_sol"] = 0

    _swap(conn, noisy)


def test_a_closed_flag_subclass_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["balance"] = _Text("commerce-subclass-print")

    _swap(conn, named)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_runtime_commerce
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
            "fee",
        ):
            result[name] = False
        return result

    live.check_runtime_commerce = marked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_commerce = original
    assert created["holds_sol"] is False
    assert created["balance"] is False
    assert created["fee"] is False
    assert created["current"] is False
    assert "method" not in created
    assert _rows(conn) == [NONE]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "balance" not in dumped
    assert "fee" not in dumped


def test_extra_fields_on_the_result_stay_off_the_row() -> None:
    original = live.check_runtime_commerce
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "commerce-secret"
        result["note"] = "commerce-unstored"
        return result

    live.check_runtime_commerce = leaked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_commerce = original
    assert created["current"] is False
    assert created["secret"] == "commerce-secret"
    assert _rows(conn) == [NONE]
    dumped = _dump(conn)
    assert "commerce-secret" not in dumped
    assert "commerce-unstored" not in dumped
    assert "none" in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_runtime_commerce (
            kind, method, current, accepted, readable
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_method_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, NONE)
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
    _planted_differs(conn, ("runtime_commerce", "none", 0, 0, 1))


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("runtime_commerce", "none", 0, 1, 0))


def test_a_planted_current_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("runtime_commerce", "none", 1, 1, 1))


def test_a_rewritten_result_after_a_row_leaves_the_row() -> None:
    original = live.check_runtime_commerce
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes

    def denied(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepted"] = False
        result["current"] = True
        result["method"] = "runtime_commerce"
        result["holds_sol"] = "commerce-secret"
        return result

    live.check_runtime_commerce = denied
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_runtime_commerce = original
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [NONE]
    _stays_off(before)


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_runtime_commerce SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_runtime_commerce")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [NONE]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_runtime_commerce(  # type: ignore[call-arg]
            conn,
            method="none",
            holds_sol=True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("holds_sol")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_runtime_commerce(conn, "none")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_runtime_commerce(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
