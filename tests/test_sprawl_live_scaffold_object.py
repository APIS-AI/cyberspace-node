"""A scaffold object is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import struct
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_scaffold_object as live  # noqa: E402
import sprawl_scaffold_object as obj  # noqa: E402


class _Text(str):
    pass


class _Whole(int):
    pass


def _i(value: int) -> bytes:
    return b"i" + str(value).encode("ascii")


def _f(value: float) -> bytes:
    return b"f" + struct.pack(">d", value)


def _row(
    *,
    object_id: str = "lamp-1",
    object_kind: str = "lamp",
    owner_id: str = "owner-1",
    x: bytes | None = None,
    y: bytes | None = None,
    z: bytes | None = None,
    artifact_pointer: str | None = None,
) -> tuple[object, ...]:
    return (
        "scaffold_object",
        "node-1",
        object_id,
        object_kind,
        owner_id,
        _i(4) if x is None else x,
        _i(0) if y is None else y,
        _i(1) if z is None else z,
        artifact_pointer,
        0,
        0,
        0,
        0,
        1,
        1,
    )


PLAIN = _row()
POINTER = _row(artifact_pointer="sha256:kept")
BOX = _row(object_kind="box")
OWNER = _row(owner_id="owner-2")
OTHER = _row(object_id="lamp-2")
FLOAT_POS = _row(x=_f(4.0), y=_f(0.0), z=_f(1.0))

_COLUMNS = """
    kind, node_id, object_id, object_kind, owner_id, x, y, z,
    artifact_pointer, fetches, mesh, texture, rasterizes, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "object_id": "lamp-1",
        "kind": "lamp",
        "owner_id": "owner-1",
        "x": 4,
        "y": 0,
        "z": 1,
    }
    fields.update(overrides)
    return live.store_scaffold_object(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_scaffold_object'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_scaffold_object
            ORDER BY node_id, object_id, object_kind, owner_id, x, y, z,
                artifact_pointer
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
    original = live.check_scaffold_object

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_object = wrapped
    try:
        with pytest.raises(obj.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_scaffold_object = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_scaffold_object

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_object = wrapped
    try:
        return _save(conn)
    finally:
        live.check_scaffold_object = original


def test_an_object_keeps_its_label_and_position() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "scaffold_object"
    assert created["object_kind"] == "lamp"
    assert created["stored"] is False
    assert created["artifact_pointer"] is None
    assert created["fetches"] is False
    assert created["mesh"] is False
    assert created["texture"] is False
    assert created["rasterizes"] is False
    assert created["joins"] is False
    assert created["x"] == 4
    assert created["z"] == 1
    again = _save(conn)
    assert again["stored"] is False
    assert again["kind"] == "scaffold_object"
    assert _rows(conn) == [PLAIN]


def test_a_pointer_and_a_label_are_their_own_rows() -> None:
    conn = _private()
    plain = _save(conn)
    pointed = _save(conn, artifact_pointer="sha256:kept")
    boxed = _save(conn, kind="box")
    owned = _save(conn, owner_id="owner-2")
    other = _save(conn, object_id="lamp-2")
    assert plain["artifact_pointer"] is None
    assert plain["fetches"] is False
    assert pointed["artifact_pointer"] == "sha256:kept"
    assert pointed["fetches"] is False
    assert boxed["kind"] == "scaffold_object"
    assert boxed["object_kind"] == "box"
    assert boxed["mesh"] is False
    assert owned["owner_id"] == "owner-2"
    assert other["object_id"] == "lamp-2"
    assert other["rasterizes"] is False
    assert _rows(conn) == [BOX, PLAIN, POINTER, OWNER, OTHER]


def test_an_int_and_the_same_float_are_different_rows() -> None:
    conn = _private()
    whole = _save(conn)
    floated = _save(conn, x=4.0, y=0.0, z=1.0)
    assert whole["x"] == 4
    assert floated["x"] == 4.0
    assert floated["object_kind"] == "lamp"
    assert floated["fetches"] is False
    assert _rows(conn) == [FLOAT_POS, PLAIN]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"primitive": "capsule"}, "not_on_the_card"),
        ({"rotation": 90}, "not_on_the_card"),
        ({"mesh": True}, "not_on_the_card"),
        ({"mesh": 1}, "not_on_the_card"),
        ({"texture": True}, "not_on_the_card"),
        ({"texture": 1}, "not_on_the_card"),
        ({"rasterizes": True}, "does_not_rasterize"),
        ({"rasterizes": 1}, "does_not_rasterize"),
        ({"artifact_pointer": ""}, "id_missing"),
        ({"artifact_pointer": _Text("sha256:kept")}, "id_missing"),
        ({"x": float("nan")}, "bad_position"),
        ({"y": float("inf")}, "bad_position"),
        ({"z": None}, "bad_position"),
        ({"x": True}, "bad_position"),
        ({"x": _Whole(4)}, "bad_position"),
        ({"z": "1"}, "bad_position"),
        ({"joins": True}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
        ({"node_id": ""}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"node_id": None}, "id_missing"),
        ({"object_id": ""}, "id_missing"),
        ({"object_id": _Text("lamp-1")}, "id_missing"),
        ({"object_id": None}, "id_missing"),
        ({"kind": ""}, "id_missing"),
        ({"kind": _Text("lamp")}, "id_missing"),
        ({"kind": None}, "id_missing"),
        ({"owner_id": ""}, "id_missing"),
        ({"owner_id": _Text("owner-1")}, "id_missing"),
        ({"owner_id": None}, "id_missing"),
    )
    for overrides, code in refusals:
        with pytest.raises(obj.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(obj.ObservationError) as bad_store:
        live.store_scaffold_object(
            None,
            node_id="node-1",
            object_id="lamp-1",
            kind="lamp",
            owner_id="owner-1",
            x=4,
            y=0,
            z=1,
            rasterizes=True,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert _rows(conn) == [PLAIN]


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert created["object_kind"] == "lamp"
    assert _rows(conn) == [PLAIN]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [PLAIN]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [PLAIN]


def test_a_missing_paint_flag_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["fetches"]
        del result["mesh"]
        del result["texture"]
        del result["rasterizes"]

    created = _with(conn, drop)
    assert "fetches" not in created
    assert "rasterizes" not in created
    assert _rows(conn) == [PLAIN]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "lamp"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("scaffold_object")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_label_that_is_not_plain_text_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["object_kind"]

    _mutate(conn, missing)

    def empty(result: dict[str, object]) -> None:
        result["object_kind"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["owner_id"] = _Text("owner-1")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_coordinate_that_is_not_a_number_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["x"] = "4"

    _mutate(conn, named)

    def flagged(result: dict[str, object]) -> None:
        result["z"] = True

    _mutate(conn, flagged)
    assert _tables(conn) == []


def test_a_bad_pointer_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["artifact_pointer"]

    _mutate(conn, missing)

    def empty(result: dict[str, object]) -> None:
        result["artifact_pointer"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["artifact_pointer"] = _Text("sha256:kept")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_fetch_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["fetches"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_mesh_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["mesh"] = True

    _mutate(conn, named)

    def painted(result: dict[str, object]) -> None:
        result["rasterizes"] = True

    _mutate(conn, painted)
    assert _tables(conn) == []


def test_a_render_field_on_the_card_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["primitive"] = "capsule"

    _mutate(conn, named)

    def turned(result: dict[str, object]) -> None:
        result["rotation"] = 90

    _mutate(conn, turned)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("object-unstored")

    created = _with(conn, named)
    assert created["stored"] == "object-unstored"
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
    assert _rows(conn) == [PLAIN]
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
    assert _rows(conn) == [PLAIN]
    assert "stores" not in repr(_rows(conn))


def test_a_planted_fetch_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(PLAIN)
    planted[9] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_scaffold_object ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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


def test_the_same_reading_does_not_write_again() -> None:
    conn = _private()
    _save(conn, artifact_pointer="sha256:kept")
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn, artifact_pointer="sha256:kept")
    assert again["stored"] is False
    assert again["artifact_pointer"] == "sha256:kept"
    assert again["fetches"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_scaffold_object SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_scaffold_object")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
