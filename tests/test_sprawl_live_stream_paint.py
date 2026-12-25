"""A stream paint is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_stream_paint as live  # noqa: E402
import sprawl_stream_paint as paint  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    node_id: str = "node-1",
    plugin_id: str = "plugin-1",
    paint_name: str = "matrix_game",
    on_top: int = 1,
    built: int = 0,
    produces: int = 0,
    pixels_on_node: int = 0,
    mesh_on_wire: int = 0,
    hud_in_model: int = 0,
) -> tuple[object, ...]:
    return (
        "stream_paint",
        node_id,
        plugin_id,
        paint_name,
        on_top,
        built,
        produces,
        pixels_on_node,
        mesh_on_wire,
        hud_in_model,
        1,
        1,
    )


ON_TOP = _row()
SKELETON = _row(paint_name="skeleton")
CAMERA = _row(paint_name="camera")
OTHER_PLUGIN = _row(plugin_id="plugin-2")
OTHER_NODE = _row(node_id="node-2")

_COLUMNS = """
    kind, node_id, plugin_id, paint,
    on_top, built, produces,
    pixels_on_node, mesh_on_wire, hud_in_model,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "plugin_id": "plugin-1",
        "paint": "matrix_game",
        "on_top": True,
    }
    fields.update(overrides)
    return live.store_stream_paint(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_stream_paint'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_stream_paint
            ORDER BY node_id, plugin_id, paint
            """
        )
    ]


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[0])
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
    ]


def _mutate(conn: sqlite3.Connection, edit, **overrides: object) -> None:
    original = live.check_stream_paint

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_paint = wrapped
    try:
        with pytest.raises(paint.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_stream_paint = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_stream_paint

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_paint = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_stream_paint = original


def test_paint_stays_on_top_of_the_stream() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "stream_paint"
    assert created["stored"] is False
    assert created["joins"] is False
    assert created["on_top"] is True
    assert created["built"] is False
    assert created["produces"] is False
    assert created["pixels_on_node"] is False
    assert created["mesh_on_wire"] is False
    assert created["hud_in_model"] is False
    assert created["node_id"] == "node-1"
    assert created["plugin_id"] == "plugin-1"
    assert created["paint"] == "matrix_game"
    again = _save(conn)
    assert again["stored"] is False
    assert again["on_top"] is True
    assert _rows(conn) == [ON_TOP]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_stream_paint)")
    ]
    assert names == [
        "kind",
        "node_id",
        "plugin_id",
        "paint",
        "on_top",
        "built",
        "produces",
        "pixels_on_node",
        "mesh_on_wire",
        "hud_in_model",
        "accepted",
        "readable",
    ]
    assert "balance" not in names
    assert "fee" not in names
    assert "joins" not in names


def test_the_same_plugin_with_another_paint_is_another_row() -> None:
    conn = _private()
    game = _save(conn)
    bones = _save(conn, paint="skeleton")
    lens = _save(conn, paint="camera")
    assert game["paint"] == "matrix_game"
    assert bones["paint"] == "skeleton"
    assert lens["paint"] == "camera"
    assert lens["built"] is False
    assert lens["stored"] is False
    again = _save(conn, paint="skeleton")
    assert again["stored"] is False
    assert _rows(conn) == [CAMERA, ON_TOP, SKELETON]


def test_another_plugin_and_node_are_other_rows() -> None:
    conn = _private()
    first = _save(conn)
    plugin = _save(conn, plugin_id="plugin-2")
    node = _save(conn, node_id="node-2")
    assert first["plugin_id"] == "plugin-1"
    assert plugin["plugin_id"] == "plugin-2"
    assert node["node_id"] == "node-2"
    assert node["stored"] is False
    assert _rows(conn) == [ON_TOP, OTHER_PLUGIN, OTHER_NODE]


def test_a_non_bool_pixels_mesh_or_hud_input_still_records() -> None:
    conn = _private()
    created = _save(
        conn,
        pixels_on_node=1,
        mesh_on_wire=0,
        hud_in_model="no",
    )
    assert created["pixels_on_node"] is False
    assert created["mesh_on_wire"] is False
    assert created["hud_in_model"] is False
    assert created["stored"] is False
    assert _rows(conn) == [ON_TOP]


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert created["produces"] is False
    assert _rows(conn) == [ON_TOP]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"node_id": ""}, "id_missing"),
        ({"node_id": None}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"plugin_id": ""}, "id_missing"),
        ({"plugin_id": None}, "id_missing"),
        ({"plugin_id": _Text("plugin-1")}, "id_missing"),
        ({"paint": ""}, "bad_paint"),
        ({"paint": None}, "bad_paint"),
        ({"paint": _Text("matrix_game")}, "bad_paint"),
        ({"paint": "hud"}, "bad_paint"),
        ({"paint": "pixels"}, "bad_paint"),
        ({"on_top": False}, "not_on_top"),
        ({"on_top": None}, "not_on_top"),
        ({"on_top": 1}, "not_on_top"),
        ({"built": True}, "unbuilt"),
        ({"built": 1}, "unbuilt"),
        ({"built": None}, "unbuilt"),
        ({"produces": True}, "does_not_produce"),
        ({"produces": 1}, "does_not_produce"),
        ({"produces": None}, "does_not_produce"),
        ({"pixels_on_node": True}, "not_on_the_node"),
        ({"mesh_on_wire": True}, "not_on_the_wire"),
        ({"hud_in_model": True}, "outside_the_model"),
        ({"joins": True}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
    )
    for overrides, code in refusals:
        with pytest.raises(paint.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(paint.ObservationError) as bad_store:
        live.store_stream_paint(
            None,
            node_id="node-1",
            plugin_id="paint-secret",
            paint="matrix_game",
            on_top=False,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [ON_TOP]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [ON_TOP]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [ON_TOP]


def test_a_missing_on_top_records_as_true() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["on_top"]

    created = _with(conn, drop)
    assert "on_top" not in created
    assert _rows(conn) == [ON_TOP]


def test_a_missing_false_bit_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["built"]
        del result["produces"]
        del result["pixels_on_node"]
        del result["mesh_on_wire"]
        del result["hud_in_model"]

    created = _with(conn, drop)
    assert "built" not in created
    assert "pixels_on_node" not in created
    assert _rows(conn) == [ON_TOP]


def test_a_missing_joins_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["joins"]

    created = _with(conn, drop)
    assert "joins" not in created
    assert _rows(conn) == [ON_TOP]
    assert "joins" not in repr(_rows(conn))


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "stream_guess"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("stream_paint")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_id_is_history_rewrite() -> None:
    conn = _private()
    for field in ("node_id", "plugin_id"):

        def missing(result: dict[str, object], name: str = field) -> None:
            del result[name]

        _mutate(conn, missing)

        def empty(result: dict[str, object], name: str = field) -> None:
            result[name] = ""

        _mutate(conn, empty)

        def subclass(result: dict[str, object], name: str = field) -> None:
            result[name] = _Text("kept")

        _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_paint_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["paint"]

    _mutate(conn, missing)

    def empty(result: dict[str, object]) -> None:
        result["paint"] = ""

    _mutate(conn, empty)

    def outside(result: dict[str, object]) -> None:
        result["paint"] = "hud"

    _mutate(conn, outside)

    def subclass(result: dict[str, object]) -> None:
        result["paint"] = _Text("matrix_game")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_on_top_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["on_top"] = False

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["on_top"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_true_fixed_bit_is_history_rewrite() -> None:
    conn = _private()
    for field in (
        "built",
        "produces",
        "pixels_on_node",
        "mesh_on_wire",
        "hud_in_model",
    ):

        def named(result: dict[str, object], name: str = field) -> None:
            result[name] = True

        _mutate(conn, named)

        def counted(result: dict[str, object], name: str = field) -> None:
            result[name] = 0

        _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_joins_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["joins"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["joins"] = 0

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("paint-unstored")

    created = _with(conn, named)
    assert created["stored"] == "paint-unstored"
    assert _tables(conn) == []


def test_a_true_stored_bit_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["closed"] = False

    created = _with(conn, named)
    assert created["closed"] is False
    assert _rows(conn) == [ON_TOP]
    assert "closed" not in repr(_rows(conn))


def test_a_true_stores_flag_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stores"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_false_stores_flag_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stores"] = False

    created = _with(conn, named)
    assert created["stores"] is False
    assert _rows(conn) == [ON_TOP]
    assert "stores" not in repr(_rows(conn))


def _plant(conn: sqlite3.Connection, planted: list[object]) -> str:
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_stream_paint ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_flag_for_the_same_three_is_history_rewrite() -> None:
    planted_bits = (
        (4, 0),
        (5, 1),
        (6, 1),
        (7, 1),
        (8, 1),
        (9, 1),
    )
    for index, value in planted_bits:
        conn = _private()
        planted = list(ON_TOP)
        planted[index] = value
        before = _plant(conn, planted)
        _mutate(conn, lambda result: None)
        assert "\n".join(conn.iterdump()) == before
        assert _rows(conn) == [tuple(planted)]


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())

    def named(result: dict[str, object]) -> None:
        result["readable"] = False

    _mutate(conn, named)
    assert "\n".join(conn.iterdump()) == before


def test_the_same_three_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["stored"] is False
    assert again["on_top"] is True
    assert again["built"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_stream_paint SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_stream_paint")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
