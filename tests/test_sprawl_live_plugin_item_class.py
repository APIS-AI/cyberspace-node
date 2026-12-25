"""A plugin class is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_plugin_item_definition as item_class  # noqa: E402
import sprawl_live_plugin_item_class as live  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    plugin_id: str = "plugin-lamp",
    definition_id: str = "def-lamp",
    name: str = "Lamp",
    definition_type: str = "object",
    is_fungible: int = 0,
    definition_state: str = "active",
    affordances: str = "[]",
    attachment_slots: str = "[]",
    max_supply: int | None = None,
    may_mint: int = 1,
    credit_is_balance: int | None = None,
) -> tuple[object, ...]:
    return (
        "item.definition_created",
        plugin_id,
        plugin_id,
        definition_id,
        name,
        definition_type,
        is_fungible,
        definition_state,
        affordances,
        attachment_slots,
        max_supply,
        may_mint,
        0,
        0,
        credit_is_balance,
    )


ROW = _row()
DOOR = _row(plugin_id="plugin-door", definition_id="def-door", name="Door")
TOKEN = _row(
    definition_id="def-token",
    name="Token",
    definition_type="service_token",
    credit_is_balance=0,
)
WORN = _row(affordances='["use","wear"]')

_COLUMNS = """
    event, plugin_id, creator_ref, definition_id, name, definition_type,
    is_fungible, definition_state, affordances, attachment_slots,
    max_supply, may_mint, instances_created, instances_destroyed,
    credit_is_balance
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-item-class-")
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
        "definition_id": "def-lamp",
        "name": "Lamp",
        "definition_type": "object",
        "is_fungible": False,
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_class(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_item_class
            ORDER BY definition_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except item_class.PluginItemDefinitionError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(result: dict[str, object], **expected: object) -> None:
    plugin_id = expected.get("plugin_id", "plugin-lamp")
    definition_type = expected.get("definition_type", "object")
    assert result["event"] == "item.definition_created"
    assert type(result["event"]) is str
    assert result["plugin_id"] == plugin_id
    assert type(result["plugin_id"]) is str
    assert result["creator_ref"] == plugin_id
    assert type(result["creator_ref"]) is str
    assert result["definition_id"] == expected.get("definition_id", "def-lamp")
    assert type(result["definition_id"]) is str
    assert result["name"] == expected.get("name", "Lamp")
    assert result["definition_type"] == definition_type
    assert type(result["definition_type"]) is str
    assert result["is_fungible"] is expected.get("is_fungible", False)
    assert result["definition_state"] == expected.get("definition_state", "active")
    assert result["affordances"] == expected.get("affordances", [])
    assert result["attachment_slots"] == expected.get("attachment_slots", [])
    assert result["max_supply"] is expected.get("max_supply", None)
    assert result["may_mint"] is expected.get("may_mint", True)
    assert result["instances_created"] is False
    assert result["instances_destroyed"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert "kind" not in result
    assert "readable" not in result
    assert "stored" not in result
    assert "accepted" not in result
    if definition_type == "service_token":
        assert result["credit_is_balance"] is False
    else:
        assert "credit_is_balance" not in result
    rendered = repr(result)
    assert "class-secret" not in rendered
    assert "class-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    folded = dumped.replace("credit_is_balance", "credit_is_closed")
    assert "class-secret" not in folded
    assert "class-unstored" not in folded
    assert "stored" not in folded
    assert "holds_sol" not in folded
    assert "writes_balance" not in folded
    assert "balance" not in folded
    assert "fee" not in folded
    assert "internal_economy" not in folded
    assert "plugin_object_semantics" not in folded


def _with(
    conn: sqlite3.Connection,
    change,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_plugin_class

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_class = wrapped
    try:
        return _store(conn, **overrides)
    finally:
        live.check_plugin_class = original


def _mutate(
    conn: sqlite3.Connection,
    change,
    **overrides: object,
) -> None:
    original = live.check_plugin_class

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_class = wrapped
    try:
        try:
            _store(conn, **overrides)
        except item_class.PluginItemDefinitionError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_class = original


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_item_class ({_COLUMNS})
        VALUES ({', '.join('?' for _ in row)})
        """,
        row,
    )


def test_a_plugin_class_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _store(conn)
    _reading(created)
    assert _rows(conn) == [ROW]
    assert _tables(conn) == ["live_plugin_item_class"]
    _stays_off(_dump(conn))


def test_the_same_definition_id_does_not_write_again() -> None:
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
        name="Door",
    )
    _reading(other, plugin_id="plugin-door", definition_id="def-door", name="Door")
    assert _rows(conn) == [DOOR, ROW]


def test_a_different_field_for_the_same_definition_id_leaves_the_row() -> None:
    conn = _private()
    _store(conn, max_supply=3)
    before = _dump(conn)
    try:
        _store(conn, max_supply=4)
    except item_class.PluginItemDefinitionError as exc:
        assert exc.code == "history_rewrite"
    else:
        raise AssertionError("history_rewrite")
    assert _dump(conn) == before
    assert _rows(conn) == [_row(max_supply=3)]


def test_the_check_defaults_still_record_the_row() -> None:
    conn = _private()
    created = live.store_plugin_class(
        conn,
        plugin_id="plugin-lamp",
        plugin_enabled=True,
        definition_id="def-lamp",
        name="Lamp",
        definition_type="object",
        is_fungible=False,
    )
    _reading(created)
    assert _rows(conn) == [ROW]


def test_a_fungible_class_with_words_and_a_supply_cap_is_stored() -> None:
    conn = _private()
    created = _store(
        conn,
        is_fungible=True,
        affordances=["use", "wear"],
        attachment_slots=["hand"],
        max_supply=0,
    )
    _reading(
        created,
        is_fungible=True,
        affordances=["use", "wear"],
        attachment_slots=["hand"],
        max_supply=0,
    )
    assert _rows(conn) == [
        _row(
            is_fungible=1,
            affordances='["use","wear"]',
            attachment_slots='["hand"]',
            max_supply=0,
        )
    ]


def test_a_state_that_is_not_active_records_may_mint_false() -> None:
    conn = _private()
    for state in ("deprecated", "suspended", "retired"):
        created = _store(
            conn,
            definition_id=f"def-{state}",
            definition_state=state,
        )
        _reading(
            created,
            definition_id=f"def-{state}",
            definition_state=state,
            may_mint=False,
        )
    assert [row[7] for row in _rows(conn)] == [
        "deprecated",
        "retired",
        "suspended",
    ]
    assert [row[11] for row in _rows(conn)] == [0, 0, 0]


def test_a_service_token_records_credit_is_balance_false() -> None:
    conn = _private()
    created = _store(
        conn,
        definition_id="def-token",
        name="Token",
        definition_type="service_token",
    )
    _reading(
        created,
        definition_id="def-token",
        name="Token",
        definition_type="service_token",
    )
    assert _rows(conn) == [TOKEN]
    _stays_off(_dump(conn))


def test_another_type_leaves_credit_is_balance_null() -> None:
    conn = _private()
    _store(conn, definition_type="wearable")
    assert _rows(conn) == [_row(definition_type="wearable")]
    assert _rows(conn)[0][14] is None


def test_an_empty_plugin_id_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "plugin_missing", plugin_id="")
    _refuses(conn, "plugin_missing", plugin_id=_Text("plugin-lamp"))


def test_a_plugin_that_is_off_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "plugin_off", plugin_enabled=False)
    _refuses(conn, "plugin_off", plugin_enabled=1)


def test_an_empty_id_name_or_type_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "id_missing", definition_id="")
    _refuses(conn, "name_missing", name="")
    _refuses(conn, "type_missing", definition_type="")
    _refuses(conn, "id_missing", definition_id=_Text("def-lamp"))


def test_a_bad_fungible_state_or_supply_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "bad_fungible", is_fungible="yes")
    _refuses(conn, "bad_state", definition_state="nope")
    _refuses(conn, "bad_state", definition_state=_Text("active"))
    _refuses(conn, "supply_cap", max_supply=True)
    _refuses(conn, "supply_cap", max_supply=False)
    _refuses(conn, "supply_cap", max_supply=-1)


def test_a_bad_affordance_or_slot_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "bad_affordance", affordances="use")
    _refuses(conn, "bad_affordance", affordances=["use", ""])
    _refuses(conn, "bad_affordance", affordances=["use", "use"])
    _refuses(conn, "bad_affordance", affordances=[_Text("use")])
    _refuses(conn, "bad_slot", attachment_slots=["hand", "hand"])


def test_a_missing_fixed_field_records_as_the_value_that_reading_requires() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        for name in (
            "event",
            "may_mint",
            "instances_created",
            "instances_destroyed",
            "affordances",
            "attachment_slots",
            "max_supply",
            "holds_sol",
            "writes_balance",
        ):
            result.pop(name, None)

    created = _with(conn, dropped)
    assert "event" not in created
    assert "may_mint" not in created
    assert created["definition_id"] == "def-lamp"
    assert _rows(conn) == [ROW]


def test_a_missing_credit_on_a_service_token_records_false() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("credit_is_balance", None)

    created = _with(
        conn,
        dropped,
        definition_id="def-token",
        name="Token",
        definition_type="service_token",
    )
    assert "credit_is_balance" not in created
    assert _rows(conn) == [TOKEN]


def test_a_missing_may_mint_on_a_retired_class_records_false() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("may_mint")

    created = _with(
        conn,
        dropped,
        definition_id="def-retired",
        definition_state="retired",
    )
    assert "may_mint" not in created
    assert created["definition_state"] == "retired"
    assert _rows(conn) == [
        _row(definition_id="def-retired", definition_state="retired", may_mint=0)
    ]


def test_a_missing_required_field_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    for field in (
        "plugin_id",
        "creator_ref",
        "definition_id",
        "name",
        "definition_type",
        "definition_state",
        "is_fungible",
    ):

        def dropped(result: dict[str, object], field: str = field) -> None:
            result.pop(field)

        _mutate(conn, dropped)

    def subclass(result: dict[str, object]) -> None:
        result["plugin_id"] = _Text("plugin-lamp")
        result["creator_ref"] = _Text("plugin-lamp")

    _mutate(conn, subclass)

    def empty(result: dict[str, object]) -> None:
        result["name"] = ""

    _mutate(conn, empty)
    assert _tables(conn) == []


def test_a_creator_ref_that_is_not_the_plugin_id_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["creator_ref"] = "plugin-door"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["creator_ref"] = _Text("plugin-lamp")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_wrong_event_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["event"] = "item.definition_added"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["event"] = _Text("item.definition_created")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_wrong_may_mint_or_instance_bit_is_history_rewrite() -> None:
    conn = _private()

    def closed(result: dict[str, object]) -> None:
        result["may_mint"] = False

    _mutate(conn, closed)

    def opened(result: dict[str, object]) -> None:
        result["may_mint"] = True

    _mutate(conn, opened, definition_id="def-old", definition_state="deprecated")

    def created(result: dict[str, object]) -> None:
        result["instances_created"] = True

    _mutate(conn, created)

    def destroyed(result: dict[str, object]) -> None:
        result["instances_destroyed"] = 0

    _mutate(conn, destroyed)
    assert _tables(conn) == []


def test_a_bad_list_or_supply_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def duplicate(result: dict[str, object]) -> None:
        result["affordances"] = ["use", "use"]

    _mutate(conn, duplicate)

    def subclass(result: dict[str, object]) -> None:
        result["affordances"] = [_Text("use")]

    _mutate(conn, subclass)

    def text(result: dict[str, object]) -> None:
        result["attachment_slots"] = "hand"

    _mutate(conn, text)

    def negative(result: dict[str, object]) -> None:
        result["max_supply"] = -1

    _mutate(conn, negative)

    def flag(result: dict[str, object]) -> None:
        result["max_supply"] = True

    _mutate(conn, flag)
    assert _tables(conn) == []


def test_credit_is_balance_true_on_a_token_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["credit_is_balance"] = True

    _mutate(
        conn,
        named,
        definition_id="def-token",
        name="Token",
        definition_type="service_token",
    )

    def number(result: dict[str, object]) -> None:
        result["credit_is_balance"] = 0

    _mutate(
        conn,
        number,
        definition_id="def-token",
        name="Token",
        definition_type="service_token",
    )
    assert _tables(conn) == []


def test_credit_is_balance_on_a_non_token_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["credit_is_balance"] = False

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["holds_sol"] = True

    _mutate(conn, named)

    def fee(result: dict[str, object]) -> None:
        result["fee"] = _Text("class-secret")

    _mutate(conn, fee)

    def balance(result: dict[str, object]) -> None:
        result["balance"] = True

    _mutate(conn, balance)

    def stored(result: dict[str, object]) -> None:
        result["stored"] = _Text("class-unstored")

    _mutate(conn, stored)
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        result["stored"] = False

    created = _with(conn, marked)
    assert created["balance"] is False
    assert created["fee"] is False
    assert created["stored"] is False
    assert _rows(conn) == [ROW]
    _stays_off(_dump(conn))


def test_a_wrong_bool_on_the_result_is_history_rewrite_and_leaves_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)

    def flipped(result: dict[str, object]) -> None:
        result["is_fungible"] = True

    _mutate(conn, flipped)
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_a_planted_different_field_is_history_rewrite_and_leaves_the_row() -> None:
    conn = _private()
    planted = list(ROW)
    planted[4] = "Door"
    _plant(conn, tuple(planted))
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_same_planted_key_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, ROW)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_planted_list_with_spaces_is_the_same_row() -> None:
    conn = _private()
    planted = list(WORN)
    planted[8] = '["use", "wear"]'
    _plant(conn, tuple(planted))
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, affordances=["use", "wear"])
    _reading(again, affordances=["use", "wear"])
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_planted_list_in_another_order_is_history_rewrite() -> None:
    conn = _private()
    planted = list(WORN)
    planted[8] = '["wear","use"]'
    _plant(conn, tuple(planted))
    before = _dump(conn)
    try:
        _store(conn, affordances=["use", "wear"])
    except item_class.PluginItemDefinitionError as exc:
        assert exc.code == "history_rewrite"
    else:
        raise AssertionError("history_rewrite")
    assert _dump(conn) == before


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_item_class SET may_mint = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_item_class")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
