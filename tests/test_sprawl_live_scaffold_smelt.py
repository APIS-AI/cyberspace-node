"""A scaffold smelt is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_scaffold_smelt as live  # noqa: E402
import sprawl_scaffold_smelt as smelt  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    plugin_id: str = "smelt-1",
    object_id: str = "object-1",
    artifact_pointer: str = "sha256:abc",
) -> tuple[object, ...]:
    return (
        "scaffold_smelt",
        "node-1",
        plugin_id,
        object_id,
        artifact_pointer,
        1,
        1,
        "none",
        0,
        0,
        0,
        0,
        0,
        0,
        1,
        1,
    )


PLUGIN = _row()
OTHER_PLUGIN = _row(plugin_id="smelt-2")
OTHER_OBJECT = _row(object_id="object-2")
OTHER_POINTER = _row(artifact_pointer="sha256:def")

_COLUMNS = """
    kind, node_id, plugin_id, object_id, artifact_pointer,
    on_client, plugin, on_path,
    writes_weight, replaces_pointer, required, built, core, smelts,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "plugin_id": "smelt-1",
        "object_id": "object-1",
        "artifact_pointer": "sha256:abc",
        "on_client": True,
        "plugin": True,
    }
    fields.update(overrides)
    return live.store_scaffold_smelt(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_scaffold_smelt'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_scaffold_smelt
            ORDER BY node_id, plugin_id, object_id, artifact_pointer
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


def _mutate(conn: sqlite3.Connection, edit) -> None:
    original = live.check_scaffold_smelt

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_smelt = wrapped
    try:
        with pytest.raises(smelt.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_scaffold_smelt = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_scaffold_smelt

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_smelt = wrapped
    try:
        return _save(conn)
    finally:
        live.check_scaffold_smelt = original


def test_smelting_is_a_client_plugin() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "scaffold_smelt"
    assert created["stored"] is False
    assert created["on_client"] is True
    assert created["plugin"] is True
    assert created["on_path"] == "none"
    assert created["required"] is False
    assert created["built"] is False
    assert created["core"] is False
    assert created["writes_weight"] is False
    assert created["replaces_pointer"] is False
    assert created["smelts"] is False
    assert "stage" not in created
    assert created["joins"] is False
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [PLUGIN]


def test_another_plugin_object_and_pointer_are_other_rows() -> None:
    conn = _private()
    plugin = _save(conn)
    other_plugin = _save(conn, plugin_id="smelt-2")
    other_object = _save(conn, object_id="object-2")
    other_pointer = _save(conn, artifact_pointer="sha256:def")
    assert plugin["plugin_id"] == "smelt-1"
    assert plugin["smelts"] is False
    assert other_plugin["plugin_id"] == "smelt-2"
    assert other_plugin["on_path"] == "none"
    assert other_object["object_id"] == "object-2"
    assert other_object["writes_weight"] is False
    assert other_pointer["artifact_pointer"] == "sha256:def"
    assert other_pointer["replaces_pointer"] is False
    assert _rows(conn) == [
        PLUGIN,
        OTHER_POINTER,
        OTHER_OBJECT,
        OTHER_PLUGIN,
    ]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"on_client": False}, "on_the_client"),
        ({"on_client": 1}, "on_the_client"),
        ({"on_client": None}, "on_the_client"),
        ({"plugin": False}, "is_a_plugin"),
        ({"plugin": "plugin"}, "is_a_plugin"),
        ({"plugin": None}, "is_a_plugin"),
        ({"writes_weight": True}, "does_not_write"),
        ({"writes_weight": 1}, "does_not_write"),
        ({"replaces_pointer": True}, "pointer_stays"),
        ({"replaces_pointer": 1}, "pointer_stays"),
        ({"required": True}, "not_required"),
        ({"required": 1}, "not_required"),
        ({"built": True}, "unbuilt"),
        ({"built": 1}, "unbuilt"),
        ({"core": True}, "not_core"),
        ({"core": 1}, "not_core"),
        ({"stage": "node"}, "not_a_stage"),
        ({"stage": "scaffold"}, "not_a_stage"),
        ({"stage": "neural_viewport"}, "not_a_stage"),
        ({"stage": ""}, "not_a_stage"),
        ({"on_path": "identity"}, "not_on_the_path"),
        ({"on_path": "registry"}, "not_on_the_path"),
        ({"on_path": "klaw"}, "not_on_the_path"),
        ({"on_path": ""}, "not_on_the_path"),
        ({"on_path": None}, "not_on_the_path"),
        ({"smelts": True}, "does_not_smelt"),
        ({"smelts": 1}, "does_not_smelt"),
        ({"joins": True}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
        ({"node_id": ""}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"node_id": None}, "id_missing"),
        ({"plugin_id": ""}, "id_missing"),
        ({"plugin_id": _Text("smelt-1")}, "id_missing"),
        ({"plugin_id": None}, "id_missing"),
        ({"object_id": ""}, "id_missing"),
        ({"object_id": _Text("object-1")}, "id_missing"),
        ({"object_id": None}, "id_missing"),
        ({"artifact_pointer": ""}, "id_missing"),
        ({"artifact_pointer": _Text("sha256:abc")}, "id_missing"),
        ({"artifact_pointer": None}, "id_missing"),
    )
    for overrides, code in refusals:
        with pytest.raises(smelt.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(smelt.ObservationError) as bad_store:
        live.store_scaffold_smelt(
            None,
            node_id="node-1",
            plugin_id="smelt-1",
            object_id="object-1",
            artifact_pointer="smelt-secret",
            on_client=True,
            plugin=True,
            smelts=True,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert _rows(conn) == [PLUGIN]


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [PLUGIN]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [PLUGIN]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [PLUGIN]


def test_a_missing_flag_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["writes_weight"]
        del result["replaces_pointer"]
        del result["required"]
        del result["built"]
        del result["core"]
        del result["smelts"]

    created = _with(conn, drop)
    assert "writes_weight" not in created
    assert "smelts" not in created
    assert _rows(conn) == [PLUGIN]


def test_a_missing_on_client_still_records_as_true() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["on_client"]

    created = _with(conn, drop)
    assert "on_client" not in created
    assert _rows(conn) == [PLUGIN]


def test_a_missing_plugin_still_records_as_true() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["plugin"]

    created = _with(conn, drop)
    assert "plugin" not in created
    assert _rows(conn) == [PLUGIN]


def test_a_missing_on_path_still_records_as_none() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["on_path"]

    created = _with(conn, drop)
    assert "on_path" not in created
    assert _rows(conn) == [PLUGIN]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "scaffold_flow"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("scaffold_smelt")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_id_is_history_rewrite() -> None:
    conn = _private()
    for field in ("node_id", "plugin_id", "object_id", "artifact_pointer"):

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


def test_a_false_on_client_is_history_rewrite() -> None:
    conn = _private()

    def flagged(result: dict[str, object]) -> None:
        result["on_client"] = False

    _mutate(conn, flagged)

    def counted(result: dict[str, object]) -> None:
        result["on_client"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_false_plugin_is_history_rewrite() -> None:
    conn = _private()

    def flagged(result: dict[str, object]) -> None:
        result["plugin"] = False

    _mutate(conn, flagged)

    def named(result: dict[str, object]) -> None:
        result["plugin"] = _Text("plugin")

    _mutate(conn, named)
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
    assert _tables(conn) == []


def test_a_true_flag_is_history_rewrite() -> None:
    conn = _private()
    for field in (
        "writes_weight",
        "replaces_pointer",
        "required",
        "built",
        "core",
        "smelts",
    ):

        def named(result: dict[str, object], name: str = field) -> None:
            result[name] = True

        _mutate(conn, named)
    assert _tables(conn) == []


def test_a_planted_stage_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stage"] = "node"

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_null_stage_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stage"] = None

    created = _with(conn, named)
    assert created["stage"] is None
    assert _rows(conn) == [PLUGIN]
    assert "stage" not in repr(_rows(conn))


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("smelt-unstored")

    created = _with(conn, named)
    assert created["stored"] == "smelt-unstored"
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
    assert _rows(conn) == [PLUGIN]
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
    assert _rows(conn) == [PLUGIN]
    assert "stores" not in repr(_rows(conn))


def test_a_planted_flag_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(PLUGIN)
    planted[8] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_scaffold_smelt ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    before = "\n".join(conn.iterdump())
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_planted_on_client_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(PLUGIN)
    planted[5] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_scaffold_smelt ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    before = "\n".join(conn.iterdump())
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_planted_on_path_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(PLUGIN)
    planted[7] = "identity"
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_scaffold_smelt ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    before = "\n".join(conn.iterdump())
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


def test_the_same_four_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["stored"] is False
    assert again["plugin"] is True
    assert again["on_path"] == "none"
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_scaffold_smelt SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_scaffold_smelt")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
