"""A movement request is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import struct
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_movement_request as request  # noqa: E402
import sprawl_live_movement_request as live  # noqa: E402


class _Text(str):
    pass


class _Num(int):
    pass


def _i(value: int) -> bytes:
    return b"i" + str(value).encode("ascii")


def _f(value: float) -> bytes:
    return b"f" + struct.pack(">d", value)


DELTA = (
    "movement_request",
    "node-hall",
    "user-mina",
    "delta",
    _i(1),
    _i(0),
    _i(-2),
    None,
    None,
    None,
    "node",
    1,
    1,
)

ABSOLUTE = (
    "movement_request",
    "node-hall",
    "user-mina",
    "absolute",
    None,
    None,
    None,
    _i(4),
    _i(5),
    _i(6),
    "node",
    1,
    1,
)

FLOAT = (
    "movement_request",
    "node-hall",
    "user-mina",
    "delta",
    _f(1.0),
    _f(0.0),
    _f(-2.0),
    None,
    None,
    None,
    "node",
    1,
    1,
)

_COLUMNS = """
    kind, node_id, user_id, form, dx, dy, dz,
    target_x, target_y, target_z, controlled_by, accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-movement-request-")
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
        "node_id": "node-hall",
        "user_id": "user-mina",
        "form": "delta",
        "controlled_by": "node",
        "dx": 1,
        "dy": 0,
        "dz": -2,
    }
    fields.update(overrides)
    return fields


def _absolute(**overrides: object) -> dict[str, object]:
    fields = _fields(
        form="absolute",
        dx=None,
        dy=None,
        dz=None,
        target_x=4,
        target_y=5,
        target_z=6,
    )
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_movement_request(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_movement_request
            ORDER BY
                node_id, user_id, form, dx, dy, dz,
                target_x, target_y, target_z
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except request.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(result: dict[str, object]) -> None:
    assert result["kind"] == "movement_request"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert type(result["node_id"]) is str
    assert type(result["user_id"]) is str
    assert type(result["form"]) is str
    assert type(result["controlled_by"]) is str
    assert "accepted" not in result
    assert result["controlled_by"] == "node"
    assert result["dictates"] is False
    assert result["writes_position"] is False
    assert result["accepts"] is False
    assert result["commits"] is False
    assert result["guess"] is False
    assert result["granted_write"] is False
    assert result["joins"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    rendered = repr(result)
    assert "request-secret" not in rendered
    assert "request-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "request-secret" not in dumped
    assert "request-unstored" not in dumped
    assert "stored" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "joins" not in dumped
    assert "dictates" not in dumped
    assert "writes_position" not in dumped
    assert "commits" not in dumped
    assert "guess" not in dumped
    assert "granted_write" not in dumped
    assert "balance" not in dumped
    assert "fee" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped


def _with(conn: sqlite3.Connection, change) -> dict[str, object]:
    original = live.check_movement_request

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_movement_request = wrapped
    try:
        return _store(conn)
    finally:
        live.check_movement_request = original


def _mutate(conn: sqlite3.Connection, change) -> None:
    original = live.check_movement_request

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_movement_request = wrapped
    try:
        try:
            _store(conn)
        except request.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_movement_request = original


def test_a_delta_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _store(conn)
    _reading(created)
    assert created["form"] == "delta"
    assert created["dx"] == 1
    assert type(created["dx"]) is int
    assert created["dy"] == 0
    assert created["dz"] == -2
    assert created["target_x"] is None
    assert created["target_y"] is None
    assert created["target_z"] is None
    assert _rows(conn) == [DELTA]
    assert DELTA[5] == b"i0"
    assert DELTA[7] is None
    assert _tables(conn) == ["live_movement_request"]
    _stays_off(_dump(conn))


def test_the_same_nine_do_not_write_again() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, joins=False, holds_sol=False, dictates=False)
    _reading(again)
    assert again["dx"] == 1
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_delta_and_an_absolute_and_a_float_are_different_rows() -> None:
    conn = _private()
    stayed = _store(conn)
    floated = _store(conn, dx=1.0, dy=0.0, dz=-2.0)
    placed = live.store_movement_request(conn, **_absolute())
    other = _store(conn, user_id="user-kip")
    moved = _store(conn, node_id="node-garden")
    stepped = _store(conn, dy=1)
    assert stayed["form"] == "delta"
    assert type(floated["dx"]) is float
    assert floated["dx"] == 1.0
    assert floated["target_x"] is None
    assert placed["form"] == "absolute"
    assert placed["dx"] is None
    assert placed["target_x"] == 4
    assert type(placed["target_x"]) is int
    assert other["user_id"] == "user-kip"
    assert moved["node_id"] == "node-garden"
    assert stepped["dy"] == 1
    assert _rows(conn) == [
        (
            "movement_request",
            "node-garden",
            "user-mina",
            "delta",
            _i(1),
            _i(0),
            _i(-2),
            None,
            None,
            None,
            "node",
            1,
            1,
        ),
        (
            "movement_request",
            "node-hall",
            "user-kip",
            "delta",
            _i(1),
            _i(0),
            _i(-2),
            None,
            None,
            None,
            "node",
            1,
            1,
        ),
        ABSOLUTE,
        FLOAT,
        DELTA,
        (
            "movement_request",
            "node-hall",
            "user-mina",
            "delta",
            _i(1),
            _i(1),
            _i(-2),
            None,
            None,
            None,
            "node",
            1,
            1,
        ),
    ]


def test_an_empty_node_id_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "node_id_missing", node_id="")
    _refuses(conn, "node_id_missing", node_id=_Text("node-hall"))
    _refuses(conn, "node_id_missing", node_id="", user_id="")


