"""A shard open question is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_shard_open as live  # noqa: E402
import sprawl_shard_open as open_check  # noqa: E402


class _QuestionName(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "question",
    "open",
    "readable",
]


def _row(question: str = "sharing") -> tuple:
    return (
        "shard_open",
        question,
        1,
        1,
    )


PAIR = _row()
SIGN = _row("signing")
GPU = _row("gpu_class")
PART = _row("partial_render")


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "question": "sharing",
        "enabled": False,
        "used_for_budget": False,
        "in_scope": False,
        "schema_locked": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-shard-open-")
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
    return live.store_shard_open(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, question, open, readable
            FROM live_shard_open
            ORDER BY question
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except open_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], question: str = "sharing") -> None:
    assert result == {
        "kind": "shard_open",
        "readable": True,
        "stored": False,
        "open": True,
        "question": question,
    }
    assert type(result["question"]) is str
    assert type(result["open"]) is bool
    assert result["open"] is True
    assert "enabled" not in result
    assert "used_for_budget" not in result
    assert "in_scope" not in result
    assert "schema_locked" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "open-secret" not in rendered
    assert "open-unstored" not in rendered
    assert "open-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "open-secret" not in dumped
    assert "open-unstored" not in dumped
    assert "open-subclass-print" not in dumped
    assert "enabled" not in dumped
    assert "used_for_budget" not in dumped
    assert "in_scope" not in dumped
    assert "schema_locked" not in dumped
    assert "bad_question" not in dumped
    assert "sharing_on" not in dumped
    assert "signing_on" not in dumped
    assert "closed_question" not in dumped
    assert "class_budget" not in dumped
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
    _refuses(conn, "bad_question", question="")
    _refuses(conn, "bad_question", question=None)
    _refuses(conn, "bad_question", question=1)
    _refuses(conn, "bad_question", question=True)
    _refuses(conn, "bad_question", question=False)
    _refuses(conn, "bad_question", question=b"sharing")
    _refuses(conn, "bad_question", question=" ")
    _refuses(conn, "bad_question", question=" sharing")
    _refuses(conn, "bad_question", question="SHARING")
    _refuses(conn, "bad_question", question="Sharing")
    _refuses(conn, "bad_question", question="budget")
    _refuses(conn, "bad_question", question=_QuestionName(""))
    _refuses(conn, "bad_question", question=_QuestionName("open-subclass-print"))
    _refuses(conn, "history_rewrite", question=_QuestionName("sharing"))
    _refuses(conn, "sharing_on", enabled=True)
    _refuses(conn, "signing_on", question="signing", enabled=True)
    _refuses(conn, "closed_question", question="gpu_class", enabled=True)
    _refuses(conn, "closed_question", question="partial_render", enabled=True)
    _refuses(conn, "schema_locked", schema_locked=True)
    _refuses(conn, "class_budget", question="gpu_class", used_for_budget=True)
    _refuses(conn, "in_scope", question="partial_render", in_scope=True)
    _refuses(conn, "dishonest_claim", enabled=1)
    _refuses(conn, "dishonest_claim", enabled=None)
    _refuses(conn, "dishonest_claim", enabled="open-secret")
    _refuses(conn, "dishonest_claim", used_for_budget="yes")
    _refuses(conn, "dishonest_claim", in_scope=None)
    _refuses(conn, "dishonest_claim", in_scope="open-unstored")
    _refuses(conn, "dishonest_claim", schema_locked=0)
    _refuses(conn, "dishonest_claim", schema_locked="open-subclass-print")
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance="yes")
    _refuses(conn, "dishonest_claim", routes_sol=None)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "bad_question", question="", holds_sol=True)
    _refuses(conn, "sharing_on", enabled=True, holds_sol=True)
    _refuses(conn, "schema_locked", schema_locked=True, used_for_budget=True)
    _refuses(conn, "class_budget", used_for_budget=True, in_scope=True)
    _refuses(conn, "signing_on", question="signing", enabled=True, routes_sol=True)


def test_an_open_question_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_shard_open"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_shard_open)")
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
        assert "hold" not in lowered
        assert "public" not in lowered
    assert _rows(conn) == [PAIR]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        enabled=False,
        used_for_budget=False,
        in_scope=False,
        schema_locked=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_shard_open(conn, question="sharing")
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_the_questions_are_different_rows() -> None:
    conn = _private()
    pair = _store(conn)
    _quiet(pair)
    signing = _store(conn, question="signing")
    _quiet(signing, question="signing")
    gpu = _store(conn, question="gpu_class", enabled=False)
    _quiet(gpu, question="gpu_class")
    partial = _store(conn, question="partial_render", in_scope=False)
    _quiet(partial, question="partial_render")
    again = _store(conn, schema_locked=False, holds_sol=False)
    _quiet(again)
    assert _rows(conn) == [
        GPU,
        PART,
        PAIR,
        SIGN,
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


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_shard_open
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_shard_open = other
    try:
        created = _store(conn)
    finally:
        live.check_shard_open = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_shard_open_writes_nothing() -> None:
    original = live.check_shard_open
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "shard_economy"
        return result

    live.check_shard_open = other
    try:
        created = _store(conn)
    finally:
        live.check_shard_open = original
    assert created["kind"] == "shard_economy"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_shard_open
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_shard_open = missing
    try:
        created = _store(conn)
    finally:
        live.check_shard_open = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_shard_open
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_shard_open = noisy
    try:
        created = _store(conn)
    finally:
        live.check_shard_open = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_shard_open
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_shard_open = missing
    try:
        created = _store(conn)
    finally:
        live.check_shard_open = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_shard_open
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_shard_open = noisy
    try:
        created = _store(conn)
    finally:
        live.check_shard_open = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_shard_open

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_shard_open = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_shard_open = original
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

    def marked(result: dict[str, object]) -> None:
        result["kind"] = _KindName("shard_open")

    _swap(conn, marked)


def test_a_missing_question_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["question"]

    _swap(conn, missing)


def test_an_empty_question_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["question"] = ""

    _swap(conn, empty)


def test_a_question_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["question"] = 1

    _swap(conn, marked)


def test_a_returned_question_subclass_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["question"] = _QuestionName("sharing")

    _swap(conn, marked)


def test_a_question_outside_the_four_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["question"] = "budget"

    _swap(conn, marked)


def test_a_spaced_question_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["question"] = " "

    _swap(conn, marked)


def test_a_case_different_question_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["question"] = "SHARING"

    _swap(conn, marked)


def test_a_string_subclass_question_is_history_rewrite() -> None:
    conn = _private()
    _refuses(conn, "history_rewrite", question=_QuestionName("sharing"))
    assert _tables(conn) == []


def test_a_missing_open_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["open"]

    _swap(conn, missing)


def test_a_false_open_bit_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["open"] = False

    _swap(conn, marked)


def test_an_open_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["open"] = 1

    _swap(conn, noisy)


def test_a_true_balance_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["balance"] = True

    _swap(conn, funded)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "enabled",
        "used_for_budget",
        "in_scope",
        "schema_locked",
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
        result["enabled"] = 0

    _swap(conn, noisy)


def test_an_enabled_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["enabled"] = True

    _swap(conn, marked)


def test_a_budget_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["used_for_budget"] = "open-secret"

    _swap(conn, marked)


def test_an_in_scope_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["in_scope"] = True

    _swap(conn, marked)


def test_a_schema_locked_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["schema_locked"] = True

    _swap(conn, marked)


def test_a_missing_enabled_bit_still_records_the_row() -> None:
    original = live.check_shard_open
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("enabled", None)
        return result

    live.check_shard_open = missing
    try:
        created = _store(conn, enabled=False)
    finally:
        live.check_shard_open = original
    assert "enabled" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "enabled" not in _dump(conn)


def test_a_missing_used_for_budget_still_records_the_row() -> None:
    original = live.check_shard_open
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("used_for_budget", None)
        return result

    live.check_shard_open = missing
    try:
        created = _store(conn, used_for_budget=False)
    finally:
        live.check_shard_open = original
    assert "used_for_budget" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "used_for_budget" not in _dump(conn)


def test_a_missing_in_scope_still_records_the_row() -> None:
    original = live.check_shard_open
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("in_scope", None)
        return result

    live.check_shard_open = missing
    try:
        created = _store(conn, in_scope=False)
    finally:
        live.check_shard_open = original
    assert "in_scope" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "in_scope" not in _dump(conn)


def test_a_missing_schema_locked_still_records_the_row() -> None:
    original = live.check_shard_open
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("schema_locked", None)
        return result

    live.check_shard_open = missing
    try:
        created = _store(conn, schema_locked=False)
    finally:
        live.check_shard_open = original
    assert "schema_locked" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "schema_locked" not in _dump(conn)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_shard_open
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["enabled"] = False
        result["used_for_budget"] = False
        result["in_scope"] = False
        result["schema_locked"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_shard_open = marked
    try:
        created = _store(conn, enabled=False)
    finally:
        live.check_shard_open = original
    assert created["enabled"] is False
    assert created["used_for_budget"] is False
    assert created["in_scope"] is False
    assert created["schema_locked"] is False
    assert created["question"] == "sharing"
    assert created["open"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    assert "enabled" not in dumped
    assert "used_for_budget" not in dumped
    assert "in_scope" not in dumped
    assert "schema_locked" not in dumped
    assert "open-secret" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_shard_open (
            kind, question, open, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_question_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PAIR)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, enabled=False)
    _quiet(again)
    omitted = live.store_shard_open(conn, question="sharing")
    _quiet(omitted)
    explicit = _store(conn, schema_locked=False, routes_sol=False)
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_planted_open_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "shard_open",
        "sharing",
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


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "shard_open",
        "sharing",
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


def test_signing_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, question="signing")
    _quiet(created, question="signing")
    again = _store(conn, question="signing", holds_sol=False)
    _quiet(again, question="signing")
    assert _rows(conn) == [PAIR, SIGN]
    _stays_off(_dump(conn))


def test_gpu_class_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, question="gpu_class")
    _quiet(created, question="gpu_class")
    again = _store(conn, question="gpu_class", used_for_budget=False)
    _quiet(again, question="gpu_class")
    assert _rows(conn) == [GPU, PAIR]
    _stays_off(_dump(conn))


def test_partial_render_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, question="partial_render")
    _quiet(created, question="partial_render")
    again = _store(conn, question="partial_render", in_scope=False)
    _quiet(again, question="partial_render")
    assert _rows(conn) == [PART, PAIR]
    _stays_off(_dump(conn))


def test_a_returned_question_is_the_row() -> None:
    original = live.check_shard_open
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["question"] = "signing"
        return result

    live.check_shard_open = marked
    try:
        seen = _store(conn)
        _quiet(seen, question="signing")
    finally:
        live.check_shard_open = original
    assert _rows(conn) == [SIGN]
    _stays_off(_dump(conn))


def test_a_leaked_flag_stays_off_the_row() -> None:
    original = live.check_shard_open
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "open-secret"
        result["note"] = "open-unstored"
        result["enabled"] = False
        result["used_for_budget"] = False
        result["in_scope"] = False
        result["schema_locked"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_shard_open = leaked
    try:
        created = _store(conn)
        other = _store(conn, question="signing")
    finally:
        live.check_shard_open = original
    assert created["kind"] == "shard_open"
    assert created["question"] == "sharing"
    assert created["open"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["question"] == "signing"
    assert other["stored"] is False
    assert _rows(conn) == [PAIR, SIGN]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "shard_open" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_shard_open SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_shard_open")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_shard_open(  # type: ignore[call-arg]
            conn,
            question="sharing",
            body="open-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_shard_open(conn, "sharing")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_shard_open(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
