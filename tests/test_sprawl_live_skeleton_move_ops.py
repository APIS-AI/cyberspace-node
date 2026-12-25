"""A skeleton movement operation is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_skeleton_move_ops as live  # noqa: E402
import sprawl_skeleton_move_ops as ops  # noqa: E402


class _OperationName(str):
    pass


class _FormName(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "operation",
    "accepted",
    "readable",
]

OPERATIONS = (
    "inspect_state",
    "move_intent",
    "portal_intent",
    "reject_invalid",
    "resolve_room",
)


def _row(operation: str = "inspect_state") -> tuple:
    return (
        "skeleton_move_ops",
        operation,
        1,
        1,
    )


PAIR = _row()
OTHER = _row("move_intent")


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-skeleton-move-ops-")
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
    operation = overrides.get("operation", "inspect_state")
    if "form" in overrides:
        return live.store_skeleton_move_ops(
            conn,
            operation=operation,
            form=overrides["form"],
        )
    return live.store_skeleton_move_ops(conn, operation=operation)


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, operation, accepted, readable
            FROM live_skeleton_move_ops
            ORDER BY operation
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except ops.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(result: dict[str, object], operation: str = "inspect_state") -> None:
    assert result == {
        "accepted": True,
        "operation": operation,
    }
    assert type(result["operation"]) is str
    assert type(result["accepted"]) is bool
    assert result["accepted"] is True
    assert "kind" not in result
    assert "form" not in result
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
    assert "ops-secret" not in rendered
    assert "ops-unstored" not in rendered
    assert "ops-subclass-print" not in rendered
    assert "delta" not in rendered
    assert "absolute" not in rendered


def _stays_off(dumped: str) -> None:
    assert "ops-secret" not in dumped
    assert "ops-unstored" not in dumped
    assert "ops-subclass-print" not in dumped
    assert "op_missing" not in dumped
    assert "op_unknown" not in dumped
    assert "form_missing" not in dumped
    assert "form_mismatch" not in dumped
    assert "form_unknown" not in dumped
    assert "delta" not in dumped
    assert "absolute" not in dumped
    assert "warp" not in dumped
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


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "op_missing", operation="")
    _refuses(conn, "op_missing", operation=_OperationName(""))
    _refuses(conn, "op_unknown", operation=None)
    _refuses(conn, "op_unknown", operation=0)
    _refuses(conn, "op_unknown", operation=1)
    _refuses(conn, "op_unknown", operation=True)
    _refuses(conn, "op_unknown", operation=False)
    _refuses(conn, "op_unknown", operation=b"inspect_state")
    _refuses(conn, "op_unknown", operation=" ")
    _refuses(conn, "op_unknown", operation=" inspect_state")
    _refuses(conn, "op_unknown", operation="INSPECT_STATE")
    _refuses(conn, "op_unknown", operation="teleport")
    _refuses(conn, "op_unknown", operation="move")
    _refuses(conn, "op_unknown", operation="sol_payment")
    _refuses(conn, "op_unknown", operation="internal_economy")
    _refuses(conn, "op_unknown", operation="ops-secret")
    _refuses(conn, "op_unknown", operation="ops-unstored")
    _refuses(conn, "op_unknown", operation=_OperationName("ops-subclass-print"))
    _refuses(conn, "history_rewrite", operation=_OperationName("inspect_state"))
    _refuses(
        conn,
        "history_rewrite",
        operation=_OperationName("move_intent"),
        form="delta",
    )
    _refuses(conn, "form_missing", operation="move_intent")
    _refuses(conn, "form_missing", operation="move_intent", form=None)
    _refuses(conn, "form_missing", operation="portal_intent")
    _refuses(conn, "form_missing", operation="portal_intent", form=None)
    _refuses(conn, "form_mismatch", operation="move_intent", form="portal")
    _refuses(
        conn,
        "form_mismatch",
        operation="move_intent",
        form=_FormName("portal"),
    )
    _refuses(conn, "form_mismatch", operation="portal_intent", form="delta")
    _refuses(conn, "form_mismatch", operation="portal_intent", form="absolute")
    _refuses(conn, "form_unknown", operation="move_intent", form="warp")
    _refuses(conn, "form_unknown", operation="portal_intent", form="warp")
    _refuses(conn, "form_unknown", operation="move_intent", form="")
    _refuses(conn, "form_unknown", operation="move_intent", form=1)
    _refuses(conn, "form_unknown", operation="move_intent", form=True)


def test_an_operation_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _tables(conn) == ["live_skeleton_move_ops"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_skeleton_move_ops)")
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
        assert "form" not in lowered
    assert _rows(conn) == [PAIR]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    explicit = live.store_skeleton_move_ops(conn, operation="inspect_state")
    _claim(explicit)
    formed = _store(conn, form="delta")
    _claim(formed)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_the_operations_are_different_rows() -> None:
    conn = _private()
    calls = (
        ("inspect_state", None),
        ("resolve_room", "nope"),
        ("reject_invalid", "portal"),
        ("move_intent", "delta"),
        ("portal_intent", "portal"),
    )
    for operation, form in calls:
        if form is None:
            seen = _store(conn, operation=operation)
        else:
            seen = _store(conn, operation=operation, form=form)
        _claim(seen, operation)
        again = live.store_skeleton_move_ops(
            conn,
            operation=operation,
            form=form,
        )
        _claim(again, operation)
    absolute = _store(conn, operation="move_intent", form="absolute")
    _claim(absolute, "move_intent")
    assert _rows(conn) == [_row(operation) for operation in OPERATIONS]
    _stays_off(_dump(conn))


def test_a_string_subclass_form_still_records_the_operation() -> None:
    conn = _private()
    seen = _store(
        conn,
        operation="move_intent",
        form=_FormName("delta"),
    )
    _claim(seen, "move_intent")
    again = _store(conn, operation="move_intent", form="absolute")
    _claim(again, "move_intent")
    assert _rows(conn) == [_row("move_intent")]
    dumped = _dump(conn)
    assert "delta" not in dumped
    assert "absolute" not in dumped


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
    assert _rows(conn) == [PAIR]


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_skeleton_move_ops
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_skeleton_move_ops = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_move_ops = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_skeleton_move_ops_writes_nothing() -> None:
    original = live.check_skeleton_move_ops
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "skeleton_goal"
        return result

    live.check_skeleton_move_ops = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_move_ops = original
    assert created["kind"] == "skeleton_goal"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    created_conn = _private()
    created = _store(created_conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(created_conn) == [PAIR]


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_skeleton_move_ops
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_skeleton_move_ops = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_move_ops = original
    assert "stored" not in created
    _claim(created)
    assert _rows(conn) == [PAIR]


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_skeleton_move_ops
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_skeleton_move_ops = noisy
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_move_ops = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_still_records_the_row() -> None:
    original = live.check_skeleton_move_ops
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("readable", None)
        return result

    live.check_skeleton_move_ops = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_move_ops = original
    assert "readable" not in created
    _claim(created)
    assert _rows(conn) == [PAIR]


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_skeleton_move_ops
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_skeleton_move_ops = noisy
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_move_ops = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_skeleton_move_ops

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_skeleton_move_ops = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_skeleton_move_ops = original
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
        result["kind"] = _KindName("skeleton_move_ops")

    _swap(conn, marked)


def test_a_kind_subclass_that_is_not_the_operation_writes_nothing() -> None:
    original = live.check_skeleton_move_ops
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("skeleton_goal")
        return result

    live.check_skeleton_move_ops = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_move_ops = original
    assert created["kind"] == "skeleton_goal"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_operation_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["operation"]

    _swap(conn, missing)


def test_an_empty_operation_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["operation"] = ""

    _swap(conn, empty)


def test_an_operation_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["operation"] = 1

    _swap(conn, marked)


def test_a_returned_operation_subclass_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["operation"] = _OperationName("inspect_state")

    _swap(conn, marked)


def test_a_string_subclass_operation_is_history_rewrite() -> None:
    conn = _private()
    _refuses(conn, "history_rewrite", operation=_OperationName("inspect_state"))
    assert _tables(conn) == []


def test_an_operation_outside_the_set_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["operation"] = "teleport"

    _swap(conn, marked)


def test_a_missing_accepted_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["accepted"]

    _swap(conn, missing)


def test_a_false_accepted_bit_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["accepted"] = False

    _swap(conn, marked)


def test_an_accepted_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["accepted"] = 1

    _swap(conn, noisy)


def test_a_named_closed_flag_on_the_result_is_history_rewrite() -> None:
    names = (
        "form",
        "balance",
        "holds_sol",
        "writes_balance",
        "routes_sol",
        "internal_economy",
        "plugin_object_semantics",
    )
    for name in names:
        conn = _private()

        def named(result: dict[str, object], flag: str = name) -> None:
            result[flag] = True

        _swap(conn, named)


def test_a_form_string_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["form"] = "delta"

    _swap(conn, marked)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["holds_sol"] = 0

    _swap(conn, noisy)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_skeleton_move_ops
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["form"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        return result

    live.check_skeleton_move_ops = marked
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_move_ops = original
    assert created["form"] is False
    assert created["holds_sol"] is False
    assert created["operation"] == "inspect_state"
    assert created["accepted"] is True
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "balance" not in dumped
    assert "form" not in dumped
    assert "delta" not in dumped
    assert "ops-secret" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_skeleton_move_ops (
            kind, operation, accepted, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_operation_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PAIR)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    explicit = live.store_skeleton_move_ops(conn, operation="inspect_state")
    _claim(explicit)
    formed = _store(conn, form="delta")
    _claim(formed)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "skeleton_move_ops",
        "inspect_state",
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
        "skeleton_move_ops",
        "inspect_state",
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


def test_a_different_operation_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, operation="move_intent", form="delta")
    _claim(created, "move_intent")
    again = _store(conn, operation="move_intent", form="absolute")
    _claim(again, "move_intent")
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_returned_operation_is_the_row() -> None:
    original = live.check_skeleton_move_ops
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["operation"] = "portal_intent"
        return result

    live.check_skeleton_move_ops = marked
    try:
        seen = _store(conn)
        _claim(seen, "portal_intent")
    finally:
        live.check_skeleton_move_ops = original
    assert _rows(conn) == [_row("portal_intent")]
    _stays_off(_dump(conn))


def test_a_leaked_flag_stays_off_the_row() -> None:
    original = live.check_skeleton_move_ops
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "ops-secret"
        result["note"] = "ops-unstored"
        result["form"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        return result

    live.check_skeleton_move_ops = leaked
    try:
        created = _store(conn)
        other = _store(conn, operation="move_intent", form="delta")
    finally:
        live.check_skeleton_move_ops = original
    assert created["operation"] == "inspect_state"
    assert created["accepted"] is True
    assert other["operation"] == "move_intent"
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "skeleton_move_ops" in dumped
    assert "form" not in dumped
    assert "delta" not in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_skeleton_move_ops SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_skeleton_move_ops")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_skeleton_move_ops(  # type: ignore[call-arg]
            conn,
            operation="inspect_state",
            body="ops-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_skeleton_move_ops(  # type: ignore[call-arg]
            conn,
            operation="inspect_state",
            holds_sol=True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("holds_sol")
    try:
        live.store_skeleton_move_ops(  # type: ignore[call-arg]
            conn,
            operation="move_intent",
            form="delta",
            writes_balance=True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("writes_balance")
    try:
        live.store_skeleton_move_ops(  # type: ignore[call-arg]
            conn,
            operation="inspect_state",
            routes_sol=True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("routes_sol")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_skeleton_move_ops(conn, "inspect_state")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_skeleton_move_ops(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
