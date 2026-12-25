"""A plugin allowance is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_plugin_may as allowance  # noqa: E402
import sprawl_live_plugin_may as live  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    plugin_id: str = "plugin-lamp",
    act: str = "manifest",
) -> tuple[object, ...]:
    return (
        "plugin_may",
        plugin_id,
        act,
        0,
        0,
        0,
        0,
        1,
        1,
    )


ROW = _row()
DOOR = _row(plugin_id="plugin-door")
DATA = _row(act="local_data")

_COLUMNS = """
    kind, plugin_id, act, replaces_class, destroys_instances,
    gets_balance, pays, accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-may-")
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
        "act": "manifest",
        "replaces_class": False,
        "destroys_instances": False,
        "gets_balance": False,
        "pays": False,
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_may(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_may
            ORDER BY plugin_id, act
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except allowance.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    plugin_id: str = "plugin-lamp",
    act: str = "manifest",
) -> None:
    assert result["kind"] == "plugin_may"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert result["plugin_id"] == plugin_id
    assert type(result["plugin_id"]) is str
    assert result["act"] == act
    assert type(result["act"]) is str
    assert result["replaces_class"] is False
    assert result["destroys_instances"] is False
    assert result["gets_balance"] is False
    assert result["pays"] is False
    assert result["performs"] is False
    assert result["joins"] is False
    assert result["installs"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    rendered = repr(result)
    assert "may-secret" not in rendered
    assert "may-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    folded = dumped.replace("gets_balance", "gets_closed")
    assert "may-secret" not in folded
    assert "may-unstored" not in folded
    assert "stored" not in folded
    assert "performs" not in folded
    assert "holds_sol" not in folded
    assert "writes_balance" not in folded
    assert "routes_sol" not in folded
    assert "joins" not in folded
    assert "installs" not in folded
    assert "balance" not in folded
    assert "fee" not in folded
    assert "internal_economy" not in folded
    assert "plugin_object_semantics" not in folded


def _with(
    conn: sqlite3.Connection,
    change,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_plugin_may

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_may = wrapped
    try:
        return _store(conn, **overrides)
    finally:
        live.check_plugin_may = original


def _mutate(
    conn: sqlite3.Connection,
    change,
    **overrides: object,
) -> None:
    original = live.check_plugin_may

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_may = wrapped
    try:
        try:
            _store(conn, **overrides)
        except allowance.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_may = original


def test_a_plugin_allowance_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _store(conn)
    _reading(created)
    assert created["plugin_id"] == "plugin-lamp"
    assert created["act"] == "manifest"
    assert _rows(conn) == [ROW]
    assert _tables(conn) == ["live_plugin_may"]
    _stays_off(_dump(conn))


def test_the_same_plugin_id_and_act_does_not_write_again() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, performs=False, joins=False, holds_sol=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_another_plugin_id_is_another_row() -> None:
    conn = _private()
    _store(conn)
    other = _store(conn, plugin_id="plugin-door")
    _reading(other, plugin_id="plugin-door")
    assert _rows(conn) == [DOOR, ROW]


def test_another_act_is_another_row() -> None:
    conn = _private()
    _store(conn)
    other = _store(conn, act="local_data")
    _reading(other, act="local_data")
    assert _rows(conn) == [DATA, ROW]


def test_each_allowed_act_is_its_own_row() -> None:
    conn = _private()
    acts = (
        "channel",
        "client_command",
        "client_view",
        "control_surface",
        "item_addition",
        "item_class",
        "local_data",
        "manifest",
        "object",
        "object_kind",
        "position",
        "relay",
        "render",
        "room",
        "subscribe",
    )
    for act in acts:
        seen = _store(conn, act=act)
        _reading(seen, act=act)
    assert [row[2] for row in _rows(conn)] == list(acts)


def test_the_check_defaults_still_record_the_row() -> None:
    conn = _private()
    created = live.store_plugin_may(
        conn,
        plugin_id="plugin-lamp",
        act="manifest",
    )
    _reading(created)
    assert _rows(conn) == [ROW]


def test_an_empty_plugin_id_is_checked_before_the_act() -> None:
    conn = _private()
    _refuses(conn, "plugin_id_missing", plugin_id="", act="")
    _refuses(conn, "plugin_id_missing", plugin_id="", act="balance")
    _refuses(
        conn,
        "plugin_id_missing",
        plugin_id=_Text("plugin-lamp"),
        act="kernel",
    )
    _refuses(conn, "plugin_id_missing", plugin_id=_Text("plugin-lamp"))


def test_an_empty_act_or_a_subclass_is_bad_act_before_the_refused_names() -> None:
    conn = _private()
    _refuses(conn, "bad_act", act="")
    _refuses(conn, "bad_act", act=_Text("manifest"))
    _refuses(conn, "bad_act", act=_Text("balance"))
    _refuses(conn, "bad_act", act=_Text("kernel"))
    _refuses(conn, "bad_act", act="Manifest")
    _refuses(conn, "bad_act", act="   ")


def test_a_refused_act_name_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "gets_balance", act="balance")
    _refuses(conn, "not_a_balance", act="service_token")
    _refuses(conn, "fee_program", act="sol_payment")
    _refuses(conn, "fee_program", act="payment")
    _refuses(conn, "core_table", act="core_table")
    _refuses(conn, "custom_route", act="custom_route")
    _refuses(conn, "private_transport", act="private_transport")
    _refuses(conn, "mutates_kernel", act="kernel")
    _refuses(conn, "bad_act", act="workshop")


def test_an_item_class_that_replaces_or_destroys_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "replaces_class", replaces_class="no", act="item_class")
    _refuses(conn, "replaces_class", replaces_class=True, act="item_addition")
    _refuses(
        conn,
        "destroys_instances",
        destroys_instances=1,
        act="item_class",
    )
    _refuses(
        conn,
        "destroys_instances",
        destroys_instances=True,
        act="item_addition",
    )


