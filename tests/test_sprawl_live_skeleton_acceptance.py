"""A skeleton acceptance is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_skeleton_acceptance as live  # noqa: E402
import sprawl_skeleton_acceptance as acceptance  # noqa: E402


class _Text(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "case",
    "accepted",
    "readable",
]

CASES = (
    "inspect_position",
    "valid_move",
    "compact_move_event",
    "resolve_inside_room",
    "boundary_updates_room",
    "valid_seed",
    "legal_grow",
    "inspect_portal",
    "portal_arrives",
    "room_card",
    "participants_card",
    "portals_card",
    "objects_card",
    "delta_read",
)

REASONED = (
    "out_of_bounds",
    "blocked_geometry",
    "invalid_seed",
    "growth_blocked",
    "expand_into_room",
    "contact_not_edge",
    "portal_incomplete",
    "portal_inactive",
)

INSPECT = (
    "skeleton_acceptance",
    "inspect_position",
    1,
    1,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-skeleton-acceptance-")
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
        "case": "inspect_position",
        "reason": None,
        "compact": True,
        "distinct": True,
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_skeleton_acceptance(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, "case", accepted, readable
            FROM live_skeleton_acceptance
            ORDER BY "case"
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except acceptance.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(result: dict[str, object], case: str = "inspect_position") -> None:
    assert result == {
        "accepted": True,
        "case": case,
    }
    assert type(result["case"]) is str
    assert type(result["accepted"]) is bool
    assert result["accepted"] is True
    assert "kind" not in result
    assert "reason" not in result
    assert "compact" not in result
    assert "distinct" not in result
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
    assert "acceptance-secret" not in rendered
    assert "acceptance-unstored" not in rendered
    assert "acceptance-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "acceptance-secret" not in dumped
    assert "acceptance-unstored" not in dumped
    assert "acceptance-subclass-print" not in dumped
    assert "case_missing" not in dumped
    assert "raw_dump" not in dumped
    assert "reason_missing" not in dumped
    assert "overlap_rejected" not in dumped
    assert "reason_not_distinct" not in dumped
    assert "portal_access_denied" not in dumped
    assert "case_unknown" not in dumped
    assert "out_of_bounds" not in dumped
    assert "blocked_geometry" not in dumped
    assert "invalid_seed" not in dumped
    assert "growth_blocked" not in dumped
    assert "expand_into_room" not in dumped
    assert "contact_not_edge" not in dumped
    assert "portal_incomplete" not in dumped
    assert "portal_inactive" not in dumped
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
    assert "compact" not in dumped
    assert "distinct" not in dumped
    assert "fee" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    for case in ("", " ", "\n", "\t", _Text(""), _Text(" "), _Text("\n")):
        _refuses(conn, "case_missing", case=case)
        _refuses(conn, "case_missing", case=case, compact=False)
    for case in (None, 0, True, b"inspect_position"):
        _refuses(conn, "case_missing", case=case)
        _refuses(conn, "case_missing", case=case, compact=False)
    for case in CASES:
        _refuses(conn, "raw_dump", case=case, compact=False)
        _refuses(conn, "raw_dump", case=_Text(case), compact=False)
    for case in REASONED:
        for reason in (None, "", " ", 0, True, b"blocked", _Text(" ")):
            _refuses(conn, "reason_missing", case=case, reason=reason)
            _refuses(
                conn,
                "reason_missing",
                case=case,
                reason=reason,
                compact=False,
            )
        _refuses(conn, case, case=case, reason="blocked")
        _refuses(conn, case, case=_Text(case), reason=_Text("blocked"))
        _refuses(conn, case, case=case, reason="blocked", compact=False)
    _refuses(conn, "overlap_rejected", case="overlap_state")
    _refuses(conn, "overlap_rejected", case=_Text("overlap_state"))
    _refuses(
        conn,
        "overlap_rejected",
        case="overlap_state",
        compact=False,
        distinct=False,
        reason="blocked",
    )
    _refuses(
        conn,
        "reason_not_distinct",
        case="portal_access_denied",
        distinct=False,
    )
    _refuses(
        conn,
        "reason_not_distinct",
        case="portal_access_denied",
        distinct=False,
        reason="denied",
        compact=False,
    )
    _refuses(
        conn,
        "reason_not_distinct",
        case=_Text("portal_access_denied"),
        distinct=False,
        reason=_Text("denied"),
    )
    for reason in (None, "", " ", 0, True, b"denied", _Text(" ")):
        _refuses(
            conn,
            "reason_missing",
            case="portal_access_denied",
            reason=reason,
        )
    _refuses(
        conn,
        "portal_access_denied",
        case="portal_access_denied",
        reason="denied",
    )
    _refuses(
        conn,
        "portal_access_denied",
        case="portal_access_denied",
        reason="denied",
        distinct=1,
    )
    _refuses(
        conn,
        "portal_access_denied",
        case=_Text("portal_access_denied"),
        reason=_Text("denied"),
    )
    for case in (
        " ".join(("inspect", "position")),
        "INSPECT_POSITION",
        "inspect_position ",
        "raw_dump",
        "acceptance-secret",
        _Text("snapshot"),
        _Text("inspect_position "),
    ):
        _refuses(conn, "case_unknown", case=case)
        _refuses(conn, "case_unknown", case=case, compact=False)
    for case in CASES:
        _refuses(conn, "history_rewrite", case=_Text(case))


def test_a_case_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _rows(conn) == [INSPECT]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [INSPECT]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_skeleton_acceptance)")
    ]
    assert columns == COLUMNS
    _stays_off(before)
    assert _tables(conn) == ["live_skeleton_acceptance"]


def test_each_case_is_another_row() -> None:
    conn = _private()
    seen = []
    for case in CASES:
        created = _store(conn, case=case)
        _claim(created, case)
        seen.append(("skeleton_acceptance", case, 1, 1))
        again = _store(conn, case=case)
        _claim(again, case)
    assert _rows(conn) == sorted(seen)
    before = _dump(conn)
    changes = conn.total_changes
    for case in CASES:
        _store(conn, case=case)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_compact_bit_the_check_accepts_is_the_same_row() -> None:
    conn = _private()
    created = _store(conn, compact=1)
    _claim(created)
    before = _dump(conn)
    changes = conn.total_changes
    for value in (True, 0, None, "true", _Text("acceptance-subclass-print")):
        again = _store(conn, compact=value)
        _claim(again)
    for value in (True, False, 0, None, "true", _Text("acceptance-subclass-print")):
        again = _store(conn, distinct=value)
        _claim(again)
    for value in (
        None,
        "",
        " ",
        "because",
        "acceptance-secret",
        0,
        _Text("acceptance-subclass-print"),
    ):
        again = _store(conn, reason=value)
        _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [INSPECT]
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
    assert _rows(conn) == [INSPECT]


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_skeleton_acceptance
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_skeleton_acceptance = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_acceptance = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_skeleton_acceptance_writes_nothing() -> None:
    original = live.check_skeleton_acceptance
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "skeleton_goal"
        return result

    live.check_skeleton_acceptance = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_acceptance = original
    assert created["kind"] == "skeleton_goal"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(conn) == [INSPECT]


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_skeleton_acceptance
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_skeleton_acceptance = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_acceptance = original
    assert "stored" not in created
    _claim(created)
    assert _rows(conn) == [INSPECT]


def test_a_stored_bit_that_is_false_still_records_the_row() -> None:
    original = live.check_skeleton_acceptance
    conn = _private()

    def clear(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = False
        return result

    live.check_skeleton_acceptance = clear
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_acceptance = original
    assert created["stored"] is False
    assert created["case"] == "inspect_position"
    assert created["accepted"] is True
    assert _rows(conn) == [INSPECT]


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_skeleton_acceptance
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_skeleton_acceptance = noisy
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_acceptance = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_still_records_the_row() -> None:
    original = live.check_skeleton_acceptance
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("readable", None)
        return result

    live.check_skeleton_acceptance = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_acceptance = original
    assert "readable" not in created
    _claim(created)
    assert _rows(conn) == [INSPECT]


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_skeleton_acceptance
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_skeleton_acceptance = noisy
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_acceptance = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_skeleton_acceptance

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_skeleton_acceptance = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_skeleton_acceptance = original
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
        result["kind"] = _KindName("skeleton_acceptance")

    _swap(conn, named)


def test_a_kind_subclass_that_is_not_the_acceptance_writes_nothing() -> None:
    original = live.check_skeleton_acceptance
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("skeleton_goal")
        return result

    live.check_skeleton_acceptance = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_acceptance = original
    assert created["kind"] == "skeleton_goal"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_case_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("case", None)

    _swap(conn, dropped)


def test_an_empty_case_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["case"] = ""

    _swap(conn, empty)


def test_a_case_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def number(result: dict[str, object]) -> None:
        result["case"] = 1

    _swap(conn, number)


def test_a_returned_case_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["case"] = _Text("inspect_position")

    _swap(conn, named)


def test_a_case_outside_the_set_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["case"] = "snapshot"

    _swap(conn, other)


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
        "reason",
        "compact",
        "distinct",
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


def test_a_reason_string_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["reason"] = "acceptance-secret"

    _swap(conn, named)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["holds_sol"] = 0

    _swap(conn, noisy)


def test_a_closed_flag_subclass_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["fee"] = _Text("acceptance-subclass-print")

    _swap(conn, named)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_skeleton_acceptance
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["reason"] = False
        result["compact"] = False
        result["distinct"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        result["fee"] = False
        return result

    live.check_skeleton_acceptance = marked
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_acceptance = original
    assert created["reason"] is False
    assert created["compact"] is False
    assert created["distinct"] is False
    assert created["holds_sol"] is False
    assert created["fee"] is False
    assert created["case"] == "inspect_position"
    assert created["accepted"] is True
    assert _rows(conn) == [INSPECT]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "reason" not in dumped
    assert "compact" not in dumped
    assert "distinct" not in dumped
    assert "fee" not in dumped
    assert "acceptance-secret" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_skeleton_acceptance (
            kind, "case", accepted, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_case_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, INSPECT)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    explicit = live.store_skeleton_acceptance(conn, **_fields())
    _claim(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [INSPECT]
    _stays_off(before)


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "skeleton_acceptance",
        "inspect_position",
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
        "skeleton_acceptance",
        "inspect_position",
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
    original = live.check_skeleton_acceptance
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "acceptance-secret"
        result["note"] = "acceptance-unstored"
        result["reason"] = False
        result["compact"] = False
        result["distinct"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        result["fee"] = False
        return result

    live.check_skeleton_acceptance = leaked
    try:
        created = _store(conn, case="valid_move")
        other = _store(conn, case="delta_read")
    finally:
        live.check_skeleton_acceptance = original
    assert created["case"] == "valid_move"
    assert created["accepted"] is True
    assert other["case"] == "delta_read"
    assert _rows(conn) == [
        ("skeleton_acceptance", "delta_read", 1, 1),
        ("skeleton_acceptance", "valid_move", 1, 1),
    ]
    dumped = _dump(conn)
    assert "acceptance-secret" not in dumped
    assert "acceptance-unstored" not in dumped
    assert "holds_sol" not in dumped
    assert "reason" not in dumped
    assert "compact" not in dumped
    assert "distinct" not in dumped
    assert "fee" not in dumped
    assert "skeleton_acceptance" in dumped


def test_a_rewritten_result_after_a_row_leaves_the_row() -> None:
    original = live.check_skeleton_acceptance
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes

    def denied(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepted"] = False
        result["fee"] = "acceptance-secret"
        return result

    live.check_skeleton_acceptance = denied
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_skeleton_acceptance = original
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [INSPECT]
    _stays_off(before)


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_skeleton_acceptance SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_skeleton_acceptance")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [INSPECT]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_skeleton_acceptance(  # type: ignore[call-arg]
            conn,
            **_fields(body="acceptance-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_skeleton_acceptance(  # type: ignore[call-arg]
            conn,
            **_fields(holds_sol=True),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("holds_sol")
    try:
        live.store_skeleton_acceptance(  # type: ignore[call-arg]
            conn,
            **_fields(fee="1"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("fee")
    try:
        live.store_skeleton_acceptance(  # type: ignore[call-arg]
            conn,
            **_fields(routes_sol=True),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("routes_sol")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_skeleton_acceptance(  # type: ignore[misc]
            conn,
            "inspect_position",
            None,
            True,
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
        live.store_skeleton_acceptance(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
