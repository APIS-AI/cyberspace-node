"""A plugin practical reading is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_plugin_practical as practical  # noqa: E402
import sprawl_live_plugin_practical as live  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    plugin_id: str = "plugin-lamp",
    scope: str = "room",
    room_id: str | None = "room-hall",
    object_id: str | None = None,
) -> tuple[object, ...]:
    return (
        "plugin_practical",
        plugin_id,
        scope,
        room_id,
        object_id,
        "plugin_sqlite",
        "inspect_execute",
        "explicit",
        1,
        0,
        0,
        0,
        0,
        1,
        1,
    )


ROW = _row()
DOOR = _row(
    plugin_id="plugin-door",
    scope="object",
    room_id=None,
    object_id="object-door",
)
SIGN = _row(plugin_id="plugin-sign", room_id="room-yard")

_COLUMNS = """
    kind, plugin_id, scope, room_id, object_id, store, action_path, manifest,
    early_v3, core_schema_edit, custom_route, implied_behavior, freezes_later,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-practical-")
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
        "scope": "room",
        "store": "plugin_sqlite",
        "action_path": "inspect_execute",
        "manifest": "explicit",
        "early_v3": True,
        "room_id": "room-hall",
    }
    fields.update(overrides)
    return fields


def _object(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "plugin_id": "plugin-door",
        "scope": "object",
        "store": "plugin_sqlite",
        "action_path": "inspect_execute",
        "manifest": "explicit",
        "early_v3": True,
        "object_id": "object-door",
    }
    fields.update(overrides)
    return fields


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_practical(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_practical
            ORDER BY plugin_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _save(conn, **overrides)
    except practical.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    plugin_id: str = "plugin-lamp",
    scope: str = "room",
    room_id: str | None = "room-hall",
    object_id: str | None = None,
) -> None:
    assert result["kind"] == "plugin_practical"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert result["plugin_id"] == plugin_id
    assert type(result["plugin_id"]) is str
    assert result["scope"] == scope
    assert result["room_id"] == room_id
    assert result["object_id"] == object_id
    assert result["store"] == "plugin_sqlite"
    assert result["action_path"] == "inspect_execute"
    assert result["manifest"] == "explicit"
    assert result["early_v3"] is True
    assert result["core_schema_edit"] is False
    assert result["custom_route"] is False
    assert result["implied_behavior"] is False
    assert result["freezes_later"] is False
    assert result["edits"] is False
    assert result["joins"] is False
    assert result["installs"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    rendered = repr(result)
    assert "practical-secret" not in rendered
    assert "practical-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "practical-secret" not in dumped
    assert "practical-unstored" not in dumped
    assert "stored" not in dumped
    assert "edits" not in dumped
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
    original = live.check_plugin_practical

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_practical = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_plugin_practical = original


def _mutate(
    conn: sqlite3.Connection,
    change,
    **overrides: object,
) -> None:
    original = live.check_plugin_practical

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_practical = wrapped
    try:
        try:
            _save(conn, **overrides)
        except practical.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_practical = original


def test_a_practical_reading_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(conn)
    _reading(created)
    assert _rows(conn) == [ROW]
    assert _tables(conn) == ["live_plugin_practical"]
    _stays_off(_dump(conn))


def test_the_same_plugin_id_does_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn, edits=False, joins=False, holds_sol=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_another_plugin_id_is_another_row() -> None:
    conn = _private()
    _save(conn)
    other = live.store_plugin_practical(conn, **_object())
    _reading(
        other,
        plugin_id="plugin-door",
        scope="object",
        room_id=None,
        object_id="object-door",
    )
    quiet = live.store_plugin_practical(
        conn,
        plugin_id="plugin-sign",
        scope="room",
        store="plugin_sqlite",
        action_path="inspect_execute",
        manifest="explicit",
        early_v3=True,
        room_id="room-yard",
    )
    _reading(quiet, plugin_id="plugin-sign", room_id="room-yard")
    assert _rows(conn) == [DOOR, ROW, SIGN]


def test_the_check_defaults_still_record_the_row() -> None:
    conn = _private()
    created = live.store_plugin_practical(
        conn,
        plugin_id="plugin-lamp",
        scope="room",
        store="plugin_sqlite",
        action_path="inspect_execute",
        manifest="explicit",
        early_v3=True,
        room_id="room-hall",
    )
    _reading(created)
    assert created["object_id"] is None
    assert created["core_schema_edit"] is False
    assert created["edits"] is False
    assert _rows(conn) == [ROW]


def test_an_empty_plugin_id_is_checked_before_the_scope() -> None:
    conn = _private()
    _refuses(conn, "plugin_id_missing", plugin_id="", scope="")
    _refuses(conn, "plugin_id_missing", plugin_id=_Text("plugin-lamp"))


def test_a_scope_that_is_not_room_or_object_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "bad_scope", scope="")
    _refuses(conn, "bad_scope", scope="parcel")
    _refuses(conn, "bad_scope", scope=_Text("room"))


