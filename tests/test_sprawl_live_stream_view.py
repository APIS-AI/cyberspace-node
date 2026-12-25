"""A stream view is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_stream_view as live  # noqa: E402
import sprawl_stream_view as view  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    node_id: str = "node-1",
    plugin_id: str = "plugin-1",
    view: str = "scaffold",
    reads: int = 1,
    draws: int = 1,
    built: int = 0,
    produces: int = 0,
    on_path: str = "none",
    pixels_on_node: int = 0,
) -> tuple[object, ...]:
    return (
        "stream_view",
        node_id,
        plugin_id,
        view,
        reads,
        draws,
        built,
        produces,
        on_path,
        pixels_on_node,
        1,
        1,
    )


SCAFFOLD = _row()
NEURAL = _row(view="neural_viewport")
OTHER_PLUGIN = _row(plugin_id="plugin-2")
OTHER_NODE = _row(node_id="node-2")

_COLUMNS = """
    kind, node_id, plugin_id, view, reads, draws,
    built, produces, on_path, pixels_on_node,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "plugin_id": "plugin-1",
        "view": "scaffold",
        "reads": True,
        "draws": True,
        "built": False,
        "produces": False,
        "on_path": "none",
        "pixels_on_node": False,
    }
    fields.update(overrides)
    return live.store_stream_view(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_stream_view'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_stream_view
            ORDER BY node_id, plugin_id, view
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
    original = live.check_stream_view

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_view = wrapped
    try:
        with pytest.raises(view.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_stream_view = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_stream_view

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_view = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_stream_view = original


def test_a_view_reads_the_stream_and_draws() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "stream_view"
    assert created["stored"] is False
    assert created["joins"] is False
    assert created["reads"] is True
    assert created["draws"] is True
    assert created["built"] is False
    assert created["produces"] is False
    assert created["on_path"] == "none"
    assert type(created["on_path"]) is str
    assert created["pixels_on_node"] is False
    assert created["plugin_id"] == "plugin-1"
    assert created["view"] == "scaffold"
    again = _save(conn)
    assert again["stored"] is False
    assert again["draws"] is True
    assert _rows(conn) == [SCAFFOLD]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_stream_view)")
    ]
    assert names == [
        "kind",
        "node_id",
        "plugin_id",
        "view",
        "reads",
        "draws",
        "built",
        "produces",
        "on_path",
        "pixels_on_node",
        "accepted",
        "readable",
    ]
    assert "balance" not in names
    assert "fee" not in names


def test_scaffold_and_neural_viewport_are_different_rows() -> None:
    conn = _private()
    scaffold = _save(conn)
    neural = _save(conn, view="neural_viewport")
    assert scaffold["view"] == "scaffold"
    assert scaffold["built"] is False
    assert neural["view"] == "neural_viewport"
    assert neural["reads"] is True
    assert neural["draws"] is True
    assert neural["built"] is False
    assert neural["produces"] is False
    assert neural["pixels_on_node"] is False
    assert neural["stored"] is False
    again = _save(conn, view="neural_viewport")
    assert again["stored"] is False
    assert _rows(conn) == [NEURAL, SCAFFOLD]


def test_another_plugin_and_node_are_other_rows() -> None:
    conn = _private()
    first = _save(conn)
    other = _save(conn, plugin_id="plugin-2")
    node = _save(conn, node_id="node-2")
    assert first["plugin_id"] == "plugin-1"
    assert other["plugin_id"] == "plugin-2"
    assert node["node_id"] == "node-2"
    assert node["on_path"] == "none"
    assert node["stored"] is False
    assert _rows(conn) == [SCAFFOLD, OTHER_PLUGIN, OTHER_NODE]


def test_a_string_subclass_on_path_still_records_as_none() -> None:
    conn = _private()
    created = _save(conn, on_path=_Text("none"))
    assert created["on_path"] == "none"
    assert type(created["on_path"]) is str
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [SCAFFOLD]


