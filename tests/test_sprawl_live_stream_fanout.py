"""A stream fan-out is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import struct
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_stream_fanout as live  # noqa: E402
import sprawl_stream_fanout as fanout  # noqa: E402


class _Text(str):
    pass


def _pack_int(value: int) -> bytes:
    return b"i" + str(value).encode("ascii")


def _pack_float(value: float) -> bytes:
    return b"f" + struct.pack(">d", value)


def _copy(
    connection: str,
    *,
    x: int | float = 1,
    y: int | float = 2,
    z: int | float = 3,
    room: str | None = "room-1",
    rule: str = "walk",
) -> tuple[object, ...]:
    return (connection, x, y, z, room, rule)


def _row(
    *,
    node_id: str = "node-1",
    body_id: str = "body-1",
    room_id: str | None = "room-1",
    movement_rule: str = "walk",
    position_x: bytes | None = None,
    position_y: bytes | None = None,
    position_z: bytes | None = None,
    connection_ids: str = "4:see1",
    blind: str = "",
    once: int = 1,
    sends: int = 0,
) -> tuple[object, ...]:
    return (
        "stream_fanout",
        node_id,
        body_id,
        room_id,
        movement_rule,
        _pack_int(1) if position_x is None else position_x,
        _pack_int(2) if position_y is None else position_y,
        _pack_int(3) if position_z is None else position_z,
        connection_ids,
        blind,
        once,
        sends,
        1,
        1,
    )


SEEN = _row()
FLOAT_X = _row(position_x=_pack_float(1.0))
NEGATIVE = _row(position_x=_pack_int(-1))
ZERO = _row(position_z=_pack_int(0))
OTHER_BODY = _row(body_id="body-2")
NULL_ROOM = _row(room_id=None)
REVERSED = _row(connection_ids="2:c2,2:c1")
ORDERED = _row(connection_ids="2:c1,2:c2")
COMMA = _row(connection_ids="3:a,b")
HIDDEN = _row(blind="4:nope")

_COLUMNS = """
    kind, node_id, body_id, room_id, movement_rule,
    position_x, position_y, position_z,
    connection_ids, blind, once, sends,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "body_id": "body-1",
        "room_id": "room-1",
        "movement_rule": "walk",
        "position_x": 1,
        "position_y": 2,
        "position_z": 3,
        "copies": (_copy("see1"),),
        "blind": (),
    }
    fields.update(overrides)
    return live.store_stream_fanout(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_stream_fanout'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_stream_fanout
            ORDER BY node_id, body_id, room_id, movement_rule,
                position_x, position_y, position_z, connection_ids, blind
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
    original = live.check_stream_fanout

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_fanout = wrapped
    try:
        with pytest.raises(fanout.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_stream_fanout = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_stream_fanout

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_fanout = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_stream_fanout = original


def _read_ids(text: str) -> tuple[str, ...]:
    if text == "":
        return ()
    rows: list[str] = []
    index = 0
    while index < len(text):
        colon = text.find(":", index)
        length = int(text[index:colon])
        start = colon + 1
        rows.append(text[start:start + length])
        index = start + length
        if index < len(text):
            assert text[index] == ","
            index += 1
    return tuple(rows)


def test_every_seeing_connection_gets_the_same_copy() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "stream_fanout"
    assert created["stored"] is False
    assert created["joins"] is False
    assert created["once"] is True
    assert created["sends"] is False
    assert created["connection_ids"] == ("see1",)
    assert created["blind"] == ()
    assert created["room_id"] == "room-1"
    assert created["movement_rule"] == "walk"
    assert created["position_x"] == 1
    assert type(created["position_x"]) is int
    assert created["position_y"] == 2
    assert created["position_z"] == 3
    again = _save(conn)
    assert again["stored"] is False
    assert again["sends"] is False
    assert _rows(conn) == [SEEN]
    assert _read_ids(SEEN[8]) == ("see1",)
    assert _read_ids(SEEN[9]) == ()
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_stream_fanout)")
    ]
    assert names == [
        "kind",
        "node_id",
        "body_id",
        "room_id",
        "movement_rule",
        "position_x",
        "position_y",
        "position_z",
        "connection_ids",
        "blind",
        "once",
        "sends",
        "accepted",
        "readable",
    ]
    assert "balance" not in names
    assert "fee" not in names
    assert "copies" not in names
    assert "joins" not in names


def test_an_int_and_the_same_float_are_different_rows() -> None:
    conn = _private()
    whole = _save(conn, position_x=1)
    frac = _save(conn, position_x=1.0)
    assert whole["position_x"] == 1
    assert type(whole["position_x"]) is int
    assert frac["position_x"] == 1.0
    assert type(frac["position_x"]) is float
    assert frac["stored"] is False
    again = _save(conn, position_x=1.0)
    assert again["stored"] is False
    assert _rows(conn) == [FLOAT_X, SEEN]