def test_one_scope_is_checked_before_the_store() -> None:
    conn = _private()
    _refuses(conn, "one_scope", object_id="object-door", store="")
    _refuses(conn, "room_id_missing", room_id="")
    _refuses(conn, "room_id_missing", room_id=_Text("room-hall"))
    _refuses(
        conn,
        "one_scope",
        scope="object",
        room_id="room-hall",
        object_id="object-door",
    )
    _refuses(
        conn,
        "object_id_missing",
        scope="object",
        room_id=None,
        object_id="",
    )
    _refuses(
        conn,
        "object_id_missing",
        scope="object",
        room_id=None,
        object_id=_Text("object-door"),
    )


def test_a_store_that_is_not_plugin_sqlite_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "bad_store", store="")
    _refuses(conn, "core_schema", store="core_schema")
    _refuses(conn, "bad_store", store="memory")
    _refuses(conn, "bad_store", store=_Text("plugin_sqlite"))


def test_a_path_or_a_manifest_that_is_not_the_preference_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "bad_path", action_path="")
    _refuses(conn, "custom_route", action_path="custom_route")
    _refuses(conn, "bad_path", action_path="browser")
    _refuses(conn, "bad_path", action_path=_Text("inspect_execute"))
    _refuses(conn, "bad_manifest", manifest="")
    _refuses(conn, "implied", manifest="implied")
    _refuses(conn, "bad_manifest", manifest="silent")
    _refuses(conn, "bad_manifest", manifest=_Text("explicit"))


def test_a_later_rule_or_an_edit_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "early_v3", early_v3="yes")
    _refuses(conn, "still_early", early_v3=False)
    _refuses(conn, "core_schema_edit", core_schema_edit="no")
    _refuses(conn, "core_schema", core_schema_edit=True)
    _refuses(conn, "custom_route", custom_route="no")
    _refuses(conn, "custom_route", custom_route=True)
    _refuses(conn, "implied_behavior", implied_behavior="no")
    _refuses(conn, "implied", implied_behavior=True)
    _refuses(conn, "freezes_later", freezes_later="no")
    _refuses(conn, "does_not_freeze", freezes_later=True)
    _refuses(conn, "edits", edits="no")
    _refuses(conn, "does_not_edit", edits=True)
    _refuses(conn, "does_not_join", joins=True)
    _refuses(conn, "does_not_install", installs=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_missing_fixed_field_records_the_defaults() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        for field in (
            "kind",
            "readable",
            "stored",
            "accepted",
            "early_v3",
            "core_schema_edit",
            "custom_route",
            "implied_behavior",
            "freezes_later",
            "edits",
            "joins",
            "installs",
            "holds_sol",
            "writes_balance",
            "routes_sol",
        ):
            result.pop(field, None)

    created = _with(conn, drop)
    _reading(created)
    assert _rows(conn) == [ROW]


def test_a_missing_scope_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("scope"))
    assert _tables(conn) == []


def test_a_missing_room_id_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("room_id"))
    assert _tables(conn) == []


def test_a_missing_object_id_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("object_id"))
    assert _tables(conn) == []


def test_a_missing_word_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("store"))
    _mutate(conn, lambda result: result.pop("action_path"))
    _mutate(conn, lambda result: result.pop("manifest"))
    assert _tables(conn) == []