def test_a_non_bool_pixels_on_node_that_the_check_accepts_still_records() -> None:
    conn = _private()
    created = _save(conn, pixels_on_node=1)
    assert created["pixels_on_node"] is False
    assert created["draws"] is True
    assert _rows(conn) == [SCAFFOLD]


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert _rows(conn) == [SCAFFOLD]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"node_id": ""}, "id_missing"),
        ({"node_id": None}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"plugin_id": ""}, "id_missing"),
        ({"plugin_id": None}, "id_missing"),
        ({"plugin_id": _Text("plugin-1")}, "id_missing"),
        ({"view": ""}, "bad_view"),
        ({"view": None}, "bad_view"),
        ({"view": _Text("scaffold")}, "bad_view"),
        ({"view": "mesh"}, "bad_view"),
        ({"view": 1}, "bad_view"),
        ({"reads": False}, "reads_only"),
        ({"reads": None}, "reads_only"),
        ({"reads": 1}, "reads_only"),
        ({"draws": False}, "view_draws"),
        ({"draws": None}, "view_draws"),
        ({"draws": 1}, "view_draws"),
        ({"built": True}, "unbuilt"),
        ({"built": 1}, "unbuilt"),
        ({"built": 0}, "unbuilt"),
        ({"built": None}, "unbuilt"),
        ({"produces": True}, "does_not_produce"),
        ({"produces": 1}, "does_not_produce"),
        ({"produces": 0}, "does_not_produce"),
        ({"produces": None}, "does_not_produce"),
        ({"on_path": "identity"}, "not_on_the_path"),
        ({"on_path": ""}, "not_on_the_path"),
        ({"on_path": None}, "not_on_the_path"),
        ({"on_path": 1}, "not_on_the_path"),
        ({"on_path": _Text("identity")}, "not_on_the_path"),
        ({"joins": True}, "does_not_join"),
        ({"pixels_on_node": True}, "not_on_the_node"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
    )
    for overrides, code in refusals:
        with pytest.raises(view.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(view.ObservationError) as bad_store:
        live.store_stream_view(
            None,
            node_id="node-1",
            plugin_id="view-secret",
            view="scaffold",
            reads=False,
            draws=True,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [SCAFFOLD]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [SCAFFOLD]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [SCAFFOLD]


def test_a_missing_reads_still_records_as_true() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["reads"]

    created = _with(conn, drop)
    assert "reads" not in created
    assert _rows(conn) == [SCAFFOLD]


def test_a_missing_draws_still_records_as_true() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["draws"]

    created = _with(conn, drop)
    assert "draws" not in created
    assert _rows(conn) == [SCAFFOLD]


def test_a_missing_built_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["built"]

    created = _with(conn, drop)
    assert "built" not in created
    assert _rows(conn) == [SCAFFOLD]


def test_a_missing_produces_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["produces"]

    created = _with(conn, drop)
    assert "produces" not in created
    assert _rows(conn) == [SCAFFOLD]


def test_a_missing_on_path_still_records_as_none() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["on_path"]

    created = _with(conn, drop)
    assert "on_path" not in created
    assert _rows(conn) == [SCAFFOLD]


def test_a_missing_pixels_on_node_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["pixels_on_node"]

    created = _with(conn, drop)
    assert "pixels_on_node" not in created
    assert _rows(conn) == [SCAFFOLD]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "stream_wall"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("stream_view")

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


def test_a_bad_view_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["view"]

    _mutate(conn, missing)

    def empty(result: dict[str, object]) -> None:
        result["view"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["view"] = _Text("scaffold")

    _mutate(conn, subclass)

    def named(result: dict[str, object]) -> None:
        result["view"] = "mesh"

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["view"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_false_reads_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["reads"] = False

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["reads"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_false_draws_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["draws"] = False

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["draws"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_true_built_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["built"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["built"] = 0

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_true_produces_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["produces"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["produces"] = 0

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_bad_on_path_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["on_path"] = "identity"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["on_path"] = _Text("none")

    _mutate(conn, subclass)

    def counted(result: dict[str, object]) -> None:
        result["on_path"] = 1

    _mutate(conn, counted)

    def empty(result: dict[str, object]) -> None:
        result["on_path"] = ""

    _mutate(conn, empty)
    assert _tables(conn) == []


def test_a_true_pixels_on_node_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["pixels_on_node"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["pixels_on_node"] = 0

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("view-unstored")

    created = _with(conn, named)
    assert created["stored"] == "view-unstored"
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
    assert _rows(conn) == [SCAFFOLD]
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
    assert _rows(conn) == [SCAFFOLD]
    assert "stores" not in repr(_rows(conn))


def _plant(conn: sqlite3.Connection, planted: list[object]) -> str:
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_stream_view ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_reads_for_the_same_three_is_history_rewrite() -> None:
    conn = _private()
    planted = list(SCAFFOLD)
    planted[4] = 0
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_draws_for_the_same_three_is_history_rewrite() -> None:
    conn = _private()
    planted = list(SCAFFOLD)
    planted[5] = 0
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_built_for_the_same_three_is_history_rewrite() -> None:
    conn = _private()
    planted = list(SCAFFOLD)
    planted[6] = 1
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_produces_for_the_same_three_is_history_rewrite() -> None:
    conn = _private()
    planted = list(SCAFFOLD)
    planted[7] = 1
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_on_path_for_the_same_three_is_history_rewrite() -> None:
    conn = _private()
    planted = list(SCAFFOLD)
    planted[8] = "identity"
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_pixels_on_node_for_the_same_three_is_history_rewrite() -> None:
    conn = _private()
    planted = list(SCAFFOLD)
    planted[9] = 1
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
    assert again["draws"] is True
    assert again["view"] == "scaffold"
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_stream_view SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_stream_view")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