def test_a_negative_position_and_zero_are_rows() -> None:
    conn = _private()
    created = _save(
        conn,
        position_x=-1,
        position_z=0,
        copies=(_copy("see1", x=-1, z=0),),
    )
    assert created["position_x"] == -1
    assert type(created["position_x"]) is int
    assert created["position_z"] == 0
    assert created["once"] is True
    assert created["stored"] is False
    again = _save(
        conn,
        position_x=-1,
        position_z=0,
        copies=(_copy("see1", x=-1, z=0),),
    )
    assert again["stored"] is False
    quiet = _row(position_x=_pack_int(-1), position_z=_pack_int(0))
    assert _rows(conn) == [quiet]
    opened = _save(conn, position_z=0, copies=(_copy("see1", z=0),))
    assert opened["position_x"] == 1
    assert _rows(conn) == [quiet, ZERO]


def test_a_null_room_does_not_write_again_and_a_named_room_is_another_row() -> None:
    conn = _private()
    empty = _save(
        conn,
        room_id=None,
        copies=(_copy("see1", room=None),),
    )
    assert empty["room_id"] is None
    assert empty["stored"] is False
    again = _save(
        conn,
        room_id=None,
        copies=(_copy("see1", room=None),),
    )
    assert again["stored"] is False
    named = _save(conn)
    assert named["room_id"] == "room-1"
    assert _rows(conn) == [NULL_ROOM, SEEN]


def test_order_is_part_of_the_text_and_a_comma_stays_in_the_id() -> None:
    conn = _private()
    forward = _save(
        conn,
        copies=(_copy("c1"), _copy("c2")),
    )
    assert forward["connection_ids"] == ("c1", "c2")
    backward = _save(
        conn,
        copies=(_copy("c2"), _copy("c1")),
    )
    assert backward["connection_ids"] == ("c2", "c1")
    assert backward["stored"] is False
    comma = _save(conn, copies=(_copy("a,b"),))
    assert comma["connection_ids"] == ("a,b",)
    hidden = _save(conn, blind=("nope",))
    assert hidden["blind"] == ("nope",)
    assert hidden["connection_ids"] == ("see1",)
    _save(conn)
    assert _rows(conn) == [ORDERED, REVERSED, COMMA, SEEN, HIDDEN]
    stored = {row[8]: _read_ids(row[8]) for row in _rows(conn)}
    assert stored["3:a,b"] == ("a,b",)
    assert stored["2:c1,2:c2"] == ("c1", "c2")
    assert stored["2:c2,2:c1"] == ("c2", "c1")
    assert _read_ids(HIDDEN[9]) == ("nope",)


