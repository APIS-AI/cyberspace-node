"""A plugin inspect is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_plugin_inspect as inspect  # noqa: E402
import sprawl_live_plugin_inspect as live  # noqa: E402


class _Text(str):
    pass


class _Map(dict):
    pass


def _row(
    *,
    plugin_id: str = "bouncer",
    surface_kind: str = "room",
    target_key: str = "room_id",
) -> tuple[object, ...]:
    return (
        "plugin_inspect",
        plugin_id,
        surface_kind,
        target_key,
        0,
        1,
        1,
    )


ROOM = _row()
OBJECT = _row(surface_kind="object", target_key="object_id")
PERM_NODE = _row(surface_kind="permission_surface", target_key="node_id")
PERM_ROOM = _row(surface_kind="permission_surface", target_key="room_id")
CONTEXT = _row(surface_kind="plugin_context", target_key="plugin_id")
LAMP = _row(plugin_id="lamp", surface_kind="object", target_key="object_id")

_COLUMNS = """
    kind, plugin_id, surface_kind, target_key, implemented, accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-inspect-")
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


def _named(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "plugin_id": "bouncer",
        "surface_kind": "room",
        "target": {"room_id": "inspect-secret"},
    }
    fields.update(overrides)
    return fields


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_inspect(conn, **_named(**overrides))


