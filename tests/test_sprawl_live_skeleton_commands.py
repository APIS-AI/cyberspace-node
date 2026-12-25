"""A skeleton command is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_skeleton_commands as live  # noqa: E402
import sprawl_skeleton_commands as commands  # noqa: E402


class _Text(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "action",
    "accepted",
    "readable",
]

ACTIONS = (
    "world.inspect_root",
    "world.inspect_current_room",
    "world.inspect_scene_objects",
    "world.inspect_participants",
    "world.inspect_movement_state",
    "world.move",
    "world.create_room",
    "world.expand_room",
    "world.update_room",
    "world.inspect_portals",
    "world.create_portal",
    "world.place_portal_end",
    "world.traverse_portal",
)

MOVE = (
    "skeleton_commands",
    "world.move",
    1,
    1,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-skeleton-commands-")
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
        "action": "world.move",
        "mcp_required": False,
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_skeleton_commands(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, action, accepted, readable
            FROM live_skeleton_commands
            ORDER BY action
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except commands.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(result: dict[str, object], action: str = "world.move") -> None:
    assert result == {
        "accepted": True,
        "action": action,
    }
    assert type(result["action"]) is str
    assert type(result["accepted"]) is bool
    assert result["accepted"] is True
    assert "kind" not in result
    assert "mcp_required" not in result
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
    assert "command-secret" not in rendered
    assert "command-unstored" not in rendered
    assert "command-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "command-secret" not in dumped
    assert "command-unstored" not in dumped
    assert "command-subclass-print" not in dumped
    assert "mcp_not_required" not in dumped
    assert "action_missing" not in dumped
    assert "action_unknown" not in dumped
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
    assert "mcp_required" not in dumped
    assert "fee" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "mcp_not_required", mcp_required=True)
    _refuses(conn, "mcp_not_required", mcp_required=True, action="")
    _refuses(conn, "mcp_not_required", mcp_required=True, action=" ")
    _refuses(conn, "mcp_not_required", mcp_required=True, action="direct_message")
    _refuses(conn, "mcp_not_required", mcp_required=True, action=_Text(""))
    _refuses(
        conn,
        "mcp_not_required",
        mcp_required=True,
        action=_Text("world.move"),
    )
    _refuses(conn, "action_missing", action="")
    _refuses(conn, "action_missing", action=_Text(""))
    _refuses(conn, "action_missing", action="", mcp_required=1)
    _refuses(conn, "action_missing", action="", mcp_required=None)
    _refuses(conn, "action_missing", action="", mcp_required=False)
    for action in (
        " ",
        "WORLD.MOVE",
        "world.move ",
        "world.Move",
        "direct_message",
        "commerce.transfer",
        "command-secret",
        None,
        0,
        True,
        b"world.move",
        _Text("direct_message"),
        _Text(" "),
    ):
        _refuses(conn, "action_unknown", action=action)
    for action in ACTIONS:
        _refuses(conn, "history_rewrite", action=_Text(action))


def test_a_command_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _rows(conn) == [MOVE]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [MOVE]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_skeleton_commands)")
    ]
    assert columns == COLUMNS
    _stays_off(before)
    assert _tables(conn) == ["live_skeleton_commands"]


def test_each_action_is_another_row() -> None:
    conn = _private()
    seen = []
    for action in ACTIONS:
        created = _store(conn, action=action)
        _claim(created, action)
        seen.append(("skeleton_commands", action, 1, 1))
        again = _store(conn, action=action)
        _claim(again, action)
    assert _rows(conn) == sorted(seen)
    before = _dump(conn)
    changes = conn.total_changes
    for action in ACTIONS:
        _store(conn, action=action)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_mcp_bit_the_check_accepts_is_the_same_row() -> None:
    conn = _private()
    created = _store(conn, mcp_required=1)
    _claim(created)
    before = _dump(conn)
    changes = conn.total_changes
    for value in (False, 0, None, "true", _Text("command-subclass-print")):
        again = _store(conn, mcp_required=value)
        _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [MOVE]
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
    assert _rows(conn) == [MOVE]


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_skeleton_commands
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_skeleton_commands = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_commands = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_skeleton_commands_writes_nothing() -> None:
    original = live.check_skeleton_commands
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "skeleton_goal"
        return result

    live.check_skeleton_commands = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_commands = original
    assert created["kind"] == "skeleton_goal"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(conn) == [MOVE]


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_skeleton_commands
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_skeleton_commands = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_commands = original
    assert "stored" not in created
    _claim(created)
    assert _rows(conn) == [MOVE]


def test_a_stored_bit_that_is_false_still_records_the_row() -> None:
    original = live.check_skeleton_commands
    conn = _private()

    def clear(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = False
        return result

    live.check_skeleton_commands = clear
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_commands = original
    assert created["stored"] is False
    assert created["action"] == "world.move"
    assert created["accepted"] is True
    assert _rows(conn) == [MOVE]


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_skeleton_commands
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_skeleton_commands = noisy
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_commands = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_still_records_the_row() -> None:
    original = live.check_skeleton_commands
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("readable", None)
        return result

    live.check_skeleton_commands = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_commands = original
    assert "readable" not in created
    _claim(created)
    assert _rows(conn) == [MOVE]


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_skeleton_commands
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_skeleton_commands = noisy
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_commands = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_skeleton_commands

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_skeleton_commands = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_skeleton_commands = original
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
        result["kind"] = _KindName("skeleton_commands")

    _swap(conn, named)


def test_a_kind_subclass_that_is_not_the_commands_writes_nothing() -> None:
    original = live.check_skeleton_commands
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("skeleton_goal")
        return result

    live.check_skeleton_commands = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_commands = original
    assert created["kind"] == "skeleton_goal"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_action_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("action", None)

    _swap(conn, dropped)


def test_an_empty_action_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["action"] = ""

    _swap(conn, empty)


def test_an_action_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def number(result: dict[str, object]) -> None:
        result["action"] = 1

    _swap(conn, number)


def test_a_returned_action_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["action"] = _Text("world.move")

    _swap(conn, named)


def test_an_action_outside_the_set_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["action"] = "direct_message"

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
        "mcp_required",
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


def test_an_mcp_string_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["mcp_required"] = "command-secret"

    _swap(conn, named)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["holds_sol"] = 0

    _swap(conn, noisy)


def test_a_closed_flag_subclass_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["fee"] = _Text("command-subclass-print")

    _swap(conn, named)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_skeleton_commands
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["mcp_required"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        result["fee"] = False
        return result

    live.check_skeleton_commands = marked
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_commands = original
    assert created["mcp_required"] is False
    assert created["holds_sol"] is False
    assert created["fee"] is False
    assert created["action"] == "world.move"
    assert created["accepted"] is True
    assert _rows(conn) == [MOVE]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "mcp_required" not in dumped
    assert "fee" not in dumped
    assert "command-secret" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_skeleton_commands (
            kind, action, accepted, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_action_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, MOVE)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    explicit = live.store_skeleton_commands(conn, action="world.move")
    _claim(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [MOVE]
    _stays_off(before)


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "skeleton_commands",
        "world.move",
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
        "skeleton_commands",
        "world.move",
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
    original = live.check_skeleton_commands
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "command-secret"
        result["note"] = "command-unstored"
        result["mcp_required"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        result["fee"] = False
        return result

    live.check_skeleton_commands = leaked
    try:
        created = _store(conn, action="world.create_room")
        other = _store(conn, action="world.traverse_portal")
    finally:
        live.check_skeleton_commands = original
    assert created["action"] == "world.create_room"
    assert created["accepted"] is True
    assert other["action"] == "world.traverse_portal"
    assert _rows(conn) == [
        ("skeleton_commands", "world.create_room", 1, 1),
        ("skeleton_commands", "world.traverse_portal", 1, 1),
    ]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "skeleton_commands" in dumped


def test_a_rewritten_result_after_a_row_leaves_the_row() -> None:
    original = live.check_skeleton_commands
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes

    def denied(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepted"] = False
        result["fee"] = "command-secret"
        return result

    live.check_skeleton_commands = denied
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_skeleton_commands = original
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [MOVE]
    _stays_off(before)


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_skeleton_commands SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_skeleton_commands")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [MOVE]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_skeleton_commands(  # type: ignore[call-arg]
            conn,
            **_fields(body="command-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_skeleton_commands(  # type: ignore[call-arg]
            conn,
            **_fields(holds_sol=True),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("holds_sol")
    try:
        live.store_skeleton_commands(  # type: ignore[call-arg]
            conn,
            **_fields(fee="1"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("fee")
    try:
        live.store_skeleton_commands(  # type: ignore[call-arg]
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
        live.store_skeleton_commands(  # type: ignore[misc]
            conn,
            "world.move",
            False,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_skeleton_commands(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