def test_a_returned_scope_that_is_not_plain_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("scope", ""))
    _mutate(conn, lambda result: result.__setitem__("scope", "parcel"))
    _mutate(conn, lambda result: result.__setitem__("scope", _Text("room")))
    assert _tables(conn) == []


def test_a_returned_id_that_is_not_plain_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("room_id", ""))
    _mutate(conn, lambda result: result.__setitem__("room_id", _Text("room-hall")))
    _mutate(conn, lambda result: result.__setitem__("object_id", ""))
    _mutate(
        conn,
        lambda result: result.__setitem__("object_id", _Text("object-door")),
    )
    assert _tables(conn) == []


def test_a_returned_word_that_is_not_the_preference_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("store", ""))
    _mutate(conn, lambda result: result.__setitem__("store", "core_schema"))
    _mutate(conn, lambda result: result.__setitem__("store", _Text("plugin_sqlite")))
    _mutate(conn, lambda result: result.__setitem__("action_path", "custom_route"))
    _mutate(
        conn,
        lambda result: result.__setitem__("action_path", _Text("inspect_execute")),
    )
    _mutate(conn, lambda result: result.__setitem__("manifest", "implied"))
    _mutate(conn, lambda result: result.__setitem__("manifest", _Text("explicit")))
    assert _tables(conn) == []


def test_a_fixed_bool_that_is_not_the_preference_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("early_v3", False))
    _mutate(conn, lambda result: result.__setitem__("early_v3", 1))
    _mutate(conn, lambda result: result.__setitem__("core_schema_edit", True))
    _mutate(conn, lambda result: result.__setitem__("custom_route", _Text("no")))
    _mutate(conn, lambda result: result.__setitem__("freezes_later", True))
    assert _tables(conn) == []


def test_both_ids_on_the_result_still_record_the_row() -> None:
    conn = _private()

    def both(result: dict[str, object]) -> None:
        result["room_id"] = "room-hall"
        result["object_id"] = "object-door"

    created = _with(conn, both)
    assert created["room_id"] == "room-hall"
    assert created["object_id"] == "object-door"
    assert _rows(conn) == [
        _row(room_id="room-hall", object_id="object-door"),
    ]


def test_neither_id_on_the_result_still_records_the_row() -> None:
    conn = _private()

    def neither(result: dict[str, object]) -> None:
        result["room_id"] = None
        result["object_id"] = None

    created = _with(conn, neither)
    assert created["room_id"] is None
    assert created["object_id"] is None
    assert _rows(conn) == [_row(room_id=None, object_id=None)]


def test_a_kind_that_is_not_plugin_practical_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_decision"))
    assert _tables(conn) == []


def test_a_kind_subclass_of_plugin_practical_is_history_rewrite() -> None:
    conn = _private()
    _mutate(
        conn,
        lambda result: result.__setitem__("kind", _Text("plugin_practical")),
    )
    assert _tables(conn) == []


def test_a_kind_subclass_of_another_word_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("other")))
    assert _tables(conn) == []


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", False))
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", 1))
    assert _tables(conn) == []


def test_a_stored_bit_that_is_true_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("stored", True))
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("practical-unstored")

    created = _with(conn, named)
    assert created["stored"] == "practical-unstored"
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("edits", True))
    _mutate(conn, lambda result: result.__setitem__("fee", _Text("practical-secret")))
    _mutate(conn, lambda result: result.__setitem__("balance", True))
    _mutate(conn, lambda result: result.__setitem__("joins", _Text("no")))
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


def test_a_false_accepted_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    assert _tables(conn) == []


def test_a_planted_different_scope_leaves_the_row() -> None:
    conn = _private()
    planted = list(ROW)
    planted[2] = "object"
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_practical ({_COLUMNS})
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
        INSERT INTO live_plugin_practical ({_COLUMNS})
        VALUES ({', '.join('?' for _ in ROW)})
        """,
        ROW,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn)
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
        INSERT INTO live_plugin_practical ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_room_id_for_the_same_plugin_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)

    def renamed(result: dict[str, object]) -> None:
        result["room_id"] = "room-yard"

    _mutate(conn, renamed)
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_practical SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_practical")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
