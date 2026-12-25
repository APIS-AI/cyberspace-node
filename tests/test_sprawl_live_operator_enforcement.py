"""An operator enforcement claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_operator_enforcement as live  # noqa: E402
import sprawl_operator_enforcement as enforcement  # noqa: E402


class _Text(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "outcome",
    "may_stop_federation",
    "accepted",
    "readable",
]

OUTCOMES = (
    "warning",
    "delist",
    "node_ban",
    "identity_sanction",
    "group_sanction",
)

LATER = (
    "relay_operation",
    "moderation_abuse",
    "retention",
    "impersonation",
    "surname_misuse",
)

WARNING = (
    "operator_enforcement",
    "warning",
    0,
    1,
    1,
)

WARNING_STOP = (
    "operator_enforcement",
    "warning",
    1,
    1,
    1,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-operator-enforcement-")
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
    fields: dict[str, object] = {
        "outcome": "warning",
        "trust_manipulation": False,
        "future_term": "none",
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_operator_enforcement(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, outcome, may_stop_federation, accepted, readable
            FROM live_operator_enforcement
            ORDER BY outcome, may_stop_federation
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except enforcement.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(
    result: dict[str, object],
    outcome: str = "warning",
    *,
    stop: bool = False,
) -> None:
    assert result == {
        "accepted": True,
        "outcome": outcome,
        "may_stop_federation": stop,
    }
    assert type(result["outcome"]) is str
    assert type(result["accepted"]) is bool
    assert result["accepted"] is True
    assert type(result["may_stop_federation"]) is bool
    assert result["may_stop_federation"] is stop
    assert "kind" not in result
    assert "trust_manipulation" not in result
    assert "future_term" not in result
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
    assert "enforce-secret" not in rendered
    assert "enforce-unstored" not in rendered
    assert "enforce-subclass-print" not in rendered


def _row(outcome: str, stop: int = 0) -> tuple[object, ...]:
    return (
        "operator_enforcement",
        outcome,
        stop,
        1,
        1,
    )


def _stays_off(dumped: str) -> None:
    assert "enforce-secret" not in dumped
    assert "enforce-unstored" not in dumped
    assert "enforce-subclass-print" not in dumped
    assert "outcome_missing" not in dumped
    assert "future_missing" not in dumped
    assert "dishonest_claim" not in dumped
    assert "not_current" not in dumped
    assert "future_unknown" not in dumped
    assert "outcome_unknown" not in dumped
    assert "trust_manipulation" not in dumped
    assert "future_term" not in dumped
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
    for name in LATER:
        assert name not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "outcome_missing", outcome="")
    _refuses(conn, "outcome_missing", outcome="", future_term="")
    _refuses(conn, "outcome_missing", outcome="", trust_manipulation=None)
    _refuses(conn, "outcome_missing", outcome="", future_term="", trust_manipulation=None)
    _refuses(conn, "outcome_missing", outcome=None)
    _refuses(conn, "outcome_missing", outcome=0)
    _refuses(conn, "outcome_missing", outcome=True)
    _refuses(conn, "outcome_missing", outcome=b"warning")
    _refuses(conn, "outcome_missing", outcome=_Text("warning"))
    _refuses(conn, "outcome_missing", outcome=_Text(""))
    _refuses(conn, "outcome_missing", outcome=_Text(" "))
    _refuses(
        conn,
        "outcome_missing",
        outcome=_Text(""),
        future_term="relay_operation",
        trust_manipulation=True,
    )
    _refuses(conn, "future_missing", future_term="")
    _refuses(conn, "future_missing", future_term="", trust_manipulation=None)
    _refuses(conn, "future_missing", future_term=None)
    _refuses(conn, "future_missing", future_term=0)
    _refuses(conn, "future_missing", future_term=b"none")
    _refuses(conn, "future_missing", future_term=_Text("none"))
    _refuses(conn, "future_missing", future_term=_Text(""))
    _refuses(conn, "future_missing", future_term=_Text("relay_operation"))
    _refuses(conn, "dishonest_claim", trust_manipulation=None)
    _refuses(conn, "dishonest_claim", trust_manipulation=1)
    _refuses(conn, "dishonest_claim", trust_manipulation=0)
    _refuses(conn, "dishonest_claim", trust_manipulation="true")
    _refuses(conn, "dishonest_claim", trust_manipulation="True")
    _refuses(conn, "dishonest_claim", trust_manipulation=b"1")
    _refuses(conn, "dishonest_claim", trust_manipulation=_Text("False"))
    _refuses(
        conn,
        "dishonest_claim",
        future_term="relay_operation",
        trust_manipulation=None,
    )
    _refuses(
        conn,
        "dishonest_claim",
        outcome="suspend",
        trust_manipulation=1,
    )
    _refuses(conn, "dishonest_claim", outcome=" ", trust_manipulation=None)
    for name in LATER:
        _refuses(conn, "not_current", future_term=name, trust_manipulation=False)
        _refuses(conn, "not_current", future_term=name, trust_manipulation=True)
        _refuses(
            conn,
            "not_current",
            outcome="suspend",
            future_term=name,
            trust_manipulation=False,
        )
    _refuses(conn, "future_unknown", future_term="Relay_operation")
    _refuses(conn, "future_unknown", future_term="None")
    _refuses(conn, "future_unknown", future_term="later_term")
    _refuses(conn, "future_unknown", future_term=" ")
    _refuses(
        conn,
        "future_unknown",
        outcome="suspend",
        future_term="later_term",
    )
    _refuses(conn, "outcome_unknown", outcome="suspend")
    _refuses(conn, "outcome_unknown", outcome="WARNING")
    _refuses(conn, "outcome_unknown", outcome="warning ")
    _refuses(conn, "outcome_unknown", outcome=" ")
    _refuses(conn, "outcome_unknown", outcome="delist ", trust_manipulation=True)


def test_a_pair_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _rows(conn) == [WARNING]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [WARNING]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_operator_enforcement)")
    ]
    assert columns == COLUMNS
    _stays_off(before)
    assert _tables(conn) == ["live_operator_enforcement"]


def test_each_pair_is_another_row() -> None:
    conn = _private()
    expected = []
    for outcome in OUTCOMES:
        kept = _store(conn, outcome=outcome, trust_manipulation=False)
        _claim(kept, outcome, stop=False)
        stopped = _store(conn, outcome=outcome, trust_manipulation=True)
        _claim(stopped, outcome, stop=True)
        expected.append(_row(outcome, 0))
        expected.append(_row(outcome, 1))
    expected.sort(key=lambda row: (row[1], row[2]))
    assert _rows(conn) == expected
    assert len(expected) == 10
    before = _dump(conn)
    changes = conn.total_changes
    for outcome in OUTCOMES:
        _store(conn, outcome=outcome, trust_manipulation=False)
        _store(conn, outcome=outcome, trust_manipulation=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == expected


def test_a_different_federation_bit_is_another_row() -> None:
    conn = _private()
    first = _store(conn, trust_manipulation=False)
    _claim(first, stop=False)
    second = _store(conn, trust_manipulation=True)
    _claim(second, stop=True)
    assert _rows(conn) == [WARNING, WARNING_STOP]
    before = _dump(conn)
    changes = conn.total_changes
    _store(conn, trust_manipulation=False)
    _store(conn, trust_manipulation=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _stays_off(before)


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []


def test_a_refusal_after_a_row_leaves_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    before = _dump(conn)
    changes = conn.total_changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [WARNING]


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_operator_enforcement
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_operator_enforcement = other
    try:
        created = _store(conn)
    finally:
        live.check_operator_enforcement = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_operator_enforcement_writes_nothing() -> None:
    original = live.check_operator_enforcement
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "operator_standing"
        return result

    live.check_operator_enforcement = other
    try:
        created = _store(conn)
    finally:
        live.check_operator_enforcement = original
    assert created["kind"] == "operator_standing"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(conn) == [WARNING]


def test_a_plain_kind_on_the_result_is_the_same_row() -> None:
    original = live.check_operator_enforcement
    conn = _private()

    def named(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "operator_enforcement"
        return result

    live.check_operator_enforcement = named
    try:
        created = _store(conn)
        again = _store(conn, trust_manipulation=False)
    finally:
        live.check_operator_enforcement = original
    assert created["kind"] == "operator_enforcement"
    assert created["outcome"] == "warning"
    assert again["outcome"] == "warning"
    assert _rows(conn) == [WARNING]


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_operator_enforcement
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_operator_enforcement = missing
    try:
        created = _store(conn)
    finally:
        live.check_operator_enforcement = original
    assert "stored" not in created
    _claim(created)
    assert _rows(conn) == [WARNING]


def test_a_stored_bit_that_is_false_still_records_the_row() -> None:
    original = live.check_operator_enforcement
    conn = _private()

    def clear(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = False
        return result

    live.check_operator_enforcement = clear
    try:
        created = _store(conn)
    finally:
        live.check_operator_enforcement = original
    assert created["stored"] is False
    assert created["outcome"] == "warning"
    assert created["may_stop_federation"] is False
    assert _rows(conn) == [WARNING]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_operator_enforcement)")
    ]
    assert "stored" not in columns


def test_a_missing_readable_bit_still_records_the_row() -> None:
    original = live.check_operator_enforcement
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("readable", None)
        return result

    live.check_operator_enforcement = missing
    try:
        created = _store(conn)
    finally:
        live.check_operator_enforcement = original
    assert "readable" not in created
    _claim(created)
    assert _rows(conn) == [WARNING]


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_operator_enforcement
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_operator_enforcement = noisy
    try:
        created = _store(conn)
    finally:
        live.check_operator_enforcement = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_operator_enforcement

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_operator_enforcement = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_operator_enforcement = original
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


def test_a_kind_that_is_a_string_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _KindName("operator_enforcement")

    _swap(conn, named)


def test_a_kind_subclass_that_is_not_the_kind_writes_nothing() -> None:
    original = live.check_operator_enforcement
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("operator_standing")
        return result

    live.check_operator_enforcement = other
    try:
        created = _store(conn)
    finally:
        live.check_operator_enforcement = original
    assert created["kind"] == "operator_standing"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_outcome_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("outcome", None)

    _swap(conn, dropped)


def test_an_empty_outcome_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["outcome"] = ""

    _swap(conn, empty)


def test_an_outcome_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def number(result: dict[str, object]) -> None:
        result["outcome"] = 1

    _swap(conn, number)


def test_a_returned_outcome_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["outcome"] = _Text("warning")

    _swap(conn, named)


def test_an_outcome_outside_the_set_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["outcome"] = "suspend"

    _swap(conn, other)


def test_a_missing_federation_bit_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("may_stop_federation", None)

    _swap(conn, dropped)


def test_a_federation_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def number(result: dict[str, object]) -> None:
        result["may_stop_federation"] = 1

    _swap(conn, number)
    other = _private()

    def named(result: dict[str, object]) -> None:
        result["may_stop_federation"] = _Text("False")

    original = live.check_operator_enforcement

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        named(result)
        return result

    live.check_operator_enforcement = wrapped
    try:
        _refuses(other, "history_rewrite")
    finally:
        live.check_operator_enforcement = original
    assert _tables(other) == []


def test_a_false_federation_bit_records_zero() -> None:
    conn = _private()
    created = _store(conn, trust_manipulation=False)
    _claim(created, stop=False)
    assert created["may_stop_federation"] is False
    assert _rows(conn) == [WARNING]


def test_a_true_federation_bit_records_one() -> None:
    conn = _private()
    created = _store(conn, trust_manipulation=True)
    _claim(created, stop=True)
    assert created["may_stop_federation"] is True
    assert _rows(conn) == [WARNING_STOP]


def test_a_missing_accepted_bit_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    _swap(conn, dropped)


def test_a_false_accepted_bit_is_history_rewrite() -> None:
    conn = _private()

    def denied(result: dict[str, object]) -> None:
        result["accepted"] = False

    _swap(conn, denied)


def test_an_accepted_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def number(result: dict[str, object]) -> None:
        result["accepted"] = 1

    _swap(conn, number)


def test_a_named_closed_flag_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    for name in (
        "trust_manipulation",
        "future_term",
        "balance",
        "holds_sol",
        "writes_balance",
        "routes_sol",
        "internal_economy",
        "plugin_object_semantics",
        "fee",
    ):

        def present(result: dict[str, object], flag: str = name) -> None:
            result[flag] = True

        _swap(conn, present)


def test_a_future_string_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["future_term"] = "enforce-secret"

    _swap(conn, named)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["holds_sol"] = 0

    _swap(conn, noisy)


def test_a_closed_flag_subclass_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["fee"] = _Text("enforce-subclass-print")

    _swap(conn, named)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_operator_enforcement
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        for name in (
            "trust_manipulation",
            "future_term",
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

    live.check_operator_enforcement = marked
    try:
        created = _store(conn)
    finally:
        live.check_operator_enforcement = original
    assert created["trust_manipulation"] is False
    assert created["future_term"] is False
    assert created["holds_sol"] is False
    assert created["outcome"] == "warning"
    assert created["may_stop_federation"] is False
    assert _rows(conn) == [WARNING]
    dumped = _dump(conn)
    assert "trust_manipulation" not in dumped
    assert "future_term" not in dumped
    assert "holds_sol" not in dumped
    assert "fee" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_operator_enforcement (
            kind, outcome, may_stop_federation, accepted, readable
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_pair_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, WARNING)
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
    _planted_differs(conn, ("operator_enforcement", "warning", 0, 0, 1))


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("operator_enforcement", "warning", 0, 1, 0))


def test_a_planted_stop_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _plant(conn, ("operator_enforcement", "warning", 1, 1, 0))
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", trust_manipulation=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_leaked_flag_stays_off_the_row() -> None:
    original = live.check_operator_enforcement
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "enforce-secret"
        result["note"] = "enforce-unstored"
        result["trust_manipulation"] = False
        result["future_term"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["fee"] = False
        return result

    live.check_operator_enforcement = leaked
    try:
        created = _store(conn)
    finally:
        live.check_operator_enforcement = original
    assert created["outcome"] == "warning"
    assert created["may_stop_federation"] is False
    assert _rows(conn) == [WARNING]
    dumped = _dump(conn)
    assert "enforce-secret" not in dumped
    assert "enforce-unstored" not in dumped
    assert "trust_manipulation" not in dumped
    assert "warning" in dumped


def test_a_rewritten_result_after_a_row_leaves_the_row() -> None:
    original = live.check_operator_enforcement
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes

    def denied(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepted"] = False
        result["fee"] = "enforce-secret"
        return result

    live.check_operator_enforcement = denied
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_operator_enforcement = original
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [WARNING]
    _stays_off(before)


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_operator_enforcement SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_operator_enforcement")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [WARNING]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_operator_enforcement(  # type: ignore[call-arg]
            conn,
            **_fields(body="enforce-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_operator_enforcement(  # type: ignore[call-arg]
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
        live.store_operator_enforcement(  # type: ignore[misc]
            conn,
            "warning",
            False,
            "none",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_operator_enforcement(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