def _save_object(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields = _named(
        surface_kind="object",
        target={"object_id": "inspect-secret"},
    )
    fields.update(overrides)
    return live.store_plugin_inspect(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_inspect
            ORDER BY plugin_id, surface_kind, target_key
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _save(conn, **overrides)
    except inspect.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    plugin_id: str = "bouncer",
    surface_kind: str = "room",
    target_key: str = "room_id",
) -> None:
    assert result["kind"] == "plugin_inspect"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert "stores" not in result
    assert result["joins"] is False
    assert result["implemented"] is False
    assert result["inspects"] is False
    assert result["plugin_id"] == plugin_id
    assert type(result["plugin_id"]) is str
    assert result["surface_kind"] == surface_kind
    assert type(result["surface_kind"]) is str
    assert result["target_key"] == target_key
    assert type(result["target_key"]) is str
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    rendered = repr(result)
    assert "inspect-secret" not in rendered
    assert "inspect-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "inspect-secret" not in dumped
    assert "inspect-unstored" not in dumped
    assert "stored" not in dumped
    assert "inspects" not in dumped
    assert "joins" not in dumped
    assert "stores" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "fee INTEGER" not in dumped
    assert ", fee " not in dumped


def _with(
    conn: sqlite3.Connection,
    change,
    save=_save,
) -> dict[str, object]:
    original = live.check_plugin_inspect

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_inspect = wrapped
    try:
        return save(conn)
    finally:
        live.check_plugin_inspect = original


def _mutate(conn: sqlite3.Connection, change, save=_save) -> None:
    original = live.check_plugin_inspect

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_inspect = wrapped
    try:
        try:
            save(conn)
        except inspect.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_inspect = original


def test_an_inspect_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(conn)
    _reading(created)
    assert _rows(conn) == [ROOM]
    assert _tables(conn) == ["live_plugin_inspect"]
    _stays_off(_dump(conn))


def test_the_same_triple_does_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn, inspects=False, joins=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_another_surface_is_another_row() -> None:
    conn = _private()
    _save(conn)
    other = _save_object(conn)
    _reading(other, surface_kind="object", target_key="object_id")
    node = live.store_plugin_inspect(
        conn,
        plugin_id="bouncer",
        surface_kind="permission_surface",
        target={"node_id": "inspect-secret"},
    )
    _reading(node, surface_kind="permission_surface", target_key="node_id")
    room = live.store_plugin_inspect(
        conn,
        plugin_id="bouncer",
        surface_kind="permission_surface",
        target={"room_id": "inspect-secret"},
    )
    _reading(room, surface_kind="permission_surface", target_key="room_id")
    context = live.store_plugin_inspect(
        conn,
        plugin_id="bouncer",
        surface_kind="plugin_context",
        target={"plugin_id": "inspect-secret"},
    )
    _reading(context, surface_kind="plugin_context", target_key="plugin_id")
    lamp = live.store_plugin_inspect(
        conn,
        plugin_id="lamp",
        surface_kind="object",
        target={"object_id": "lamp"},
    )
    _reading(lamp, plugin_id="lamp", surface_kind="object", target_key="object_id")
    assert _rows(conn) == [OBJECT, PERM_NODE, PERM_ROOM, CONTEXT, ROOM, LAMP]
    _stays_off(_dump(conn))


def test_each_surface_is_a_row() -> None:
    conn = _private()
    pairs = (
        ("room", {"room_id": "inspect-secret"}, "room_id"),
        ("object", {"object_id": "inspect-secret"}, "object_id"),
        ("permission_surface", {"room_id": "inspect-secret"}, "room_id"),
        ("permission_surface", {"node_id": "inspect-secret"}, "node_id"),
        ("plugin_context", {"plugin_id": "inspect-secret"}, "plugin_id"),
    )
    for surface, target, key in pairs:
        created = live.store_plugin_inspect(
            conn,
            plugin_id="bouncer",
            surface_kind=surface,
            target=target,
        )
        _reading(created, surface_kind=surface, target_key=key)
    assert _rows(conn) == [OBJECT, PERM_NODE, PERM_ROOM, CONTEXT, ROOM]


def test_a_key_subclass_records_the_plain_key() -> None:
    conn = _private()
    created = live.store_plugin_inspect(
        conn,
        plugin_id="bouncer",
        surface_kind="room",
        target={_Text("room_id"): "inspect-secret"},
    )
    assert created["target_key"] == "room_id"
    assert type(created["target_key"]) is not str
    assert "inspect-secret" not in repr(created)
    assert _rows(conn) == [ROOM]
    _stays_off(_dump(conn))
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_returned_key_subclass_records_the_plain_key() -> None:
    conn = _private()
    created = _with(
        conn,
        lambda result: result.__setitem__("target_key", _Text("room_id")),
    )
    assert created["target_key"] == "room_id"
    assert type(created["target_key"]) is not str
    assert _rows(conn) == [ROOM]


def test_a_triple_the_check_accepts_is_not_stripped() -> None:
    conn = _private()
    created = live.store_plugin_inspect(
        conn,
        plugin_id="plugin-2",
        surface_kind="object",
        target={"object_id": "lamp_9"},
    )
    _reading(
        created,
        plugin_id="plugin-2",
        surface_kind="object",
        target_key="object_id",
    )
    assert _rows(conn) == [
        _row(plugin_id="plugin-2", surface_kind="object", target_key="object_id")
    ]


def test_the_check_defaults_still_record_the_row() -> None:
    conn = _private()
    created = live.store_plugin_inspect(
        conn,
        plugin_id="bouncer",
        surface_kind="room",
        target={"room_id": "inspect-secret"},
    )
    _reading(created)
    assert created["implemented"] is False
    assert created["inspects"] is False
    assert "stores" not in created
    assert _rows(conn) == [ROOM]


def test_an_empty_plugin_id_is_checked_first() -> None:
    conn = _private()
    _refuses(conn, "plugin_id_missing", plugin_id="")
    _refuses(conn, "plugin_id_missing", plugin_id=None)
    _refuses(conn, "plugin_id_missing", plugin_id=_Text("bouncer"))
    _refuses(
        conn,
        "plugin_id_missing",
        plugin_id="",
        surface_kind="world",
        target={},
    )
    _refuses(conn, "plugin_id_missing", plugin_id="", implemented=True)


def test_a_bad_surface_is_next() -> None:
    conn = _private()
    _refuses(conn, "bad_surface", surface_kind="")
    _refuses(conn, "bad_surface", surface_kind="world")
    _refuses(conn, "bad_surface", surface_kind=None)
    _refuses(conn, "bad_surface", surface_kind=_Text("room"))
    _refuses(conn, "bad_surface", surface_kind="world", target={})
    _refuses(conn, "bad_surface", surface_kind="balance", implemented=True)


def test_a_bad_target_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "bad_target", target=None)
    _refuses(conn, "bad_target", target={})
    _refuses(conn, "bad_target", target=_Map({"room_id": "inspect-secret"}))
    _refuses(conn, "bad_target", target={"room_id": ""})
    _refuses(conn, "bad_target", target={"room_id": _Text("inspect-secret")})
    _refuses(conn, "bad_target", target={"room_id": 1})
    _refuses(
        conn,
        "bad_target",
        target={"room_id": "inspect-secret", "object_id": "lamp"},
    )
    _refuses(conn, "bad_target", target={"object_id": "lamp"})
    _refuses(conn, "bad_target", target={_Text("object_id"): "lamp"})


def test_a_claim_that_inspect_is_implemented_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "implemented", implemented="yes", inspects=True)
    _refuses(conn, "implemented", implemented=None)
    _refuses(conn, "implemented", implemented=1)
    _refuses(
        conn,
        "unsupported_op",
        target={"room_id": "inspect-secret"},
        implemented=True,
    )


def test_a_flag_that_is_not_a_bool_is_checked_before_its_refusal() -> None:
    conn = _private()
    _refuses(conn, "inspects", inspects="yes", joins=True)
    _refuses(conn, "does_not_inspect", inspects=True)
    _refuses(conn, "joins", joins="yes")
    _refuses(conn, "does_not_join", joins=True)
    _refuses(conn, "stores", stores="yes")
    _refuses(conn, "does_not_store", stores=True)
    _refuses(conn, "holds_sol", holds_sol="yes")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance="yes")
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol="yes")
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_missing_or_bad_id_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("plugin_id"))
    _mutate(conn, lambda result: result.__setitem__("plugin_id", ""))
    _mutate(conn, lambda result: result.__setitem__("plugin_id", _Text("bouncer")))
    assert _tables(conn) == []


