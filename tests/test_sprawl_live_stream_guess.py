"""A stream guess is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import struct
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_stream_guess as live  # noqa: E402
import sprawl_stream_guess as guess  # noqa: E402


class _Text(str):
    pass


def _pack_int(value: int) -> bytes:
    return b"i" + str(value).encode("ascii")


def _pack_float(value: float) -> bytes:
    return b"f" + struct.pack(">d", value)


def _row(
    *,
    node_id: str = "node-1",
    body_id: str = "body-1",
    guess_x: bytes | None = None,
    guess_y: bytes | None = None,
    guess_z: bytes | None = None,
    position_x: bytes | None = None,
    position_y: bytes | None = None,
    position_z: bytes | None = None,
    replaced: int = 1,
    resolved: int = 1,
    draws: int = 0,
) -> tuple[object, ...]:
    return (
        "stream_guess",
        node_id,
        body_id,
        _pack_int(1) if guess_x is None else guess_x,
        _pack_int(2) if guess_y is None else guess_y,
        _pack_int(3) if guess_z is None else guess_z,
        _pack_int(4) if position_x is None else position_x,
        _pack_int(5) if position_y is None else position_y,
        _pack_int(6) if position_z is None else position_z,
        replaced,
        resolved,
        draws,
        1,
        1,
    )


AHEAD = _row()
FLOAT_X = _row(guess_x=_pack_float(1.0))
NEGATIVE = _row(guess_x=_pack_int(-1))
ZERO = _row(guess_z=_pack_int(0))
SAME = _row(
    position_x=_pack_int(1),
    position_y=_pack_int(2),
    position_z=_pack_int(3),
)
OTHER_BODY = _row(body_id="body-2")
OTHER_NODE = _row(node_id="node-2")
LOW_PACKET = _row(position_z=_pack_int(0))

_COLUMNS = """
    kind, node_id, body_id,
    guess_x, guess_y, guess_z,
    position_x, position_y, position_z,
    replaced, resolved, draws,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "body_id": "body-1",
        "guess_x": 1,
        "guess_y": 2,
        "guess_z": 3,
        "packet_x": 4,
        "packet_y": 5,
        "packet_z": 6,
        "between_packets": True,
        "replaced": True,
        "resolved": True,
    }
    fields.update(overrides)
    return live.store_stream_guess(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_stream_guess'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_stream_guess
            ORDER BY node_id, body_id, guess_x, guess_y, guess_z,
                position_x, position_y, position_z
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
    original = live.check_stream_guess

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_guess = wrapped
    try:
        with pytest.raises(guess.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_stream_guess = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_stream_guess

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_guess = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_stream_guess = original


def test_the_next_packet_replaces_the_guess() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "stream_guess"
    assert created["stored"] is False
    assert created["joins"] is False
    assert created["replaced"] is True
    assert created["resolved"] is True
    assert created["draws"] is False
    assert created["guess_x"] == 1
    assert type(created["guess_x"]) is int
    assert created["guess_y"] == 2
    assert created["guess_z"] == 3
    assert created["position_x"] == 4
    assert created["position_y"] == 5
    assert created["position_z"] == 6
    assert created["node_id"] == "node-1"
    assert created["body_id"] == "body-1"
    again = _save(conn)
    assert again["stored"] is False
    assert again["position_x"] == 4
    assert _rows(conn) == [AHEAD]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_stream_guess)")
    ]
    assert names == [
        "kind",
        "node_id",
        "body_id",
        "guess_x",
        "guess_y",
        "guess_z",
        "position_x",
        "position_y",
        "position_z",
        "replaced",
        "resolved",
        "draws",
        "accepted",
        "readable",
    ]
    assert "balance" not in names
    assert "fee" not in names
    assert "between_packets" not in names
    assert "joins" not in names