def test_an_empty_user_id_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "user_id_missing", user_id="")
    _refuses(conn, "user_id_missing", user_id=_Text("user-mina"))


def test_a_bad_form_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "bad_form", form="sideways")
    _refuses(conn, "bad_form", form=_Text("delta"))
    _refuses(conn, "bad_form", form="")


def test_one_form_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "one_form", target_x=1)
    _refuses(
        conn,
        "one_form",
        form="absolute",
        dx=1,
        target_x=4,
        target_y=5,
        target_z=6,
    )


def test_a_missing_ask_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "ask_missing", dy=None)
    _refuses(conn, "ask_missing", dx=True)
    _refuses(conn, "ask_missing", dx=float("nan"))
    _refuses(conn, "ask_missing", dz=float("inf"))
    _refuses(
        conn,
        "ask_missing",
        form="absolute",
        dx=None,
        dy=None,
        dz=None,
        target_x=4,
        target_y=5,
    )


def test_the_node_is_the_one_that_would_decide() -> None:
    conn = _private()
    _refuses(conn, "not_node", controlled_by="player")
    _refuses(conn, "not_node", controlled_by=_Text("node"))
    _refuses(conn, "not_node", controlled_by="")
    _refuses(conn, "dictates", dictates="no")
    _refuses(conn, "does_not_dictate", dictates=True)
    _refuses(conn, "writes_position", writes_position=1)
    _refuses(conn, "request_is_not_position", writes_position=True)


def test_the_ask_does_not_accept_or_commit() -> None:
    conn = _private()
    _refuses(conn, "accepts", accepts="no")
    _refuses(conn, "does_not_accept", accepts=True)
    _refuses(conn, "commits", commits=0)
    _refuses(conn, "does_not_commit", commits=True)
    _refuses(conn, "guess", guess="no")
    _refuses(conn, "not_a_guess", guess=True)
    _refuses(conn, "granted_write", granted_write=1)
    _refuses(conn, "not_a_write", granted_write=True)
    _refuses(conn, "joins", joins="no")
    _refuses(conn, "does_not_join", joins=True)


def test_a_balance_on_the_input_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "holds_sol", holds_sol="no")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=1)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_refusal_leaves_a_stored_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        _store(conn, holds_sol=True)
    except request.ObservationError as exc:
        assert exc.code == "holds_sol"
    else:
        raise AssertionError("holds_sol")
    assert _dump(conn) == before


def test_a_missing_unused_number_records_as_null() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        for name in (
            "target_x",
            "target_y",
            "target_z",
            "dictates",
            "writes_position",
            "accepts",
            "commits",
            "guess",
            "granted_write",
            "joins",
            "holds_sol",
            "writes_balance",
            "routes_sol",
            "stored",
            "readable",
            "kind",
            "accepted",
            "controlled_by",
        ):
            result.pop(name, None)

    created = _with(conn, dropped)
    assert "kind" not in created
    assert "accepted" not in created
    assert "controlled_by" not in created
    assert "target_x" not in created
    assert _rows(conn) == [DELTA]


def test_a_missing_delta_number_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("dx")

    _mutate(conn, dropped)
    assert _tables(conn) == []


def test_a_number_on_the_other_form_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["target_x"] = 1

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_returned_number_that_is_not_a_number_is_history_rewrite() -> None:
    conn = _private()

    def boolean(result: dict[str, object]) -> None:
        result["dx"] = True

    _mutate(conn, boolean)

    def named(result: dict[str, object]) -> None:
        result["dy"] = _Num(0)

    _mutate(conn, named)

    def endless(result: dict[str, object]) -> None:
        result["dz"] = float("nan")

    _mutate(conn, endless)
    assert _tables(conn) == []


def test_a_returned_form_that_is_not_plain_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("form")

    _mutate(conn, missing)

    def named(result: dict[str, object]) -> None:
        result["form"] = _Text("delta")

    _mutate(conn, named)

    def other(result: dict[str, object]) -> None:
        result["form"] = "sideways"

    _mutate(conn, other)
    assert _tables(conn) == []


def test_a_returned_id_that_is_not_plain_is_history_rewrite() -> None:
    conn = _private()

    def unnamed(result: dict[str, object]) -> None:
        result.pop("node_id")

    _mutate(conn, unnamed)

    def empty(result: dict[str, object]) -> None:
        result["user_id"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["node_id"] = _Text("node-hall")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_controlled_by_that_is_not_node_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["controlled_by"] = "player"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["controlled_by"] = _Text("node")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_movement_request_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "plugin_priority"

    created = _with(conn, named)
    assert created["kind"] == "plugin_priority"
    assert _tables(conn) == []


def test_a_kind_subclass_of_movement_request_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _Text("movement_request")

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


def test_a_stored_bit_that_is_true_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("request-unstored")

    created = _with(conn, named)
    assert created["stored"] == "request-unstored"
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["holds_sol"] = True

    _mutate(conn, named)

    def fee(result: dict[str, object]) -> None:
        result["fee"] = _Text("request-secret")

    _mutate(conn, fee)

    def joined(result: dict[str, object]) -> None:
        result["joins"] = _Text("no")

    _mutate(conn, joined)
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
    assert _rows(conn) == [DELTA]
    _stays_off(_dump(conn))


def test_a_planted_different_controller_is_history_rewrite_and_leaves_the_row() -> None:
    conn = _private()
    planted = list(DELTA)
    planted[10] = "player"
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_movement_request ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
        INSERT INTO live_movement_request ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        DELTA,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(DELTA)
    planted[11] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_movement_request ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
        conn.execute("UPDATE live_movement_request SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_movement_request")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