def test_a_bad_surface_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("surface_kind"))
    _mutate(conn, lambda result: result.__setitem__("surface_kind", ""))
    _mutate(conn, lambda result: result.__setitem__("surface_kind", "world"))
    _mutate(conn, lambda result: result.__setitem__("surface_kind", _Text("room")))
    _mutate(conn, lambda result: result.__setitem__("surface_kind", _Text("other")))
    assert _tables(conn) == []


def test_a_bad_target_key_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("target_key"))
    _mutate(conn, lambda result: result.__setitem__("target_key", ""))
    _mutate(conn, lambda result: result.__setitem__("target_key", "object_id"))
    _mutate(conn, lambda result: result.__setitem__("target_key", _Text("object_id")))
    _mutate(conn, lambda result: result.__setitem__("target_key", _Text("other")))
    _mutate(conn, lambda result: result.__setitem__("target_key", 1))
    assert _tables(conn) == []


def test_a_true_implemented_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("implemented", True))
    _mutate(conn, lambda result: result.__setitem__("implemented", 0))
    _mutate(conn, lambda result: result.__setitem__("implemented", "no"))
    _mutate(conn, lambda result: result.__setitem__("implemented", _Text("no")))
    assert _tables(conn) == []


def test_a_missing_implemented_bit_records_false() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("implemented"))
    assert "implemented" not in created
    assert _rows(conn) == [ROOM]


def test_a_kind_that_is_not_plugin_inspect_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_unsubscribe"))
    assert _tables(conn) == []


def test_a_kind_subclass_of_plugin_inspect_is_history_rewrite() -> None:
    conn = _private()
    _mutate(
        conn,
        lambda result: result.__setitem__("kind", _Text("plugin_inspect")),
    )
    assert _tables(conn) == []


def test_a_kind_subclass_of_another_word_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("other")))
    assert _tables(conn) == []


def test_a_missing_kind_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("kind"))
    assert "kind" not in created
    assert _rows(conn) == [ROOM]


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", False))
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", 1))
    assert _tables(conn) == []


def test_a_missing_readable_bit_records_true() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("readable"))
    assert "readable" not in created
    assert _rows(conn) == [ROOM]


def test_a_stored_bit_that_is_true_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("stored", True))
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("inspect-unstored")

    created = _with(conn, named)
    assert created["stored"] == "inspect-unstored"
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("joins", True))
    _mutate(conn, lambda result: result.__setitem__("inspects", True))
    _mutate(conn, lambda result: result.__setitem__("stores", True))
    _mutate(conn, lambda result: result.__setitem__("holds_sol", _Text("no")))
    _mutate(conn, lambda result: result.__setitem__("fee", _Text("inspect-secret")))
    _mutate(conn, lambda result: result.__setitem__("balance", True))
    _mutate(conn, lambda result: result.__setitem__("internal_economy", True))
    _mutate(conn, lambda result: result.__setitem__("plugin_object_semantics", True))
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["inspects"] = False
        result["stores"] = False
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False

    created = _with(conn, marked)
    assert created["inspects"] is False
    assert created["fee"] is False
    assert created["kind"] == "plugin_inspect"
    assert _rows(conn) == [ROOM]
    _stays_off(_dump(conn))


def test_a_missing_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("joins")
        result.pop("inspects")
        result.pop("holds_sol")
        result.pop("writes_balance")
        result.pop("routes_sol")
        result.pop("stored")

    created = _with(conn, dropped)
    assert "joins" not in created
    assert "stored" not in created
    assert _rows(conn) == [ROOM]


def test_a_present_accepted_bit_that_is_true_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.__setitem__("accepted", True))
    assert created["accepted"] is True
    assert _rows(conn) == [ROOM]


def test_a_false_accepted_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    _mutate(conn, lambda result: result.__setitem__("accepted", 1))
    assert _tables(conn) == []


def test_a_planted_implemented_bit_that_differs_leaves_the_row() -> None:
    conn = _private()
    planted = list(ROOM)
    planted[4] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_inspect ({_COLUMNS})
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
        INSERT INTO live_plugin_inspect ({_COLUMNS})
        VALUES ({', '.join('?' for _ in ROOM)})
        """,
        ROOM,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ROOM)
    planted[5] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_inspect ({_COLUMNS})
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
    _save(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_inspect SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_inspect")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before


def test_positional_arguments_are_refused() -> None:
    conn = _private()
    try:
        live.store_plugin_inspect(conn, "bouncer", "room", {"room_id": "room-1"})
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