def test_an_int_and_the_same_float_are_different_rows() -> None:
    conn = _private()
    whole = _save(conn, guess_x=1)
    frac = _save(conn, guess_x=1.0)
    assert whole["guess_x"] == 1
    assert type(whole["guess_x"]) is int
    assert frac["guess_x"] == 1.0
    assert type(frac["guess_x"]) is float
    assert frac["stored"] is False
    again = _save(conn, guess_x=1.0)
    assert again["stored"] is False
    packet = _save(conn, packet_x=4.0)
    assert packet["position_x"] == 4.0
    assert type(packet["position_x"]) is float
    assert _rows(conn) == [
        FLOAT_X,
        _row(position_x=_pack_float(4.0)),
        AHEAD,
    ]


def test_a_negative_guess_and_zero_are_rows() -> None:
    conn = _private()
    created = _save(conn, guess_x=-1, guess_z=0, packet_z=0)
    assert created["guess_x"] == -1
    assert type(created["guess_x"]) is int
    assert created["guess_z"] == 0
    assert created["position_z"] == 0
    assert created["replaced"] is True
    assert created["stored"] is False
    again = _save(conn, guess_x=-1, guess_z=0, packet_z=0)
    assert again["stored"] is False
    quiet = _row(
        guess_x=_pack_int(-1),
        guess_z=_pack_int(0),
        position_z=_pack_int(0),
    )
    assert _rows(conn) == [quiet]
    opened = _save(conn, guess_z=0)
    assert opened["guess_x"] == 1
    assert opened["position_z"] == 6
    assert _rows(conn) == [quiet, ZERO]


def test_the_same_numbers_are_still_one_row() -> None:
    conn = _private()
    created = _save(conn, packet_x=1, packet_y=2, packet_z=3)
    assert created["guess_x"] == 1
    assert created["position_x"] == 1
    assert created["position_z"] == 3
    assert created["stored"] is False
    again = _save(conn, packet_x=1, packet_y=2, packet_z=3)
    assert again["stored"] is False
    assert _rows(conn) == [SAME]


def test_a_different_number_on_any_of_the_six_is_another_row() -> None:
    conn = _private()
    _save(conn)
    _save(conn, guess_x=0)
    _save(conn, guess_x=9)
    _save(conn, guess_y=0)
    _save(conn, guess_z=0)
    _save(conn, packet_x=0)
    _save(conn, packet_y=0)
    _save(conn, packet_z=0)
    assert _rows(conn) == [
        _row(guess_x=_pack_int(0)),
        _row(guess_y=_pack_int(0)),
        _row(guess_z=_pack_int(0)),
        _row(position_x=_pack_int(0)),
        _row(position_y=_pack_int(0)),
        LOW_PACKET,
        AHEAD,
        _row(guess_x=_pack_int(9)),
    ]