def test_another_body_is_another_row() -> None:
    conn = _private()
    first = _save(conn)
    body = _save(conn, body_id="body-2")
    assert first["body_id"] == "body-1"
    assert body["body_id"] == "body-2"
    assert body["sends"] is False
    assert _rows(conn) == [SEEN, OTHER_BODY]


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert created["once"] is True
    assert _rows(conn) == [SEEN]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"node_id": ""}, "id_missing"),
        ({"node_id": None}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"body_id": ""}, "id_missing"),
        ({"body_id": None}, "id_missing"),
        ({"body_id": _Text("body-1")}, "id_missing"),
        ({"room_id": ""}, "id_missing"),
        ({"room_id": _Text("room-1")}, "id_missing"),
        ({"room_id": 1}, "id_missing"),
        ({"movement_rule": ""}, "id_missing"),
        ({"movement_rule": None}, "id_missing"),
        ({"movement_rule": _Text("walk")}, "id_missing"),
        ({"position_x": True}, "id_missing"),
        ({"position_x": None}, "id_missing"),
        ({"position_x": "1"}, "id_missing"),
        ({"position_x": float("nan")}, "id_missing"),
        ({"position_x": float("inf")}, "id_missing"),
        ({"position_y": True}, "id_missing"),
        ({"position_z": float("nan")}, "id_missing"),
        (
            {"copies": (_copy("see1", x=9),)},
            "shared_copy",
        ),
        (
            {"copies": (_copy("see1", room="room-2"),)},
            "shared_copy",
        ),
        (
            {"copies": (_copy("see1", rule="drift"),)},
            "shared_copy",
        ),
        (
            {"copies": (_copy("see1"), _copy("see1"))},
            "duplicate_connection",
        ),
        ({"copies": "see1"}, "bad_copy"),
        ({"copies": ("see1",)}, "bad_copy"),
        ({"blind": ("see1",)}, "not_seen"),
        ({"blind": ("nope", "nope")}, "duplicate_connection"),
        ({"blind": "nope"}, "bad_copy"),
        ({"once": False}, "once_per_room"),
        ({"once": 1}, "once_per_room"),
        ({"sends": True}, "does_not_send"),
        ({"sends": 1}, "does_not_send"),
        ({"sends": None}, "does_not_send"),
        ({"joins": True}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
    )
    for overrides, code in refusals:
        with pytest.raises(fanout.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(fanout.ObservationError) as bad_store:
        live.store_stream_fanout(
            None,
            node_id="node-1",
            body_id="fanout-secret",
            room_id="room-1",
            movement_rule="walk",
            position_x=1,
            position_y=2,
            position_z=3,
            copies=(_copy("see1"),),
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [SEEN]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [SEEN]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [SEEN]


def test_a_missing_once_still_records_as_true() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["once"]

    created = _with(conn, drop)
    assert "once" not in created
    assert _rows(conn) == [SEEN]


def test_a_missing_sends_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["sends"]

    created = _with(conn, drop)
    assert "sends" not in created
    assert _rows(conn) == [SEEN]


def test_a_missing_joins_still_records() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["joins"]

    created = _with(conn, drop)
    assert "joins" not in created
    assert _rows(conn) == [SEEN]
    assert "joins" not in repr(_rows(conn))


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "stream_neighbor"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("stream_fanout")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_id_is_history_rewrite() -> None:
    conn = _private()
    for field in ("node_id", "body_id", "movement_rule"):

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


def test_a_bad_room_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["room_id"]

    _mutate(conn, missing)

    def empty(result: dict[str, object]) -> None:
        result["room_id"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["room_id"] = _Text("room-1")

    _mutate(conn, subclass)

    def counted(result: dict[str, object]) -> None:
        result["room_id"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_bad_position_is_history_rewrite() -> None:
    conn = _private()
    for field in ("position_x", "position_y", "position_z"):

        def missing(result: dict[str, object], name: str = field) -> None:
            del result[name]

        _mutate(conn, missing)

        def boolean(result: dict[str, object], name: str = field) -> None:
            result[name] = True

        _mutate(conn, boolean)

        def infinite(result: dict[str, object], name: str = field) -> None:
            result[name] = float("nan")

        _mutate(conn, infinite)
    assert _tables(conn) == []


def test_a_bad_connection_list_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["connection_ids"]

    _mutate(conn, missing)

    def listed(result: dict[str, object]) -> None:
        result["connection_ids"] = ["see1"]

    _mutate(conn, listed)

    def repeated(result: dict[str, object]) -> None:
        result["connection_ids"] = ("see1", "see1")

    _mutate(conn, repeated)

    def empty(result: dict[str, object]) -> None:
        result["connection_ids"] = ("",)

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["connection_ids"] = (_Text("see1"),)

    _mutate(conn, subclass)

    def counted(result: dict[str, object]) -> None:
        result["connection_ids"] = (1,)

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_bad_blind_list_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["blind"]

    _mutate(conn, missing)

    def listed(result: dict[str, object]) -> None:
        result["blind"] = ["nope"]

    _mutate(conn, listed)

    def repeated(result: dict[str, object]) -> None:
        result["blind"] = ("nope", "nope")

    _mutate(conn, repeated)

    def seen(result: dict[str, object]) -> None:
        result["blind"] = ("see1",)

    _mutate(conn, seen)

    def empty(result: dict[str, object]) -> None:
        result["blind"] = ("",)

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["blind"] = (_Text("nope"),)

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_once_or_sends_is_history_rewrite() -> None:
    conn = _private()

    def stopped(result: dict[str, object]) -> None:
        result["once"] = False

    _mutate(conn, stopped)

    def counted(result: dict[str, object]) -> None:
        result["once"] = 1

    _mutate(conn, counted)

    def sending(result: dict[str, object]) -> None:
        result["sends"] = True

    _mutate(conn, sending)

    def marked(result: dict[str, object]) -> None:
        result["sends"] = 0

    _mutate(conn, marked)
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
        result["stored"] = _Text("fanout-unstored")

    created = _with(conn, named)
    assert created["stored"] == "fanout-unstored"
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
    assert _rows(conn) == [SEEN]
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
    assert _rows(conn) == [SEEN]
    assert "stores" not in repr(_rows(conn))


def test_a_planted_copies_value_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["copies"] = ()

    _mutate(conn, named)

    def listed(result: dict[str, object]) -> None:
        result["copies"] = []

    _mutate(conn, listed)
    assert _tables(conn) == []


def test_a_null_copies_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["copies"] = None

    created = _with(conn, named)
    assert created["copies"] is None
    assert _rows(conn) == [SEEN]
    assert "copies" not in repr(_rows(conn))


def _plant(conn: sqlite3.Connection, planted: list[object]) -> str:
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_stream_fanout ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_once_for_the_same_nine_is_history_rewrite() -> None:
    conn = _private()
    planted = list(SEEN)
    planted[10] = 0
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_sends_for_the_same_nine_is_history_rewrite() -> None:
    conn = _private()
    planted = list(SEEN)
    planted[11] = 1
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


def test_the_same_nine_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["stored"] is False
    assert again["once"] is True
    assert again["sends"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_stream_fanout SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_stream_fanout")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
