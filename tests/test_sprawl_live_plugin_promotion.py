"""A plugin promotion is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_plugin_promotion as promotion  # noqa: E402
import sprawl_live_plugin_promotion as live  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    plugin_id: str = "plugin-lamp",
    need: str = "persistence",
    primitive: str = "waypoint",
    generally_useful: int = 1,
) -> tuple[object, ...]:
    return (
        "plugin_promotion",
        plugin_id,
        need,
        primitive,
        1,
        generally_useful,
        generally_useful,
        generally_useful,
        0,
        0,
        1,
        1,
    )


ROW = _row()
DOOR = _row(plugin_id="plugin-door")
QUIET = _row(primitive="one-off", generally_useful=0)
ENFORCE = _row(need="enforcement")
TRANSPORT = _row(need="transport")

_COLUMNS = """
    kind, plugin_id, need, primitive, described, generally_useful,
    generic_surface, plugins_may_use, disguise, hardcoded,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-promotion-")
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
        "need": "persistence",
        "primitive": "waypoint",
        "described": True,
        "generally_useful": True,
        "generic_surface": True,
        "plugins_may_use": True,
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_promotion(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_promotion
            ORDER BY plugin_id, need, primitive
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except promotion.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    plugin_id: str = "plugin-lamp",
    need: str = "persistence",
    primitive: str = "waypoint",
    generally_useful: bool = True,
) -> None:
    assert result["kind"] == "plugin_promotion"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert result["plugin_id"] == plugin_id
    assert type(result["plugin_id"]) is str
    assert result["need"] == need
    assert type(result["need"]) is str
    assert result["primitive"] == primitive
    assert type(result["primitive"]) is str
    assert result["described"] is True
    assert result["generally_useful"] is generally_useful
    assert result["generic_surface"] is generally_useful
    assert result["plugins_may_use"] is generally_useful
    assert result["disguise"] is False
    assert result["hardcoded"] is False
    assert result["promotes"] is False
    assert result["joins"] is False
    assert result["installs"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    rendered = repr(result)
    assert "promotion-secret" not in rendered
    assert "promotion-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "promotion-secret" not in dumped
    assert "promotion-unstored" not in dumped
    assert "stored" not in dumped
    assert "promotes" not in dumped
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
    original = live.check_plugin_promotion

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_promotion = wrapped
    try:
        return _store(conn, **overrides)
    finally:
        live.check_plugin_promotion = original


def _mutate(
    conn: sqlite3.Connection,
    change,
    **overrides: object,
) -> None:
    original = live.check_plugin_promotion

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_promotion = wrapped
    try:
        try:
            _store(conn, **overrides)
        except promotion.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_promotion = original


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_promotion ({_COLUMNS})
        VALUES ({', '.join('?' for _ in row)})
        """,
        row,
    )


def test_a_plugin_promotion_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _store(conn)
    _reading(created)
    assert _rows(conn) == [ROW]
    assert _tables(conn) == ["live_plugin_promotion"]
    _stays_off(_dump(conn))


def test_the_same_triple_does_not_write_again() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, promotes=False, joins=False, holds_sol=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_another_plugin_id_is_another_row() -> None:
    conn = _private()
    _store(conn)
    other = _store(conn, plugin_id="plugin-door")
    _reading(other, plugin_id="plugin-door")
    assert _rows(conn) == [DOOR, ROW]


def test_another_need_is_another_row() -> None:
    conn = _private()
    _store(conn)
    other = _store(conn, need="transport")
    _reading(other, need="transport")
    assert _rows(conn) == [ROW, TRANSPORT]


def test_another_primitive_is_another_row() -> None:
    conn = _private()
    _store(conn)
    other = _store(
        conn,
        primitive="one-off",
        generally_useful=False,
        generic_surface=False,
        plugins_may_use=False,
    )
    _reading(other, primitive="one-off", generally_useful=False)
    assert _rows(conn) == [QUIET, ROW]


def test_each_need_is_its_own_row() -> None:
    conn = _private()
    for need in ("enforcement", "persistence", "transport"):
        seen = _store(conn, need=need)
        _reading(seen, need=need)
    assert _rows(conn) == [ENFORCE, ROW, TRANSPORT]


def test_a_primitive_the_check_accepts_is_stored_as_returned() -> None:
    conn = _private()
    created = _store(conn, primitive="   ")
    _reading(created, primitive="   ")
    assert _rows(conn) == [_row(primitive="   ")]


def test_the_check_defaults_still_record_the_row() -> None:
    conn = _private()
    created = live.store_plugin_promotion(
        conn,
        plugin_id="plugin-lamp",
        need="persistence",
        primitive="waypoint",
        described=True,
        generally_useful=True,
        generic_surface=True,
        plugins_may_use=True,
    )
    _reading(created)
    assert _rows(conn) == [ROW]


def test_an_empty_plugin_id_is_checked_first() -> None:
    conn = _private()
    _refuses(conn, "plugin_id_missing", plugin_id="", need="")
    _refuses(conn, "plugin_id_missing", plugin_id="", primitive="room")
    _refuses(conn, "plugin_id_missing", plugin_id=_Text("plugin-lamp"))


def test_a_bad_need_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "bad_need", need="")
    _refuses(conn, "bad_need", need=_Text("persistence"))
    _refuses(conn, "bad_need", need="Persistence")
    _refuses(conn, "bad_need", need="storage")


def test_a_bad_primitive_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "primitive_missing", primitive="")
    _refuses(conn, "primitive_missing", primitive=_Text("waypoint"))
    for surface in (
        "room",
        "object",
        "channel",
        "position",
        "manifest",
        "permission",
        "client_view",
    ):
        _refuses(conn, "existing_surface", primitive=surface)
    _refuses(conn, "not_just_a_plugin", primitive="plugin")
    _refuses(conn, "not_just_a_plugin", primitive="just_a_plugin")
    _refuses(conn, "not_just_a_plugin", primitive="just a plugin")


def test_a_useful_primitive_that_is_not_generic_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "not_generic", generic_surface=False)
    _refuses(conn, "not_usable", plugins_may_use=False)
    _refuses(conn, "generally_useful", generally_useful="yes")
    _refuses(conn, "generic_surface", generic_surface=1)
    _refuses(conn, "plugins_may_use", plugins_may_use="yes")


def test_a_primitive_that_is_not_useful_and_still_a_surface_writes_nothing() -> None:
    conn = _private()
    _refuses(
        conn,
        "not_useful",
        generally_useful=False,
        generic_surface=True,
        plugins_may_use=False,
    )
    _refuses(
        conn,
        "not_useful",
        generally_useful=False,
        generic_surface=False,
        plugins_may_use=True,
    )


def test_described_false_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "described", described="yes")
    _refuses(conn, "not_described", described=False)


def test_a_disguise_or_hardcoded_logic_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "disguise", disguise="no")
    _refuses(conn, "disguise", disguise=True)
    _refuses(conn, "hardcoded", hardcoded=1)
    _refuses(conn, "hardcoded", hardcoded=True)


def test_promoting_the_primitive_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "promotes", promotes="no")
    _refuses(conn, "does_not_promote", promotes=True)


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


def test_a_missing_fixed_field_records_the_row() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        for name in (
            "kind",
            "described",
            "generic_surface",
            "plugins_may_use",
            "disguise",
            "hardcoded",
            "promotes",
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
    assert "described" not in created
    assert "promotes" not in created
    assert created["generally_useful"] is True
    assert _rows(conn) == [ROW]


def test_a_missing_match_on_a_quiet_reading_records_false() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("generic_surface")
        result.pop("plugins_may_use")

    created = _with(
        conn,
        dropped,
        primitive="one-off",
        generally_useful=False,
        generic_surface=False,
        plugins_may_use=False,
    )
    assert "generic_surface" not in created
    assert "plugins_may_use" not in created
    assert created["generally_useful"] is False
    assert _rows(conn) == [QUIET]


def test_a_missing_generally_useful_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("generally_useful")

    _mutate(conn, dropped)
    assert _tables(conn) == []


def test_a_missing_plugin_id_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("plugin_id")

    _mutate(conn, dropped)
    assert _tables(conn) == []


def test_a_missing_need_or_primitive_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def dropped_need(result: dict[str, object]) -> None:
        result.pop("need")

    _mutate(conn, dropped_need)

    def dropped_primitive(result: dict[str, object]) -> None:
        result.pop("primitive")

    _mutate(conn, dropped_primitive)
    assert _tables(conn) == []


def test_a_returned_need_or_primitive_that_is_not_plain_is_history_rewrite() -> None:
    conn = _private()

    def empty_need(result: dict[str, object]) -> None:
        result["need"] = ""

    _mutate(conn, empty_need)

    def subclass_need(result: dict[str, object]) -> None:
        result["need"] = _Text("persistence")

    _mutate(conn, subclass_need)

    def empty_primitive(result: dict[str, object]) -> None:
        result["primitive"] = ""

    _mutate(conn, empty_primitive)

    def subclass_primitive(result: dict[str, object]) -> None:
        result["primitive"] = _Text("waypoint")

    _mutate(conn, subclass_primitive)

    def surface(result: dict[str, object]) -> None:
        result["primitive"] = "room"

    _mutate(conn, surface)

    def disguise(result: dict[str, object]) -> None:
        result["primitive"] = "just a plugin"

    _mutate(conn, disguise)
    assert _tables(conn) == []


def test_a_bool_that_does_not_match_generally_useful_is_history_rewrite() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)

    def flipped(result: dict[str, object]) -> None:
        result["generic_surface"] = False

    _mutate(conn, flipped)
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_a_false_described_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def flipped(result: dict[str, object]) -> None:
        result["described"] = False

    _mutate(conn, flipped)
    assert _tables(conn) == []


def test_a_true_disguise_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def flipped(result: dict[str, object]) -> None:
        result["disguise"] = True

    _mutate(conn, flipped)

    def named(result: dict[str, object]) -> None:
        result["hardcoded"] = _Text("no")

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_kind_that_is_not_the_plain_string_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "plugin_may"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("plugin_promotion")

    _mutate(conn, subclass)

    def other(result: dict[str, object]) -> None:
        result["kind"] = _Text("other")

    _mutate(conn, other)
    assert _tables(conn) == []


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)

    def named(result: dict[str, object]) -> None:
        result["readable"] = False

    _mutate(conn, named)
    assert _dump(conn) == before


def test_a_readable_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["readable"] = _Text("promotion-unstored")

    _mutate(conn, named)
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
        result["stored"] = _Text("promotion-unstored")

    created = _with(conn, named)
    assert created["stored"] == "promotion-unstored"
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["holds_sol"] = True

    _mutate(conn, named)

    def fee(result: dict[str, object]) -> None:
        result["fee"] = _Text("promotion-secret")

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


def test_a_true_accepted_bit_on_the_result_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["accepted"] = True

    created = _with(conn, named)
    assert created["accepted"] is True
    assert _rows(conn) == [ROW]


def test_a_planted_different_bool_is_history_rewrite_and_leaves_the_row() -> None:
    conn = _private()
    planted = list(ROW)
    planted[4] = 0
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


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ROW)
    planted[10] = 0
    _plant(conn, tuple(planted))
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_promotion SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_promotion")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