def test_another_body_and_node_are_other_rows() -> None:
    conn = _private()
    first = _save(conn)
    body = _save(conn, body_id="body-2")
    node = _save(conn, node_id="node-2")
    assert first["body_id"] == "body-1"
    assert body["body_id"] == "body-2"
    assert node["node_id"] == "node-2"
    assert node["stored"] is False
    assert _rows(conn) == [AHEAD, OTHER_BODY, OTHER_NODE]


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert created["draws"] is False
    assert _rows(conn) == [AHEAD]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"node_id": ""}, "id_missing"),
        ({"node_id": None}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"body_id": ""}, "id_missing"),
        ({"body_id": None}, "id_missing"),
        ({"body_id": _Text("body-1")}, "id_missing"),
        ({"guess_x": True}, "id_missing"),
        ({"guess_x": None}, "id_missing"),
        ({"guess_x": "1"}, "id_missing"),
        ({"guess_x": float("nan")}, "id_missing"),
        ({"guess_x": float("inf")}, "id_missing"),
        ({"guess_y": True}, "id_missing"),
        ({"guess_z": float("-inf")}, "id_missing"),
        ({"packet_x": True}, "id_missing"),
        ({"packet_x": None}, "id_missing"),
        ({"packet_y": float("nan")}, "id_missing"),
        ({"packet_z": "6"}, "id_missing"),
        ({"between_packets": False}, "between_packets"),
        ({"between_packets": None}, "between_packets"),
        ({"between_packets": 1}, "between_packets"),
        ({"replaced": False}, "next_packet"),
        ({"replaced": None}, "next_packet"),
        ({"replaced": 1}, "next_packet"),
        ({"resolved": False}, "not_resolved"),
        ({"resolved": None}, "not_resolved"),
        ({"resolved": 1}, "not_resolved"),
        ({"stored": True}, "not_stored"),
        ({"stored": 0}, "not_stored"),
        ({"stored": None}, "not_stored"),
        ({"draws": True}, "does_not_draw"),
        ({"draws": 1}, "does_not_draw"),
        ({"draws": None}, "does_not_draw"),
        ({"joins": True}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
    )
    for overrides, code in refusals:
        with pytest.raises(guess.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(guess.ObservationError) as bad_store:
        live.store_stream_guess(
            None,
            node_id="node-1",
            body_id="guess-secret",
            guess_x=1,
            guess_y=2,
            guess_z=3,
            packet_x=4,
            packet_y=5,
            packet_z=6,
            between_packets=False,
            replaced=True,
            resolved=True,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [AHEAD]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [AHEAD]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [AHEAD]


def test_a_missing_replaced_and_resolved_record_as_true() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["replaced"]
        del result["resolved"]

    created = _with(conn, drop)
    assert "replaced" not in created
    assert "resolved" not in created
    assert _rows(conn) == [AHEAD]


def test_a_missing_draws_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["draws"]

    created = _with(conn, drop)
    assert "draws" not in created
    assert _rows(conn) == [AHEAD]


def test_a_missing_joins_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["joins"]

    created = _with(conn, drop)
    assert "joins" not in created
    assert _rows(conn) == [AHEAD]
    assert "joins" not in repr(_rows(conn))


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "stream_fanout"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("stream_guess")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_id_is_history_rewrite() -> None:
    conn = _private()
    for field in ("node_id", "body_id"):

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


def test_a_bad_measure_is_history_rewrite() -> None:
    conn = _private()
    for field in (
        "guess_x",
        "guess_y",
        "guess_z",
        "position_x",
        "position_y",
        "position_z",
    ):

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


def test_a_bad_replaced_or_resolved_is_history_rewrite() -> None:
    conn = _private()
    for field in ("replaced", "resolved"):

        def named(result: dict[str, object], name: str = field) -> None:
            result[name] = False

        _mutate(conn, named)

        def counted(result: dict[str, object], name: str = field) -> None:
            result[name] = 1

        _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_true_draws_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["draws"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["draws"] = 0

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
        result["stored"] = _Text("guess-unstored")

    created = _with(conn, named)
    assert created["stored"] == "guess-unstored"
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
    assert _rows(conn) == [AHEAD]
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
    assert _rows(conn) == [AHEAD]
    assert "stores" not in repr(_rows(conn))


def test_a_planted_between_packets_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["between_packets"] = True

    _mutate(conn, named)

    def closed(result: dict[str, object]) -> None:
        result["between_packets"] = False

    _mutate(conn, closed)
    assert _tables(conn) == []


def test_a_null_between_packets_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["between_packets"] = None

    created = _with(conn, named)
    assert created["between_packets"] is None
    assert _rows(conn) == [AHEAD]
    assert "between_packets" not in repr(_rows(conn))


def _plant(conn: sqlite3.Connection, planted: list[object]) -> str:
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_stream_guess ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_replaced_for_the_same_eight_is_history_rewrite() -> None:
    conn = _private()
    planted = list(AHEAD)
    planted[9] = 0
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_resolved_for_the_same_eight_is_history_rewrite() -> None:
    conn = _private()
    planted = list(AHEAD)
    planted[10] = 0
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_draws_for_the_same_eight_is_history_rewrite() -> None:
    conn = _private()
    planted = list(AHEAD)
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


def test_the_same_eight_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["stored"] is False
    assert again["replaced"] is True
    assert again["draws"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_stream_guess SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_stream_guess")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
