"""A skeleton portal result is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_skeleton_portal_result as live  # noqa: E402
import sprawl_skeleton_portal_result as portal_result  # noqa: E402


class _Text(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "operation",
    "accepted",
    "readable",
    "usable",
    "destination_room",
    "destination_anchor",
    "source_portal",
    "destination_portal",
    "rule_applied",
]

PAIR = (
    "skeleton_portal_result",
    "create_pair",
    1,
    1,
    0,
    None,
    None,
    None,
    None,
    None,
)

PLACED = (
    "skeleton_portal_result",
    "place_end",
    1,
    1,
    0,
    None,
    None,
    None,
    None,
    None,
)

PLACED_USABLE = (
    "skeleton_portal_result",
    "place_end",
    1,
    1,
    1,
    None,
    None,
    None,
    None,
    None,
)

INSPECT = (
    "skeleton_portal_result",
    "inspect_room_portals",
    1,
    1,
    None,
    None,
    None,
    None,
    None,
    None,
)

TRAVERSE = (
    "skeleton_portal_result",
    "traverse",
    1,
    1,
    None,
    "room-b",
    "anchor-b",
    "portal-a",
    "portal-b",
    0,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-skeleton-portal-result-")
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
    fields: dict[str, object] = {"operation": "create_pair"}
    fields.update(overrides)
    return fields


def _traverse(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "operation": "traverse",
        "destination_room": "room-b",
        "destination_anchor": "anchor-b",
        "source_portal": "portal-a",
        "destination_portal": "portal-b",
        "rule_applied": False,
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_skeleton_portal_result(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, operation, accepted, readable, usable,
                   destination_room, destination_anchor, source_portal,
                   destination_portal, rule_applied
            FROM live_skeleton_portal_result
            ORDER BY operation,
                     ifnull(usable, 2),
                     ifnull(destination_room, ''),
                     ifnull(destination_anchor, ''),
                     ifnull(source_portal, ''),
                     ifnull(destination_portal, ''),
                     ifnull(rule_applied, 2)
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except portal_result.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(
    result: dict[str, object],
    operation: str = "create_pair",
    *,
    usable: bool | None = False,
    traverse: bool = False,
) -> None:
    expected: dict[str, object] = {"accepted": True, "operation": operation}
    if usable is not None:
        expected["usable"] = usable
    if traverse:
        expected["destination_room"] = "room-b"
        expected["destination_anchor"] = "anchor-b"
        expected["source_portal"] = "portal-a"
        expected["destination_portal"] = "portal-b"
        expected["rule_applied"] = False
    assert result == expected
    assert type(result["operation"]) is str
    assert type(result["accepted"]) is bool
    assert result["accepted"] is True
    assert "kind" not in result
    assert "both_ends_placed" not in result
    assert "fee" not in result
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
    assert "result-secret" not in rendered
    assert "result-unstored" not in rendered
    assert "result-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "result-secret" not in dumped
    assert "result-unstored" not in dumped
    assert "result-subclass-print" not in dumped
    assert "economy_refused" not in dumped
    assert "answer_missing" not in dumped
    assert "op_unknown" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "lamport" not in dumped
    assert "signature" not in dumped
    assert "private_key" not in dumped
    assert "solana" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "economy_refused", fee="1")
    _refuses(conn, "economy_refused", fee="")
    _refuses(conn, "economy_refused", fee=0)
    _refuses(conn, "economy_refused", operation="no-such-op", fee="balance")
    _refuses(conn, "op_unknown", operation="")
    _refuses(conn, "op_unknown", operation=" ")
    _refuses(conn, "op_unknown", operation="Create_pair")
    _refuses(conn, "op_unknown", operation="teleport")
    _refuses(conn, "op_unknown", operation=1)
    _refuses(conn, "answer_missing", **_traverse(destination_room=""))
    _refuses(conn, "answer_missing", **_traverse(destination_room=None))
    _refuses(conn, "answer_missing", **_traverse(rule_applied=None))
    _refuses(conn, "answer_missing", **_traverse(rule_applied=1))
    _refuses(conn, "answer_missing", **_traverse(rule_applied=0))
    _refuses(conn, "answer_missing", operation="traverse")


def test_a_result_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(
        conn,
        destination_room="result-secret",
        both_ends_placed=True,
        rule_applied=True,
    )
    _claim(created)
    assert _tables(conn) == ["live_skeleton_portal_result"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_skeleton_portal_result)")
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
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, both_ends_placed=True, destination_room="result-unstored")
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_each_returned_shape_is_its_own_row() -> None:
    conn = _private()
    created = _store(conn, destination_room=_Text("result-subclass-print"))
    _claim(created)
    placed = _store(conn, operation="place_end", destination_room="result-secret")
    _claim(placed, "place_end")
    usable = _store(conn, operation="place_end", both_ends_placed=True)
    assert usable == {"accepted": True, "operation": "place_end", "usable": True}
    assert type(usable["usable"]) is bool
    same_place = _store(conn, operation="place_end", both_ends_placed=1)
    _claim(same_place, "place_end")
    inspected = _store(
        conn,
        operation="inspect_room_portals",
        destination_room="result-secret",
        both_ends_placed="result-unstored",
    )
    _claim(inspected, "inspect_room_portals", usable=None)
    updated = _store(conn, operation="update_access")
    _claim(updated, "update_access", usable=None)
    rejected = _store(conn, operation="reject_invalid")
    _claim(rejected, "reject_invalid", usable=None)
    crossed = live.store_skeleton_portal_result(conn, **_traverse())
    _claim(crossed, "traverse", usable=None, traverse=True)
    ruled = live.store_skeleton_portal_result(
        conn, **_traverse(rule_applied=True, both_ends_placed=False)
    )
    assert ruled["rule_applied"] is True
    assert type(ruled["rule_applied"]) is bool
    spaced = live.store_skeleton_portal_result(
        conn, **_traverse(destination_room=" ")
    )
    assert spaced["destination_room"] == " "
    assert _rows(conn) == [
        PAIR,
        INSPECT,
        PLACED,
        PLACED_USABLE,
        (
            "skeleton_portal_result",
            "reject_invalid",
            1,
            1,
            None,
            None,
            None,
            None,
            None,
            None,
        ),
        (
            "skeleton_portal_result",
            "traverse",
            1,
            1,
            None,
            " ",
            "anchor-b",
            "portal-a",
            "portal-b",
            0,
        ),
        TRAVERSE,
        (
            "skeleton_portal_result",
            "traverse",
            1,
            1,
            None,
            "room-b",
            "anchor-b",
            "portal-a",
            "portal-b",
            1,
        ),
        (
            "skeleton_portal_result",
            "update_access",
            1,
            1,
            None,
            None,
            None,
            None,
            None,
            None,
        ),
    ]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "skeleton_portal_result" in dumped


def test_a_string_subclass_operation_is_history_rewrite() -> None:
    conn = _private()
    _refuses(conn, "history_rewrite", operation=_Text("create_pair"))
    _refuses(conn, "history_rewrite", operation=_Text("inspect_room_portals"))
    _refuses(conn, "history_rewrite", operation=_Text("place_end"))
    _refuses(
        conn,
        "history_rewrite",
        **_traverse(operation=_Text("traverse")),
    )
    _refuses(
        conn,
        "history_rewrite",
        **_traverse(destination_room=_Text("room-b")),
    )
    _refuses(conn, "op_unknown", operation=_Text("teleport"))
    _refuses(conn, "op_unknown", operation=_Text(""))
    assert _tables(conn) == []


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
    _refuses(conn, "history_rewrite", operation=_Text("create_pair"))
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_skeleton_portal_result
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_skeleton_portal_result = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_portal_result = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_skeleton_portal_result_writes_nothing() -> None:
    original = live.check_skeleton_portal_result
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "skeleton_portal"
        return result

    live.check_skeleton_portal_result = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_portal_result = original
    assert created["kind"] == "skeleton_portal"
    assert _tables(conn) == []


def test_a_kind_subclass_is_history_rewrite() -> None:
    original = live.check_skeleton_portal_result
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("skeleton_portal_result")
        return result

    live.check_skeleton_portal_result = other
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_skeleton_portal_result = original
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(conn) == [PAIR]


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_skeleton_portal_result
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_skeleton_portal_result = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_portal_result = original
    assert "stored" not in created
    _claim(created)
    assert _rows(conn) == [PAIR]


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_skeleton_portal_result
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_skeleton_portal_result = noisy
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_portal_result = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_stored_bit_that_is_true_is_history_rewrite() -> None:
    original = live.check_skeleton_portal_result
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_skeleton_portal_result = marked
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_skeleton_portal_result = original
    assert _tables(conn) == []


def test_a_missing_readable_bit_still_records_the_row() -> None:
    original = live.check_skeleton_portal_result
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("readable", None)
        return result

    live.check_skeleton_portal_result = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_portal_result = original
    assert "readable" not in created
    _claim(created)
    assert _rows(conn) == [PAIR]


def test_a_readable_bit_that_is_false_is_history_rewrite() -> None:
    original = live.check_skeleton_portal_result
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_skeleton_portal_result = marked
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_skeleton_portal_result = original
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_skeleton_portal_result
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_skeleton_portal_result = noisy
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_portal_result = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def test_a_named_closed_flag_on_the_result_is_history_rewrite() -> None:
    names = (
        "both_ends_placed",
        "fee",
        "balance",
        "holds_sol",
        "writes_balance",
        "routes_sol",
        "internal_economy",
        "plugin_object_semantics",
        "destination_room",
        "rule_applied",
        "usable",
    )
    original = live.check_skeleton_portal_result
    for name in names:
        conn = _private()

        def named(result_name: str = name, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            if result_name == "usable" and result.get("operation") == "create_pair":
                result["destination_room"] = "result-secret"
            else:
                result[result_name] = True
            return result

        live.check_skeleton_portal_result = named
        try:
            if name == "usable":
                _refuses(
                    conn,
                    "history_rewrite",
                    operation="inspect_room_portals",
                )
            else:
                _refuses(conn, "history_rewrite")
        finally:
            live.check_skeleton_portal_result = original
        assert _tables(conn) == []


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_skeleton_portal_result
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["both_ends_placed"] = False
        result["fee"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        result["destination_room"] = False
        result["destination_anchor"] = False
        result["source_portal"] = False
        result["destination_portal"] = False
        result["rule_applied"] = False
        return result

    live.check_skeleton_portal_result = marked
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_portal_result = original
    assert created["fee"] is False
    assert created["usable"] is False
    assert created["operation"] == "create_pair"
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "fee" not in dumped


def test_a_usable_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    original = live.check_skeleton_portal_result
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["usable"] = 0
        return result

    live.check_skeleton_portal_result = noisy
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_skeleton_portal_result = original
    assert _tables(conn) == []


def test_a_missing_usable_bit_on_place_end_is_history_rewrite() -> None:
    original = live.check_skeleton_portal_result
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("usable", None)
        return result

    live.check_skeleton_portal_result = missing
    try:
        _refuses(conn, "history_rewrite", operation="place_end")
    finally:
        live.check_skeleton_portal_result = original
    assert _tables(conn) == []


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_skeleton_portal_result (
            kind, operation, accepted, readable, usable,
            destination_room, destination_anchor, source_portal,
            destination_portal, rule_applied
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_result_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PAIR)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, destination_room="result-secret")
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "skeleton_portal_result",
        "create_pair",
        0,
        1,
        0,
        None,
        None,
        None,
        None,
        None,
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
        "skeleton_portal_result",
        "create_pair",
        1,
        0,
        0,
        None,
        None,
        None,
        None,
        None,
    )
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_leaked_flag_stays_off_the_row() -> None:
    original = live.check_skeleton_portal_result
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "result-secret"
        result["note"] = "result-unstored"
        result["both_ends_placed"] = False
        result["fee"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        return result

    live.check_skeleton_portal_result = leaked
    try:
        created = _store(conn, destination_room="result-subclass-print")
        other = _store(conn, rule_applied="result-secret")
    finally:
        live.check_skeleton_portal_result = original
    assert created["operation"] == "create_pair"
    assert created["accepted"] is True
    assert other["usable"] is False
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "skeleton_portal_result" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_skeleton_portal_result SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_skeleton_portal_result")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_skeleton_portal_result(  # type: ignore[call-arg]
            conn,
            **_fields(body="result-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_skeleton_portal_result(  # type: ignore[call-arg]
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
        live.store_skeleton_portal_result(conn, "create_pair")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_skeleton_portal_result(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
