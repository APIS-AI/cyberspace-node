"""A plugin priority is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_plugin_priority as priority  # noqa: E402
import sprawl_live_plugin_priority as live  # noqa: E402


class _Text(str):
    pass


ROW = (
    "plugin_priority",
    "node-hall",
    "user-mina",
    1,
    1,
    1,
    0,
    0,
    1,
    0,
    1,
    1,
    0,
    1,
    1,
)

OTHER = (
    "plugin_priority",
    "node-hall",
    "user-kip",
    1,
    1,
    1,
    0,
    0,
    1,
    0,
    1,
    1,
    0,
    1,
    1,
)

_COLUMNS = """
    kind, node_id, user_id, connected, node_plugin_priority,
    over_all_connected, interferes_with_privacy,
    interferes_with_ownership, priority_over_self,
    priority_over_others, node_controls_movement,
    movement_is_a_request, dictates_movement, accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-priority-")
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
        "node_id": "node-hall",
        "user_id": "user-mina",
        "connected": True,
        "node_plugin_priority": True,
        "over_all_connected": True,
        "interferes_with_privacy": False,
        "interferes_with_ownership": False,
        "priority_over_self": True,
        "priority_over_others": False,
        "node_controls_movement": True,
        "movement_is_a_request": True,
        "dictates_movement": False,
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_priority(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_priority
            ORDER BY node_id, user_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except priority.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(result: dict[str, object]) -> None:
    assert result["kind"] == "plugin_priority"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert type(result["node_id"]) is str
    assert type(result["user_id"]) is str
    assert "accepted" not in result
    assert result["connected"] is True
    assert result["node_plugin_priority"] is True
    assert result["over_all_connected"] is True
    assert result["interferes_with_privacy"] is False
    assert result["interferes_with_ownership"] is False
    assert result["priority_over_self"] is True
    assert result["priority_over_others"] is False
    assert result["node_controls_movement"] is True
    assert result["movement_is_a_request"] is True
    assert result["dictates_movement"] is False
    assert result["joins"] is False
    assert result["installs"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    rendered = repr(result)
    assert "priority-secret" not in rendered
    assert "priority-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "priority-secret" not in dumped
    assert "priority-unstored" not in dumped
    assert "stored" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "joins" not in dumped
    assert "installs" not in dumped
    assert "balance" not in dumped
    assert "fee" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped


def _with(conn: sqlite3.Connection, change) -> dict[str, object]:
    original = live.check_plugin_priority

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_priority = wrapped
    try:
        return _store(conn)
    finally:
        live.check_plugin_priority = original


def _mutate(conn: sqlite3.Connection, change) -> None:
    original = live.check_plugin_priority

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_priority = wrapped
    try:
        try:
            _store(conn)
        except priority.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_priority = original


def test_a_connected_user_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _store(conn)
    _reading(created)
    assert created["node_id"] == "node-hall"
    assert created["user_id"] == "user-mina"
    assert _rows(conn) == [ROW]
    assert _tables(conn) == ["live_plugin_priority"]
    _stays_off(_dump(conn))


def test_the_same_pair_does_not_write_again() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, joins=False, installs=False, holds_sol=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_another_user_and_another_node_are_different_rows() -> None:
    conn = _private()
    _store(conn)
    other = _store(conn, user_id="user-kip")
    assert other["user_id"] == "user-kip"
    moved = _store(conn, node_id="node-garden", user_id="user-mina")
    assert moved["node_id"] == "node-garden"
    assert _rows(conn) == [
        (
            "plugin_priority",
            "node-garden",
            "user-mina",
            1,
            1,
            1,
            0,
            0,
            1,
            0,
            1,
            1,
            0,
            1,
            1,
        ),
        OTHER,
        ROW,
    ]


def test_an_empty_node_id_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "node_id_missing", node_id="")
    _refuses(conn, "node_id_missing", node_id=_Text("node-hall"))


def test_an_empty_user_id_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "user_id_missing", user_id="")
    _refuses(conn, "user_id_missing", user_id=_Text("user-mina"))


def test_a_disconnected_user_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "connected", connected=_Text("yes"))
    _refuses(conn, "not_connected", connected=False)


def test_a_priority_that_is_not_the_node_plugin_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "node_plugin_priority", node_plugin_priority=1)
    _refuses(conn, "node_plugin_priority", node_plugin_priority=False)


def test_a_priority_that_misses_someone_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "over_all_connected", over_all_connected="yes")
    _refuses(conn, "all_connected", over_all_connected=False)