def test_a_balance_or_a_payment_on_the_input_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "gets_balance", gets_balance="no")
    _refuses(conn, "gets_balance", gets_balance=True)
    _refuses(conn, "pays", pays=1)
    _refuses(conn, "fee_program", pays=True)
    _refuses(conn, "holds_sol", holds_sol="no")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=1)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_performing_the_act_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "performs", performs="no")
    _refuses(conn, "does_not_perform", performs=True)


def test_a_join_or_an_install_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "joins", joins="no")
    _refuses(conn, "does_not_join", joins=True)
    _refuses(conn, "installs", installs=1)
    _refuses(conn, "does_not_install", installs=True)


def test_a_missing_fixed_field_records_as_false() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        for name in (
            "kind",
            "replaces_class",
            "destroys_instances",
            "gets_balance",
            "pays",
            "performs",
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
    assert "replaces_class" not in created
    assert "performs" not in created
    assert created["plugin_id"] == "plugin-lamp"
    assert created["act"] == "manifest"
    assert _rows(conn) == [ROW]


def test_a_missing_plugin_id_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("plugin_id")

    _mutate(conn, dropped)
    assert _tables(conn) == []


def test_a_missing_act_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("act")

    _mutate(conn, dropped)
    assert _tables(conn) == []


def test_a_returned_act_that_is_not_one_of_the_fifteen_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["act"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["act"] = _Text("manifest")

    _mutate(conn, subclass)

    def refused(result: dict[str, object]) -> None:
        result["act"] = "balance"

    _mutate(conn, refused)
    assert _tables(conn) == []


def test_a_true_closed_bool_on_the_result_is_history_rewrite_and_leaves_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)

    def flipped(result: dict[str, object]) -> None:
        result["replaces_class"] = True

    _mutate(conn, flipped)
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_a_bool_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["pays"] = _Text("no")

    _mutate(conn, named)

    def performed(result: dict[str, object]) -> None:
        result["performs"] = _Text("no")

    _mutate(conn, performed)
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


def test_a_kind_that_is_not_plugin_may_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "plugin_definition"

    created = _with(conn, named)
    assert created["kind"] == "plugin_definition"
    assert _tables(conn) == []


def test_a_kind_subclass_of_plugin_may_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _Text("plugin_may")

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
        result["readable"] = _Text("may-unstored")

    created = _with(conn, named)
    assert created["readable"] == "may-unstored"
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
        result["stored"] = _Text("may-unstored")

    created = _with(conn, named)
    assert created["stored"] == "may-unstored"
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["holds_sol"] = True

    _mutate(conn, named)

    def fee(result: dict[str, object]) -> None:
        result["fee"] = _Text("may-secret")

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


def test_a_false_accepted_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["accepted"] = False

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_planted_different_bool_is_history_rewrite_and_leaves_the_row() -> None:
    conn = _private()
    planted = list(ROW)
    planted[3] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_may ({_COLUMNS})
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
        INSERT INTO live_plugin_may ({_COLUMNS})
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
    planted[7] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_may ({_COLUMNS})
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
        conn.execute("UPDATE live_plugin_may SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_may")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
