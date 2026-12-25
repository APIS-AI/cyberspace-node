"""A skeleton movement validation is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_skeleton_move_validation as live  # noqa: E402
import sprawl_skeleton_move_validation as validation  # noqa: E402


class _OutcomeName(str):
    pass


class _ReasonName(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "outcome",
    "accepted",
    "readable",
]

REFUSALS = (
    ("out_of_bounds", "target exits node bounds"),
    ("blocked", "target enters blocked room or parcel geometry"),
    ("boundary_denied", "topology or access policy disallows the crossing"),
    (
        "portal_unusable",
        "portal is inactive, inaccessible, or incompletely placed",
    ),
    ("room_denied", "participant may not occupy the room"),
)

PAIR = (
    "skeleton_move_validation",
    "accepted",
    1,
    1,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-skeleton-move-validation-")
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
    outcome = overrides.get("outcome", "accepted")
    if "reason" in overrides:
        return live.store_skeleton_move_validation(
            conn,
            outcome=outcome,
            reason=overrides["reason"],
        )
    return live.store_skeleton_move_validation(conn, outcome=outcome)


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, outcome, accepted, readable
            FROM live_skeleton_move_validation
            ORDER BY outcome
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except validation.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(result: dict[str, object]) -> None:
    assert result == {
        "accepted": True,
        "outcome": "accepted",
    }
    assert type(result["outcome"]) is str
    assert type(result["accepted"]) is bool
    assert result["accepted"] is True
    assert "kind" not in result
    assert "reason" not in result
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
    assert "validation-secret" not in rendered
    assert "validation-unstored" not in rendered
    assert "validation-subclass-print" not in rendered
    assert "target exits node bounds" not in rendered


def _stays_off(dumped: str) -> None:
    assert "validation-secret" not in dumped
    assert "validation-unstored" not in dumped
    assert "validation-subclass-print" not in dumped
    assert "outcome_missing" not in dumped
    assert "outcome_unknown" not in dumped
    assert "reason_missing" not in dumped
    assert "reason_unexpected" not in dumped
    assert "out_of_bounds" not in dumped
    assert "blocked" not in dumped
    assert "boundary_denied" not in dumped
    assert "portal_unusable" not in dumped
    assert "room_denied" not in dumped
    assert "target exits node bounds" not in dumped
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
    assert "reason" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "outcome_missing", outcome="")
    _refuses(conn, "outcome_missing", outcome=_OutcomeName(""))
    _refuses(conn, "outcome_unknown", outcome=None)
    _refuses(conn, "outcome_unknown", outcome=0)
    _refuses(conn, "outcome_unknown", outcome=1)
    _refuses(conn, "outcome_unknown", outcome=True)
    _refuses(conn, "outcome_unknown", outcome=False)
    _refuses(conn, "outcome_unknown", outcome=b"accepted")
    _refuses(conn, "outcome_unknown", outcome=" ")
    _refuses(conn, "outcome_unknown", outcome=" accepted")
    _refuses(conn, "outcome_unknown", outcome="ACCEPTED")
    _refuses(conn, "outcome_unknown", outcome="teleported")
    _refuses(conn, "outcome_unknown", outcome="sol_payment")
    _refuses(conn, "outcome_unknown", outcome="internal_economy")
    _refuses(conn, "outcome_unknown", outcome="validation-secret")
    _refuses(conn, "outcome_unknown", outcome="validation-unstored")
    _refuses(
        conn,
        "outcome_unknown",
        outcome=_OutcomeName("validation-subclass-print"),
    )
    for outcome, reason in REFUSALS:
        _refuses(conn, outcome, outcome=outcome, reason=reason)
        _refuses(
            conn,
            outcome,
            outcome=_OutcomeName(outcome),
            reason=_ReasonName(reason),
        )
        _refuses(conn, "reason_missing", outcome=outcome)
        _refuses(conn, "reason_missing", outcome=outcome, reason=None)
        _refuses(conn, "reason_missing", outcome=outcome, reason="")
        _refuses(conn, "reason_missing", outcome=outcome, reason=_ReasonName(""))
    _refuses(
        conn,
        "reason_unexpected",
        outcome="accepted",
        reason="target exits node bounds",
    )
    _refuses(
        conn,
        "reason_unexpected",
        outcome="accepted",
        reason=_ReasonName("target exits node bounds"),
    )
    _refuses(conn, "reason_unexpected", outcome="accepted", reason=" ")
    _refuses(conn, "reason_unexpected", outcome="accepted", reason=1)
    _refuses(conn, "reason_unexpected", outcome="accepted", reason=True)


def test_an_outcome_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _tables(conn) == ["live_skeleton_move_validation"]
    names = [
        row[1]
        for row in conn.execute(
            "PRAGMA table_info(live_skeleton_move_validation)"
        )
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
        assert "reason" not in lowered
    assert _rows(conn) == [PAIR]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    explicit = live.store_skeleton_move_validation(conn, outcome="accepted")
    _claim(explicit)
    empty_reason = _store(conn, reason="")
    _claim(empty_reason)
    none_reason = _store(conn, reason=None)
    _claim(none_reason)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_string_subclass_outcome_records_the_plain_outcome() -> None:
    conn = _private()
    seen = _store(conn, outcome=_OutcomeName("accepted"))
    _claim(seen)
    again = _store(conn, outcome="accepted", reason=_ReasonName(""))
    _claim(again)
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    assert "target exits node bounds" not in dumped
    _stays_off(dumped)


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
    original = live.check_skeleton_move_validation
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_skeleton_move_validation = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_move_validation = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_skeleton_move_validation_writes_nothing() -> None:
    original = live.check_skeleton_move_validation
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "skeleton_goal"
        return result

    live.check_skeleton_move_validation = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_move_validation = original
    assert created["kind"] == "skeleton_goal"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    created_conn = _private()
    created = _store(created_conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(created_conn) == [PAIR]


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_skeleton_move_validation
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_skeleton_move_validation = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_move_validation = original
    assert "stored" not in created
    _claim(created)
    assert _rows(conn) == [PAIR]


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_skeleton_move_validation
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_skeleton_move_validation = noisy
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_move_validation = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_still_records_the_row() -> None:
    original = live.check_skeleton_move_validation
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("readable", None)
        return result

    live.check_skeleton_move_validation = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_move_validation = original
    assert "readable" not in created
    _claim(created)
    assert _rows(conn) == [PAIR]


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_skeleton_move_validation
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_skeleton_move_validation = noisy
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_move_validation = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_skeleton_move_validation

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_skeleton_move_validation = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_skeleton_move_validation = original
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
        result["kind"] = _KindName("skeleton_move_validation")

    _swap(conn, marked)


def test_a_kind_subclass_that_is_not_the_validation_writes_nothing() -> None:
    original = live.check_skeleton_move_validation
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("skeleton_goal")
        return result

    live.check_skeleton_move_validation = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_move_validation = original
    assert created["kind"] == "skeleton_goal"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_outcome_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["outcome"]

    _swap(conn, missing)


def test_an_empty_outcome_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["outcome"] = ""

    _swap(conn, empty)


def test_an_outcome_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["outcome"] = 1

    _swap(conn, marked)


def test_a_returned_outcome_subclass_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["outcome"] = _OutcomeName("accepted")

    _swap(conn, marked)


def test_an_outcome_outside_the_set_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["outcome"] = "out_of_bounds"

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
        "reason",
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


def test_a_reason_string_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["reason"] = "target exits node bounds"

    _swap(conn, marked)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["holds_sol"] = 0

    _swap(conn, noisy)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_skeleton_move_validation
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["reason"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        return result

    live.check_skeleton_move_validation = marked
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_move_validation = original
    assert created["reason"] is False
    assert created["holds_sol"] is False
    assert created["outcome"] == "accepted"
    assert created["accepted"] is True
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "balance" not in dumped
    assert "reason" not in dumped
    assert "validation-secret" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_skeleton_move_validation (
            kind, outcome, accepted, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_outcome_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PAIR)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    explicit = live.store_skeleton_move_validation(
        conn,
        outcome="accepted",
        reason="",
    )
    _claim(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "skeleton_move_validation",
        "accepted",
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
        "skeleton_move_validation",
        "accepted",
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


def test_a_leaked_flag_stays_off_the_row() -> None:
    original = live.check_skeleton_move_validation
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "validation-secret"
        result["note"] = "validation-unstored"
        result["reason"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        return result

    live.check_skeleton_move_validation = leaked
    try:
        created = _store(conn)
        other = _store(conn, reason="")
    finally:
        live.check_skeleton_move_validation = original
    assert created["outcome"] == "accepted"
    assert created["accepted"] is True
    assert other["outcome"] == "accepted"
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "skeleton_move_validation" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute(
            "UPDATE live_skeleton_move_validation SET readable = 0"
        )
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_skeleton_move_validation")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_skeleton_move_validation(  # type: ignore[call-arg]
            conn,
            outcome="accepted",
            body="validation-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_skeleton_move_validation(  # type: ignore[call-arg]
            conn,
            outcome="accepted",
            holds_sol=True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("holds_sol")
    try:
        live.store_skeleton_move_validation(  # type: ignore[call-arg]
            conn,
            outcome="accepted",
            writes_balance=True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("writes_balance")
    try:
        live.store_skeleton_move_validation(  # type: ignore[call-arg]
            conn,
            outcome="accepted",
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
        live.store_skeleton_move_validation(conn, "accepted")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_skeleton_move_validation(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
