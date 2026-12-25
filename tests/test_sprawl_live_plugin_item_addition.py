"""A plugin item addition is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_plugin_item_definition as item_add  # noqa: E402
import sprawl_live_plugin_item_addition as live  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    plugin_id: str = "plugin-lamp",
    target: str = "class",
    definition_id: str | None = "def-lamp",
    item_id: str | None = None,
    affordances: str = '["use"]',
    attachment_slots: str = "[]",
    metadata_keys: str = "[]",
    instances_unchanged: int = 1,
    item_fields_kept: int = 0,
) -> tuple[object, ...]:
    return (
        "item.definition_added",
        plugin_id,
        target,
        definition_id,
        item_id,
        affordances,
        attachment_slots,
        metadata_keys,
        1,
        1,
        instances_unchanged,
        0,
        item_fields_kept,
        1,
        1,
    )


ROW = _row()
DOOR = _row(plugin_id="plugin-door", definition_id="def-door", affordances='["open"]')
WORN = _row(affordances='["use","wear"]')
ITEM = _row(
    target="item",
    definition_id=None,
    item_id="item-lamp",
    affordances="[]",
    metadata_keys='["color"]',
    instances_unchanged=0,
    item_fields_kept=1,
)
NAMED = _row(
    target="item",
    definition_id="def-lamp",
    item_id="item-lamp",
    affordances="[]",
    attachment_slots='["hand"]',
    instances_unchanged=0,
    item_fields_kept=1,
)

_COLUMNS = """
    event, plugin_id, target, definition_id, item_id, affordances,
    attachment_slots, metadata_keys, class_unchanged, fungible_unchanged,
    instances_unchanged, instances_destroyed, item_fields_kept,
    ownership_unchanged, quantity_unchanged
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-item-addition-")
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
        "plugin_enabled": True,
        "target": "class",
        "definition_exists": True,
        "item_exists": False,
        "definition_id": "def-lamp",
        "affordances": ["use"],
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_definition_add(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_item_addition
            ORDER BY target, definition_id, item_id, affordances,
                attachment_slots, metadata_keys
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except item_add.PluginItemDefinitionError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(result: dict[str, object], **expected: object) -> None:
    target = expected.get("target", "class")
    assert result["event"] == "item.definition_added"
    assert type(result["event"]) is str
    assert result["plugin_id"] == expected.get("plugin_id", "plugin-lamp")
    assert type(result["plugin_id"]) is str
    assert result["target"] == target
    assert type(result["target"]) is str
    assert result["definition_id"] is expected.get("definition_id", "def-lamp")
    assert result["item_id"] is expected.get("item_id", None)
    assert result["affordances"] == expected.get("affordances", ["use"])
    assert result["attachment_slots"] == expected.get("attachment_slots", [])
    assert result["metadata_keys"] == expected.get("metadata_keys", [])
    assert result["class_unchanged"] is True
    assert result["fungible_unchanged"] is True
    assert result["instances_unchanged"] is (target == "class")
    assert result["instances_destroyed"] is False
    assert result["item_fields_kept"] is (target == "item")
    assert result["ownership_unchanged"] is True
    assert result["quantity_unchanged"] is True
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert "kind" not in result
    assert "readable" not in result
    assert "stored" not in result
    assert "accepted" not in result
    rendered = repr(result)
    assert "addition-secret" not in rendered
    assert "addition-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "addition-secret" not in dumped
    assert "addition-unstored" not in dumped
    assert "stored" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "balance" not in dumped
    assert "fee" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "live_plugin_item_class" not in dumped
    assert "live_item_definition" not in dumped


def _with(
    conn: sqlite3.Connection,
    change,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_plugin_definition_add

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_definition_add = wrapped
    try:
        return _store(conn, **overrides)
    finally:
        live.check_plugin_definition_add = original


def _mutate(conn: sqlite3.Connection, change, **overrides: object) -> None:
    original = live.check_plugin_definition_add

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_definition_add = wrapped
    try:
        try:
            _store(conn, **overrides)
        except item_add.PluginItemDefinitionError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_definition_add = original


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_item_addition ({_COLUMNS})
        VALUES ({', '.join('?' for _ in row)})
        """,
        row,
    )


def test_a_class_addition_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _store(conn)
    _reading(created)
    assert _rows(conn) == [ROW]
    assert _tables(conn) == ["live_plugin_item_addition"]
    _stays_off(_dump(conn))


def test_the_same_addition_does_not_write_again() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_another_definition_id_is_another_row() -> None:
    conn = _private()
    _store(conn)
    other = _store(
        conn,
        plugin_id="plugin-door",
        definition_id="def-door",
        affordances=["open"],
    )
    _reading(
        other,
        plugin_id="plugin-door",
        definition_id="def-door",
        affordances=["open"],
    )
    assert _rows(conn) == [DOOR, ROW]


def test_another_list_is_another_row() -> None:
    conn = _private()
    _store(conn)
    worn = _store(conn, affordances=["use", "wear"])
    _reading(worn, affordances=["use", "wear"])
    assert _rows(conn) == [WORN, ROW]


def test_another_target_is_another_row() -> None:
    conn = _private()
    _store(conn)
    added = _store(
        conn,
        target="item",
        definition_exists=False,
        item_exists=True,
        definition_id=None,
        item_id="item-lamp",
        affordances=None,
        metadata_keys=["color"],
    )
    _reading(
        added,
        target="item",
        definition_id=None,
        item_id="item-lamp",
        affordances=[],
        metadata_keys=["color"],
    )
    assert _rows(conn) == [ROW, ITEM]


def test_an_item_addition_keeps_a_null_definition_id() -> None:
    conn = _private()
    added = _store(
        conn,
        target="item",
        definition_exists=True,
        item_exists=True,
        definition_id=None,
        item_id="item-lamp",
        affordances=None,
        metadata_keys=["color"],
    )
    _reading(
        added,
        target="item",
        definition_id=None,
        item_id="item-lamp",
        affordances=[],
        metadata_keys=["color"],
    )
    assert _rows(conn) == [ITEM]


def test_an_item_addition_may_name_a_definition() -> None:
    conn = _private()
    added = _store(
        conn,
        target="item",
        definition_exists=True,
        item_exists=True,
        definition_id="def-lamp",
        item_id="item-lamp",
        affordances=None,
        attachment_slots=["hand"],
    )
    _reading(
        added,
        target="item",
        definition_id="def-lamp",
        item_id="item-lamp",
        affordances=[],
        attachment_slots=["hand"],
    )
    assert _rows(conn) == [NAMED]


def test_another_item_id_is_another_row() -> None:
    conn = _private()
    _store(
        conn,
        target="item",
        item_exists=True,
        definition_id=None,
        item_id="item-lamp",
        affordances=None,
        metadata_keys=["color"],
    )
    other = _store(
        conn,
        target="item",
        item_exists=True,
        definition_id=None,
        item_id="item-door",
        affordances=None,
        metadata_keys=["color"],
    )
    _reading(
        other,
        target="item",
        definition_id=None,
        item_id="item-door",
        affordances=[],
        metadata_keys=["color"],
    )
    assert _rows(conn) == [
        _row(
            target="item",
            definition_id=None,
            item_id="item-door",
            affordances="[]",
            metadata_keys='["color"]',
            instances_unchanged=0,
            item_fields_kept=1,
        ),
        ITEM,
    ]


def test_null_matches_null_for_the_same_item_addition() -> None:
    conn = _private()
    _store(
        conn,
        target="item",
        item_exists=True,
        definition_id=None,
        item_id="item-lamp",
        affordances=None,
        metadata_keys=["color"],
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        target="item",
        definition_exists=False,
        item_exists=True,
        definition_id=None,
        item_id="item-lamp",
        affordances=None,
        metadata_keys=["color"],
    )
    _reading(
        again,
        target="item",
        definition_id=None,
        item_id="item-lamp",
        affordances=[],
        metadata_keys=["color"],
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_different_bool_for_the_same_addition_leaves_the_row() -> None:
    conn = _private()
    planted = list(ROW)
    planted[8] = 0
    _plant(conn, tuple(planted))
    before = _dump(conn)
    try:
        _store(conn)
    except item_add.PluginItemDefinitionError as exc:
        assert exc.code == "history_rewrite"
    else:
        raise AssertionError("history_rewrite")
    assert _dump(conn) == before


def test_another_plugin_id_for_the_same_addition_leaves_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        _store(conn, plugin_id="plugin-door")
    except item_add.PluginItemDefinitionError as exc:
        assert exc.code == "history_rewrite"
    else:
        raise AssertionError("history_rewrite")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_a_planted_list_with_spaces_is_the_same_row() -> None:
    conn = _private()
    planted = list(WORN)
    planted[5] = '["use", "wear"]'
    _plant(conn, tuple(planted))
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, affordances=["use", "wear"])
    _reading(again, affordances=["use", "wear"])
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_list_in_another_order_is_another_row() -> None:
    conn = _private()
    _store(conn, affordances=["use", "wear"])
    other = _store(conn, affordances=["wear", "use"])
    _reading(other, affordances=["wear", "use"])
    assert [row[5] for row in _rows(conn)] == ['["use","wear"]', '["wear","use"]']


def test_the_check_defaults_still_record_one_new_word() -> None:
    conn = _private()
    created = live.store_plugin_definition_add(
        conn,
        plugin_id="plugin-lamp",
        plugin_enabled=True,
        target="class",
        definition_exists=True,
        item_exists=False,
        definition_id="def-lamp",
        affordances=["use"],
    )
    _reading(created)
    assert _rows(conn) == [ROW]


def test_an_existing_word_is_not_stored_again() -> None:
    conn = _private()
    created = _store(
        conn,
        affordances=["wear"],
        existing_affordances=["use"],
    )
    _reading(created, affordances=["wear"])
    assert _rows(conn) == [_row(affordances='["wear"]')]


def test_an_empty_plugin_id_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "plugin_missing", plugin_id="")
    _refuses(conn, "plugin_missing", plugin_id=_Text("plugin-lamp"))


def test_a_plugin_that_is_off_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "plugin_off", plugin_enabled=False)
    _refuses(conn, "plugin_off", plugin_enabled="yes")


def test_a_bad_target_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "bad_target", target="room")
    _refuses(conn, "bad_target", target="")


def test_a_string_subclass_target_is_history_rewrite() -> None:
    conn = _private()
    _refuses(conn, "history_rewrite", target=_Text("class"))


def test_a_bad_exists_bit_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "bad_exists", definition_exists="yes")
    _refuses(conn, "bad_exists", item_exists=1)


def test_a_missing_class_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "id_missing", definition_id="")
    _refuses(conn, "id_missing", definition_id=_Text("def-lamp"))
    _refuses(conn, "definition_missing", definition_exists=False)
    _refuses(conn, "item_not_on_class", item_id="")
    _refuses(conn, "item_not_on_class", item_id="item-lamp")


def test_a_missing_item_writes_nothing() -> None:
    conn = _private()
    _refuses(
        conn,
        "item_missing",
        target="item",
        item_exists=False,
        definition_id=None,
        item_id="item-lamp",
        metadata_keys=["color"],
    )
    _refuses(
        conn,
        "item_missing",
        target="item",
        item_exists=True,
        definition_id=None,
        item_id="",
        metadata_keys=["color"],
    )
    _refuses(
        conn,
        "item_missing",
        target="item",
        item_exists=True,
        definition_id=None,
        item_id=_Text("item-lamp"),
        metadata_keys=["color"],
    )
    _refuses(
        conn,
        "id_missing",
        target="item",
        definition_exists=True,
        item_exists=True,
        definition_id="",
        item_id="item-lamp",
        metadata_keys=["color"],
    )
    _refuses(
        conn,
        "definition_missing",
        target="item",
        definition_exists=False,
        item_exists=True,
        definition_id="def-lamp",
        item_id="item-lamp",
        metadata_keys=["color"],
    )


def test_a_repeated_or_empty_word_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "bad_affordance", affordances=["use", "use"])
    _refuses(conn, "bad_affordance", affordances=[""])
    _refuses(conn, "bad_affordance", affordances=[_Text("use")])
    _refuses(conn, "bad_slot", attachment_slots="hand")
    _refuses(conn, "bad_metadata", metadata_keys=["color", "color"])
    _refuses(conn, "addition_present", existing_affordances=["use"])
    _refuses(
        conn,
        "nothing_added",
        affordances=None,
        attachment_slots=None,
        metadata_keys=None,
    )


def test_an_existing_list_that_is_not_strings_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "bad_affordance", existing_affordances=[1])
    _refuses(conn, "bad_slot", affordances=None, existing_slots=[_Text("hand")], attachment_slots=["hand"])


def test_a_missing_event_still_records_the_addition() -> None:
    conn = _private()

    def change(result: dict[str, object]) -> None:
        del result["event"]

    created = _with(conn, change)
    _reading(created)
    assert _rows(conn) == [ROW]


def test_a_wrong_event_is_history_rewrite() -> None:
    conn = _private()

    def change(result: dict[str, object]) -> None:
        result["event"] = "item.definition_created"

    _mutate(conn, change)
    assert _tables(conn) == []


def test_a_string_subclass_event_is_history_rewrite() -> None:
    conn = _private()

    def change(result: dict[str, object]) -> None:
        result["event"] = _Text("item.definition_added")

    _mutate(conn, change)
    assert _tables(conn) == []


def test_a_missing_true_bool_records_as_true() -> None:
    conn = _private()

    def change(result: dict[str, object]) -> None:
        del result["class_unchanged"]
        del result["instances_destroyed"]

    created = _with(conn, change)
    _reading(created)
    assert _rows(conn) == [ROW]


def test_a_missing_instances_unchanged_follows_the_target() -> None:
    conn = _private()

    def change(result: dict[str, object]) -> None:
        del result["instances_unchanged"]
        del result["item_fields_kept"]

    _with(conn, change)
    _with(
        conn,
        change,
        target="item",
        item_exists=True,
        definition_id=None,
        item_id="item-lamp",
        affordances=None,
        metadata_keys=["color"],
    )
    assert _rows(conn) == [ROW, ITEM]


def test_a_bool_that_contradicts_the_reading_is_history_rewrite() -> None:
    conn = _private()

    def off(result: dict[str, object]) -> None:
        result["class_unchanged"] = False

    def destroyed(result: dict[str, object]) -> None:
        result["instances_destroyed"] = True

    def kept(result: dict[str, object]) -> None:
        result["instances_unchanged"] = False

    _mutate(conn, off)
    _mutate(conn, destroyed)
    _mutate(conn, kept)
    assert _tables(conn) == []


def test_an_item_that_keeps_instances_unchanged_is_history_rewrite() -> None:
    conn = _private()

    def change(result: dict[str, object]) -> None:
        result["instances_unchanged"] = True

    _mutate(
        conn,
        change,
        target="item",
        item_exists=True,
        definition_id=None,
        item_id="item-lamp",
        affordances=None,
        metadata_keys=["color"],
    )
    assert _tables(conn) == []


def test_all_three_empty_lists_are_history_rewrite() -> None:
    conn = _private()

    def change(result: dict[str, object]) -> None:
        result["affordances"] = []
        result["attachment_slots"] = []
        result["metadata_keys"] = []

    _mutate(conn, change)
    assert _tables(conn) == []


def test_a_missing_list_records_as_empty_when_another_word_remains() -> None:
    conn = _private()

    def change(result: dict[str, object]) -> None:
        del result["attachment_slots"]

    created = _with(conn, change, attachment_slots=["hand"])
    _reading(created, attachment_slots=[])
    assert _rows(conn) == [ROW]


def test_a_string_subclass_inside_a_list_is_history_rewrite() -> None:
    conn = _private()

    def change(result: dict[str, object]) -> None:
        result["affordances"] = [_Text("use")]

    _mutate(conn, change)
    assert _tables(conn) == []


def test_a_returned_item_id_on_a_class_is_history_rewrite() -> None:
    conn = _private()

    def change(result: dict[str, object]) -> None:
        result["item_id"] = "item-lamp"

    _mutate(conn, change)
    assert _tables(conn) == []


def test_a_missing_plugin_id_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def change(result: dict[str, object]) -> None:
        del result["plugin_id"]

    _mutate(conn, change)
    assert _tables(conn) == []


def test_holds_sol_true_is_history_rewrite() -> None:
    conn = _private()

    def change(result: dict[str, object]) -> None:
        result["holds_sol"] = True

    _mutate(conn, change)
    assert _tables(conn) == []


def test_a_missing_holds_sol_still_records_the_row() -> None:
    conn = _private()

    def change(result: dict[str, object]) -> None:
        del result["holds_sol"]
        del result["writes_balance"]

    created = _with(conn, change)
    assert created["event"] == "item.definition_added"
    assert "holds_sol" not in created
    assert _rows(conn) == [ROW]
    _stays_off(_dump(conn))


def test_a_false_closed_flag_stays_off_the_row() -> None:
    conn = _private()

    def change(result: dict[str, object]) -> None:
        result["balance"] = False
        result["fee"] = False
        result["stored"] = False

    created = _with(conn, change)
    _reading(created)
    assert _rows(conn) == [ROW]
    _stays_off(_dump(conn))


def test_a_named_balance_is_history_rewrite() -> None:
    conn = _private()

    def change(result: dict[str, object]) -> None:
        result["balance"] = True

    _mutate(conn, change)
    assert _tables(conn) == []


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_item_addition SET class_unchanged = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_item_addition")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
