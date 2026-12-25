"""A plugin definition is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_plugin_definition as definition  # noqa: E402
import sprawl_live_plugin_definition as live  # noqa: E402


class _Text(str):
    pass


def _row(*, plugin_id: str = "plugin-lamp") -> tuple[object, ...]:
    return (
        "plugin_definition",
        plugin_id,
        1,
        1,
        1,
        1,
        1,
        0,
        0,
        1,
        1,
    )


ROW = _row()
DOOR = _row(plugin_id="plugin-door")

_COLUMNS = """
    kind, plugin_id, self_contained, sandboxed, replaceable,
    uses_engine_surface, extends_world, mutates_kernel,
    proposes_primitive, accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-definition-")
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
        "plugin_id": "plugin-lamp",
        "self_contained": True,
        "sandboxed": True,
        "replaceable": True,
        "uses_engine_surface": True,
        "extends_world": True,
        "mutates_kernel": False,
        "proposes_primitive": False,
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_definition(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_definition
            ORDER BY plugin_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except definition.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(result: dict[str, object], *, plugin_id: str = "plugin-lamp") -> None:
    assert result["kind"] == "plugin_definition"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert result["plugin_id"] == plugin_id
    assert type(result["plugin_id"]) is str
    assert result["self_contained"] is True
    assert result["sandboxed"] is True
    assert result["replaceable"] is True
    assert result["uses_engine_surface"] is True
    assert result["extends_world"] is True
    assert result["mutates_kernel"] is False
    assert result["proposes_primitive"] is False
    assert result["joins"] is False
    assert result["installs"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    rendered = repr(result)
    assert "definition-secret" not in rendered
    assert "definition-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "definition-secret" not in dumped
    assert "definition-unstored" not in dumped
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


def _with(
    conn: sqlite3.Connection,
    change,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_plugin_definition

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_definition = wrapped
    try:
        return _store(conn, **overrides)
    finally:
        live.check_plugin_definition = original


def _mutate(
    conn: sqlite3.Connection,
    change,
    **overrides: object,
) -> None:
    original = live.check_plugin_definition

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_definition = wrapped
    try:
        try:
            _store(conn, **overrides)
        except definition.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_definition = original


def test_a_plugin_definition_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _store(conn)
    _reading(created)
    assert created["plugin_id"] == "plugin-lamp"
    assert _rows(conn) == [ROW]
    assert _tables(conn) == ["live_plugin_definition"]
    _stays_off(_dump(conn))


def test_the_same_plugin_id_does_not_write_again() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, joins=False, installs=False, holds_sol=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_another_plugin_id_is_another_row() -> None:
    conn = _private()
    _store(conn)
    other = _store(conn, plugin_id="plugin-door")
    _reading(other, plugin_id="plugin-door")
    assert _rows(conn) == [DOOR, ROW]


def test_the_check_defaults_still_record_the_row() -> None:
    conn = _private()
    created = live.store_plugin_definition(
        conn,
        plugin_id="plugin-lamp",
        self_contained=True,
        sandboxed=True,
        replaceable=True,
        uses_engine_surface=True,
        extends_world=True,
    )
    _reading(created)
    assert _rows(conn) == [ROW]


def test_an_empty_plugin_id_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "plugin_id_missing", plugin_id="")
    _refuses(conn, "plugin_id_missing", plugin_id=_Text("plugin-lamp"))


def test_a_capability_that_is_not_true_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "self_contained", self_contained="yes")
    _refuses(conn, "not_self_contained", self_contained=False)
    _refuses(conn, "sandboxed", sandboxed=1)
    _refuses(conn, "not_sandboxed", sandboxed=False)
    _refuses(conn, "replaceable", replaceable="yes")
    _refuses(conn, "not_replaceable", replaceable=False)
    _refuses(conn, "uses_engine_surface", uses_engine_surface=1)
    _refuses(conn, "not_a_plugin", uses_engine_surface=False)
    _refuses(conn, "extends_world", extends_world="yes")
    _refuses(conn, "does_not_extend", extends_world=False)


def test_a_kernel_change_or_a_new_primitive_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "mutates_kernel", mutates_kernel="no")
    _refuses(conn, "mutates_kernel", mutates_kernel=True)
    _refuses(conn, "proposes_primitive", proposes_primitive=1)
    _refuses(conn, "names_a_primitive", proposes_primitive=True)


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


def test_a_missing_fixed_field_records_as_the_value_that_reading_requires() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        for name in (
            "kind",
            "self_contained",
            "sandboxed",
            "replaceable",
            "uses_engine_surface",
            "extends_world",
            "mutates_kernel",
            "proposes_primitive",
            "joins",
            "installs",
            "holds_sol",
            "writes_balance",
            "routes_sol",
            "stored",
            "readable",
            "accepted",
        ):
            result.pop(name, None)

    created = _with(conn, dropped)
    assert "kind" not in created
    assert "accepted" not in created
    assert "self_contained" not in created
    assert created["plugin_id"] == "plugin-lamp"
    assert _rows(conn) == [ROW]


def test_a_missing_plugin_id_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("plugin_id")

    _mutate(conn, dropped)
    assert _tables(conn) == []


def test_a_wrong_bool_on_the_result_is_history_rewrite_and_leaves_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)

    def flipped(result: dict[str, object]) -> None:
        result["extends_world"] = False

    _mutate(conn, flipped)
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_a_true_kernel_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["mutates_kernel"] = True

    _mutate(conn, named)

    def primitive(result: dict[str, object]) -> None:
        result["proposes_primitive"] = True

    _mutate(conn, primitive)
    assert _tables(conn) == []


def test_a_bool_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["sandboxed"] = _Text("yes")

    _mutate(conn, named)

    def joined(result: dict[str, object]) -> None:
        result["joins"] = _Text("no")

    _mutate(conn, joined)
    assert _tables(conn) == []


def test_a_returned_plugin_id_that_is_not_plain_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["plugin_id"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["plugin_id"] = _Text("plugin-lamp")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_kind_that_is_not_plugin_definition_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "plugin_surface"

    created = _with(conn, named)
    assert created["kind"] == "plugin_surface"
    assert _tables(conn) == []


def test_a_kind_subclass_of_plugin_definition_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _Text("plugin_definition")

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


def test_a_readable_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["readable"] = _Text("definition-unstored")

    created = _with(conn, named)
    assert created["readable"] == "definition-unstored"
    assert _tables(conn) == []


def test_a_stored_bit_that_is_true_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("definition-unstored")

    created = _with(conn, named)
    assert created["stored"] == "definition-unstored"
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["holds_sol"] = True

    _mutate(conn, named)

    def fee(result: dict[str, object]) -> None:
        result["fee"] = _Text("definition-secret")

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
    planted[7] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_definition ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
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
        INSERT INTO live_plugin_definition ({_COLUMNS})
        VALUES ({', '.join('?' for _ in ROW)})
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
    planted[9] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_definition ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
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
        conn.execute("UPDATE live_plugin_definition SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_definition")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
