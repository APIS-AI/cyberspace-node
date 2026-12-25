"""A runtime room action is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_runtime_room as live  # noqa: E402
import sprawl_runtime_room as runtime_room  # noqa: E402


class _Text(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "action",
    "status",
    "accepted",
    "readable",
]

OPEN_ACTIONS = ("create", "join", "leave", "complete")
OPEN_STATUSES = ("active", "complete")

CREATE = (
    "runtime_room",
    "create",
    "active",
    1,
    1,
)

ARCHIVE = (
    "runtime_room",
    "archive",
    "",
    1,
    1,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-runtime-room-")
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
        "action": "create",
        "status": "active",
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_runtime_room(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, action, status, accepted, readable
            FROM live_runtime_room
            ORDER BY action, status
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except runtime_room.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(
    result: dict[str, object],
    action: str = "create",
    status: str = "active",
) -> None:
    if action == "archive":
        assert result == {
            "accepted": True,
            "action": "archive",
            "stored": False,
        }
        assert "status" not in result
    else:
        assert result == {
            "accepted": True,
            "action": action,
            "status": status,
            "stored": False,
        }
        assert type(result["status"]) is str
    assert type(result["action"]) is str
    assert type(result["accepted"]) is bool
    assert type(result["stored"]) is bool
    assert result["accepted"] is True
    assert result["stored"] is False
    assert "kind" not in result
    assert "readable" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "internal_economy" not in result
    assert "plugin_object_semantics" not in result
    assert "fee" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "room-secret" not in rendered
    assert "room-unstored" not in rendered
    assert "room-subclass-print" not in rendered


def _row(action: str, status: str) -> tuple[object, ...]:
    return (
        "runtime_room",
        action,
        status,
        1,
        1,
    )


def _stays_off(dumped: str) -> None:
    assert "room-secret" not in dumped
    assert "room-unstored" not in dumped
    assert "room-subclass-print" not in dumped
    assert "action_missing" not in dumped
    assert "status_missing" not in dumped
    assert "action_unknown" not in dumped
    assert "status_unknown" not in dumped
    assert "silent_delete" not in dumped
    assert "archive_before_complete" not in dumped
    assert "room_closed" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "fee" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "silent_delete" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "action_missing", action="", status="active")
    _refuses(conn, "action_missing", action=_Text(""), status="active")
    _refuses(conn, "action_missing", action="", status="")
    _refuses(conn, "action_missing", action=None, status="active")
    _refuses(conn, "action_missing", action=None, status=None)
    _refuses(conn, "action_missing", action=0, status="active")
    _refuses(conn, "action_missing", action=True, status="active")
    _refuses(conn, "action_missing", action=b"create", status="active")
    _refuses(conn, "status_missing", action="create", status="")
    _refuses(conn, "status_missing", action="create", status=_Text(""))
    _refuses(conn, "status_missing", action="create", status=None)
    _refuses(conn, "status_missing", action="create", status=0)
    _refuses(conn, "status_missing", action="create", status=True)
    _refuses(conn, "action_unknown", action="resize", status="active")
    _refuses(conn, "action_unknown", action=_Text("resize"), status="active")
    _refuses(conn, "action_unknown", action="resize", status="open")
    _refuses(conn, "action_unknown", action="Create", status="active")
    _refuses(conn, "action_unknown", action=" ", status="active")
    _refuses(conn, "status_unknown", action="create", status="open")
    _refuses(conn, "status_unknown", action="create", status="active ")
    _refuses(conn, "status_unknown", action="create", status=" ")
    _refuses(conn, "status_unknown", action="delete", status="open")
    _refuses(conn, "status_unknown", action=_Text("delete"), status="open")
    _refuses(conn, "silent_delete", action="delete", status="active")
    _refuses(conn, "silent_delete", action="delete", status="complete")
    _refuses(conn, "silent_delete", action="delete", status="archived")
    _refuses(conn, "silent_delete", action=_Text("delete"), status="active")
    _refuses(conn, "archive_before_complete", action="archive", status="active")
    _refuses(
        conn,
        "archive_before_complete",
        action="archive",
        status="archived",
    )
    _refuses(
        conn,
        "archive_before_complete",
        action=_Text("archive"),
        status="active",
    )
    for action in OPEN_ACTIONS:
        _refuses(conn, "room_closed", action=action, status="archived")
        _refuses(conn, "room_closed", action=_Text(action), status="archived")


def test_an_action_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _rows(conn) == [CREATE]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [CREATE]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_runtime_room)")
    ]
    assert columns == COLUMNS
    _stays_off(before)
    assert _tables(conn) == ["live_runtime_room"]


def test_each_pair_is_another_row() -> None:
    conn = _private()
    expected = []
    for action in OPEN_ACTIONS:
        for status in OPEN_STATUSES:
            stored = _store(conn, action=action, status=status)
            _claim(stored, action, status)
            expected.append(_row(action, status))
    archived = _store(conn, action="archive", status="complete")
    _claim(archived, "archive")
    expected.append(ARCHIVE)
    expected.sort(key=lambda row: (row[1], row[2]))
    assert _rows(conn) == expected
    assert len(expected) == 9
    before = _dump(conn)
    changes = conn.total_changes
    for action in OPEN_ACTIONS:
        for status in OPEN_STATUSES:
            _store(conn, action=action, status=status)
    _store(conn, action="archive", status="complete")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == expected


def test_create_active_and_create_complete_are_two_rows() -> None:
    conn = _private()
    _store(conn, action="create", status="active")
    _store(conn, action="create", status="complete")
    assert _rows(conn) == [
        _row("create", "active"),
        _row("create", "complete"),
    ]


def test_the_check_returns_an_open_subclass_and_the_store_refuses_it() -> None:
    conn = _private()
    subclass = _Text("create")
    seen = runtime_room.check_runtime_room(action=subclass, status="active")
    assert seen["accepted"] is True
    assert seen["action"] == "create"
    assert type(seen["action"]) is not str
    assert seen["status"] == "active"
    _refuses(conn, "history_rewrite", action=subclass, status="active")
    assert _tables(conn) == []


def test_a_status_subclass_is_history_rewrite() -> None:
    conn = _private()
    subclass = _Text("active")
    seen = runtime_room.check_runtime_room(action="create", status=subclass)
    assert seen["accepted"] is True
    assert type(seen["status"]) is not str
    _refuses(conn, "history_rewrite", action="create", status=subclass)
    assert _tables(conn) == []


def test_archive_returns_the_literal_action() -> None:
    conn = _private()
    subclass = _Text("archive")
    seen = runtime_room.check_runtime_room(
        action=subclass,
        status=_Text("complete"),
    )
    assert seen == {
        "accepted": True,
        "action": "archive",
        "stored": False,
    }
    assert type(seen["action"]) is str
    assert "status" not in seen
    stored = _store(
        conn,
        action=subclass,
        status=_Text("complete"),
    )
    _claim(stored, "archive")
    assert _rows(conn) == [ARCHIVE]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, action="archive", status="complete")
    _claim(again, "archive")
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_subclass_after_a_row_leaves_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", action=_Text("create"), status="active")
    _refuses(conn, "history_rewrite", action="create", status=_Text("active"))
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [CREATE]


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
    assert _rows(conn) == [CREATE]


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_runtime_room
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_runtime_room = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_room = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_runtime_room_writes_nothing() -> None:
    original = live.check_runtime_room
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "runtime_login"
        return result

    live.check_runtime_room = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_room = original
    assert created["kind"] == "runtime_login"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(conn) == [CREATE]


def test_a_plain_kind_on_the_result_is_the_same_row() -> None:
    original = live.check_runtime_room
    conn = _private()

    def named(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "runtime_room"
        return result

    live.check_runtime_room = named
    try:
        created = _store(conn)
        again = _store(conn)
    finally:
        live.check_runtime_room = original
    assert created["kind"] == "runtime_room"
    assert created["action"] == "create"
    assert again["action"] == "create"
    assert _rows(conn) == [CREATE]


def test_a_kind_subclass_of_runtime_room_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _KindName("runtime_room")

    _swap(conn, named)


def test_a_kind_subclass_of_another_word_writes_nothing() -> None:
    original = live.check_runtime_room
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("runtime_login")
        return result

    live.check_runtime_room = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_room = original
    assert created["kind"] == "runtime_login"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_runtime_room
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_runtime_room = missing
    try:
        created = _store(conn)
    finally:
        live.check_runtime_room = original
    assert "stored" not in created
    assert created["action"] == "create"
    assert created["status"] == "active"
    assert _rows(conn) == [CREATE]


def test_a_stored_bit_that_is_false_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    assert created["stored"] is False
    assert _rows(conn) == [CREATE]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_runtime_room)")
    ]
    assert "stored" not in columns


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    assert "readable" not in created
    assert _rows(conn) == [CREATE]


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_runtime_room
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_runtime_room = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_room = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_runtime_room
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_runtime_room = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_room = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_runtime_room

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_runtime_room = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_runtime_room = original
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


def test_a_missing_action_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("action", None)

    _swap(conn, missing)


def test_an_empty_action_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["action"] = ""

    _swap(conn, empty)


def test_an_action_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["action"] = 1

    _swap(conn, other)


def test_a_returned_action_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["action"] = _Text("create")

    _swap(conn, named)


def test_a_returned_action_outside_the_five_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["action"] = "delete"

    _swap(conn, other)


def test_a_missing_status_still_records_an_empty_status() -> None:
    original = live.check_runtime_room
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("status", None)
        return result

    live.check_runtime_room = missing
    try:
        created = _store(conn)
        again = _store(conn)
    finally:
        live.check_runtime_room = original
    assert "status" not in created
    assert created["action"] == "create"
    assert again["action"] == "create"
    assert _rows(conn) == [_row("create", "")]


def test_an_empty_status_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["status"] = ""

    _swap(conn, empty)


def test_a_status_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["status"] = 1

    _swap(conn, other)


def test_a_returned_status_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["status"] = _Text("active")

    _swap(conn, named)


def test_a_returned_status_outside_the_two_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["status"] = "archived"

    _swap(conn, other)


def test_a_returned_archive_status_is_another_row() -> None:
    original = live.check_runtime_room
    conn = _private()
    _store(conn, action="archive", status="complete")

    def named(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["status"] = "complete"
        return result

    live.check_runtime_room = named
    try:
        created = _store(conn, action="archive", status="complete")
    finally:
        live.check_runtime_room = original
    assert created["status"] == "complete"
    assert _rows(conn) == [
        ARCHIVE,
        _row("archive", "complete"),
    ]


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
        result["balance"] = "room-secret"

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
        result["balance"] = _Text("room-subclass-print")

    _swap(conn, named)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_runtime_room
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

    live.check_runtime_room = marked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_room = original
    assert created["holds_sol"] is False
    assert created["balance"] is False
    assert created["fee"] is False
    assert created["action"] == "create"
    assert _rows(conn) == [CREATE]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "balance" not in dumped
    assert "fee" not in dumped
    assert "plugin_object_semantics" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_runtime_room (
            kind, action, status, accepted, readable
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_action_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, CREATE)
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
    _planted_differs(conn, ("runtime_room", "create", "active", 0, 1))


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("runtime_room", "create", "active", 1, 0))


def test_a_leaked_flag_stays_off_the_row() -> None:
    original = live.check_runtime_room
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "room-secret"
        result["note"] = "room-unstored"
        result["balance"] = False
        result["holds_sol"] = False
        return result

    live.check_runtime_room = leaked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_room = original
    assert created["action"] == "create"
    assert _rows(conn) == [CREATE]
    dumped = _dump(conn)
    assert "room-secret" not in dumped
    assert "room-unstored" not in dumped
    assert "holds_sol" not in dumped
    assert "create" in dumped


def test_a_rewritten_result_after_a_row_leaves_the_row() -> None:
    original = live.check_runtime_room
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes

    def denied(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepted"] = False
        result["holds_sol"] = "room-secret"
        return result

    live.check_runtime_room = denied
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_runtime_room = original
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [CREATE]
    _stays_off(before)


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_runtime_room SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_runtime_room")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [CREATE]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_runtime_room(  # type: ignore[call-arg]
            conn,
            **_fields(body="room-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_runtime_room(  # type: ignore[call-arg]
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
        live.store_runtime_room(conn, "create", "active")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_runtime_room(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