def test_privacy_and_ownership_stay_clear() -> None:
    conn = _private()
    _refuses(conn, "interferes_with_privacy", interferes_with_privacy="no")
    _refuses(conn, "privacy", interferes_with_privacy=True)
    _refuses(conn, "interferes_with_ownership", interferes_with_ownership=1)
    _refuses(conn, "ownership", interferes_with_ownership=True)


def test_priority_over_self_is_required() -> None:
    conn = _private()
    _refuses(conn, "priority_over_self", priority_over_self="yes")
    _refuses(conn, "priority_over_self", priority_over_self=False)


def test_priority_over_others_is_refused() -> None:
    conn = _private()
    _refuses(conn, "priority_over_others", priority_over_others=0)
    _refuses(conn, "not_over_others", priority_over_others=True)


def test_the_node_keeps_movement() -> None:
    conn = _private()
    _refuses(conn, "node_controls_movement", node_controls_movement=False)
    _refuses(conn, "movement_is_a_request", movement_is_a_request="yes")
    _refuses(conn, "movement_is_a_request", movement_is_a_request=False)
    _refuses(conn, "dictates_movement", dictates_movement="no")
    _refuses(conn, "does_not_dictate", dictates_movement=True)


def test_a_join_or_an_install_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "joins", joins="no")
    _refuses(conn, "does_not_join", joins=True)
    _refuses(conn, "installs", installs=1)
    _refuses(conn, "does_not_install", installs=True)


def test_a_balance_on_the_input_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "holds_sol", holds_sol="no")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=1)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_missing_bool_records_as_the_value_that_reading_requires() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        for name, _required in (
            ("connected", True),
            ("node_plugin_priority", True),
            ("over_all_connected", True),
            ("interferes_with_privacy", False),
            ("interferes_with_ownership", False),
            ("priority_over_self", True),
            ("priority_over_others", False),
            ("node_controls_movement", True),
            ("movement_is_a_request", True),
            ("dictates_movement", False),
            ("joins", False),
            ("installs", False),
            ("holds_sol", False),
            ("writes_balance", False),
            ("routes_sol", False),
            ("stored", False),
            ("readable", True),
            ("kind", ""),
            ("accepted", True),
        ):
            result.pop(name, None)

    created = _with(conn, dropped)
    assert "kind" not in created
    assert "accepted" not in created
    assert "connected" not in created
    assert _rows(conn) == [ROW]


def test_a_wrong_bool_on_the_result_is_history_rewrite_and_leaves_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)

    def flipped(result: dict[str, object]) -> None:
        result["connected"] = False

    _mutate(conn, flipped)
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_a_bool_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["dictates_movement"] = _Text("no")

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_returned_id_that_is_not_plain_is_history_rewrite() -> None:
    conn = _private()

    def unnamed(result: dict[str, object]) -> None:
        result.pop("node_id")

    _mutate(conn, unnamed)

    def empty(result: dict[str, object]) -> None:
        result["user_id"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["node_id"] = _Text("node-hall")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_kind_that_is_not_plugin_priority_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "plugin_surface"

    created = _with(conn, named)
    assert created["kind"] == "plugin_surface"
    assert _tables(conn) == []


def test_a_kind_subclass_of_plugin_priority_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _Text("plugin_priority")

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_kind_subclass_of_another_word_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _Text("other")

    created = _with(conn, named)
    assert created["kind"] == "other"
    assert _tables(conn) == []


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)

    def named(result: dict[str, object]) -> None:
        result["readable"] = False

    _mutate(conn, named)
    assert _dump(conn) == before


def test_a_stored_bit_that_is_true_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("priority-unstored")

    created = _with(conn, named)
    assert created["stored"] == "priority-unstored"
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["holds_sol"] = True

    _mutate(conn, named)

    def fee(result: dict[str, object]) -> None:
        result["fee"] = _Text("priority-secret")

    _mutate(conn, fee)

    def balance(result: dict[str, object]) -> None:
        result["balance"] = True

    _mutate(conn, balance)
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False

    created = _with(conn, marked)
    assert created["balance"] is False
    assert created["fee"] is False
    assert _rows(conn) == [ROW]
    _stays_off(_dump(conn))


def test_a_planted_different_bool_is_history_rewrite_and_leaves_the_row() -> None:
    conn = _private()
    planted = list(ROW)
    planted[3] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_priority ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_same_planted_key_does_not_write_again() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_priority ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        ROW,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ROW)
    planted[13] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_priority ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_priority SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_priority")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
