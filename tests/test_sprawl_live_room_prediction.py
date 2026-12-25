"""A room prediction is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_room_prediction as prediction_check  # noqa: E402
import sprawl_live_room_prediction as live  # noqa: E402


class _RoomName(str):
    pass


class _KindName(str):
    pass


class _Count(int):
    pass


COLUMNS = [
    "kind",
    "room_id",
    "ghost_until_measured",
    "readable",
]

PAIR = (
    "room_prediction",
    "room-1",
    1,
    1,
)
BLANK = (
    "room_prediction",
    " ",
    1,
    1,
)
LEAD = (
    "room_prediction",
    " room-1",
    1,
    1,
)
OTHER = (
    "room_prediction",
    "room-2",
    1,
    1,
)
CASE = (
    "room_prediction",
    "ROOM-1",
    1,
    1,
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "room_id": "room-1",
        "unseen_count": 0,
        "static_first": True,
        "benchmark_all_first": False,
        "ghost_until_measured": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-room-prediction-")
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


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields = _input(**overrides)
    return live.store_room_prediction(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, room_id, ghost_until_measured, readable
            FROM live_room_prediction
            ORDER BY room_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except prediction_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], room_id: str = "room-1") -> None:
    assert result == {
        "kind": "room_prediction",
        "readable": True,
        "stored": False,
        "ghost_until_measured": True,
        "room_id": room_id,
    }
    assert type(result["room_id"]) is str
    assert type(result["ghost_until_measured"]) is bool
    assert result["ghost_until_measured"] is True
    assert "unseen_count" not in result
    assert "static_first" not in result
    assert "benchmark_all_first" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "prediction-secret" not in rendered
    assert "prediction-unstored" not in rendered
    assert "prediction-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "prediction-secret" not in dumped
    assert "prediction-unstored" not in dumped
    assert "prediction-subclass-print" not in dumped
    assert "unseen_count" not in dumped
    assert "static_first" not in dumped
    assert "benchmark_all_first" not in dumped
    assert "benchmark_first" not in dumped
    assert "stall_entry" not in dumped
    assert "bad_room" not in dumped
    assert "bad_count" not in dumped
    assert "dishonest_claim" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_room", room_id="")
    _refuses(conn, "bad_room", room_id=None)
    _refuses(conn, "bad_room", room_id=1)
    _refuses(conn, "bad_room", room_id=True)
    _refuses(conn, "bad_room", room_id=False)
    _refuses(conn, "bad_room", room_id=b"room-1")
    _refuses(conn, "bad_room", room_id=_RoomName(""))
    _refuses(conn, "bad_room", room_id=_RoomName("room-1"))
    _refuses(conn, "bad_count", unseen_count=-1)
    _refuses(conn, "bad_count", unseen_count=True)
    _refuses(conn, "bad_count", unseen_count=False)
    _refuses(conn, "bad_count", unseen_count=1.0)
    _refuses(conn, "bad_count", unseen_count=None)
    _refuses(conn, "bad_count", unseen_count="3")
    _refuses(conn, "bad_count", unseen_count=_Count(4))
    _refuses(conn, "bad_count", unseen_count="prediction-secret")
    _refuses(conn, "benchmark_first", static_first=False)
    _refuses(conn, "benchmark_first", static_first=False, benchmark_all_first=True)
    _refuses(
        conn,
        "benchmark_first",
        static_first=False,
        ghost_until_measured=False,
    )
    _refuses(conn, "stall_entry", benchmark_all_first=True)
    _refuses(conn, "stall_entry", ghost_until_measured=False)
    _refuses(
        conn,
        "stall_entry",
        benchmark_all_first=True,
        ghost_until_measured=False,
    )
    _refuses(conn, "dishonest_claim", static_first=1)
    _refuses(conn, "dishonest_claim", static_first=None)
    _refuses(conn, "dishonest_claim", static_first="prediction-unstored")
    _refuses(conn, "dishonest_claim", benchmark_all_first="yes")
    _refuses(conn, "dishonest_claim", ghost_until_measured=None)
    _refuses(conn, "dishonest_claim", ghost_until_measured=0)
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance="yes")
    _refuses(conn, "dishonest_claim", routes_sol=None)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "bad_room", room_id="", holds_sol=True)
    _refuses(conn, "bad_count", unseen_count=-1, benchmark_all_first=True)
    _refuses(conn, "benchmark_first", static_first=False, holds_sol=True)


def test_a_prediction_records_the_room_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_room_prediction"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_room_prediction)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "key" not in lowered
        assert "balance" not in lowered
        assert "solana" not in lowered
        assert "session" not in lowered
        assert "sale" not in lowered
        assert "pending" not in lowered
        assert "sol" not in lowered
        assert "route" not in lowered
        assert "host" not in lowered.replace("ghost_until_measured", "")
        assert "transfer" not in lowered
        assert "owner" not in lowered
        assert "hold" not in lowered
        assert "public" not in lowered
    assert _rows(conn) == [PAIR]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        unseen_count=4,
        static_first=True,
        benchmark_all_first=False,
        ghost_until_measured=True,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_room_prediction(
        conn,
        room_id="room-1",
        unseen_count=0,
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_an_unseen_count_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn, unseen_count=0)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    for count in (0, 1, 4, 40):
        again = _store(conn, unseen_count=count)
        _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_false_benchmark_all_first_bit_does_not_change_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        benchmark_all_first=False,
        static_first=True,
        ghost_until_measured=True,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_zero_and_positive_unseen_record_only_the_room() -> None:
    conn = _private()
    created = _store(conn, unseen_count=4, static_first=True)
    _quiet(created)
    again = _store(conn, unseen_count=0)
    _quiet(again)
    assert _rows(conn) == [PAIR]
    _stays_off(_dump(conn))


def test_the_rooms_are_different_rows() -> None:
    conn = _private()
    pair = _store(conn, unseen_count=4)
    _quiet(pair)
    blank = _store(conn, room_id=" ", unseen_count=1)
    _quiet(blank, room_id=" ")
    lead = _store(conn, room_id=" room-1", unseen_count=40)
    _quiet(lead, room_id=" room-1")
    other = _store(conn, room_id="room-2", unseen_count=2)
    _quiet(other, room_id="room-2")
    marked = _store(conn, room_id="ROOM-1", unseen_count=9)
    _quiet(marked, room_id="ROOM-1")
    again = _store(conn, benchmark_all_first=False, holds_sol=False)
    _quiet(again)
    assert _rows(conn) == [BLANK, LEAD, CASE, PAIR, OTHER]
    _stays_off(_dump(conn))


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []


def test_a_refusal_after_a_row_leaves_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_room_prediction
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_room_prediction = other
    try:
        created = _store(conn)
    finally:
        live.check_room_prediction = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_room_prediction_writes_nothing() -> None:
    original = live.check_room_prediction
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "local_render_policy"
        return result

    live.check_room_prediction = other
    try:
        created = _store(conn)
    finally:
        live.check_room_prediction = original
    assert created["kind"] == "local_render_policy"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_room_prediction
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_room_prediction = missing
    try:
        created = _store(conn)
    finally:
        live.check_room_prediction = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_room_prediction
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_room_prediction = noisy
    try:
        created = _store(conn)
    finally:
        live.check_room_prediction = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_room_prediction
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_room_prediction = missing
    try:
        created = _store(conn)
    finally:
        live.check_room_prediction = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_room_prediction
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_room_prediction = noisy
    try:
        created = _store(conn)
    finally:
        live.check_room_prediction = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_room_prediction

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_room_prediction = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_room_prediction = original
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    conn = _private()

    def unreadable(result: dict[str, object]) -> None:
        result["readable"] = False

    _swap(conn, unreadable)


def test_a_stored_result_is_history_rewrite() -> None:
    conn = _private()

    def stored(result: dict[str, object]) -> None:
        result["stored"] = True

    _swap(conn, stored)


def test_a_kind_that_is_a_string_subclass_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["kind"] = _KindName("room_prediction")

    _swap(conn, marked)


def test_a_missing_room_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["room_id"]

    _swap(conn, missing)


def test_an_empty_room_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["room_id"] = ""

    _swap(conn, empty)


def test_a_room_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["room_id"] = 1

    _swap(conn, marked)


def test_a_returned_room_subclass_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["room_id"] = _RoomName("room-1")

    _swap(conn, marked)


def test_a_string_subclass_room_is_bad_room() -> None:
    conn = _private()
    _refuses(conn, "bad_room", room_id=_RoomName("prediction-subclass-print"))
    assert _tables(conn) == []


def test_a_missing_ghost_until_measured_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["ghost_until_measured"]

    _swap(conn, missing)


def test_a_false_ghost_until_measured_bit_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["ghost_until_measured"] = False

    _swap(conn, marked)


def test_a_ghost_until_measured_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["ghost_until_measured"] = 1

    _swap(conn, noisy)


def test_a_true_balance_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["balance"] = True

    _swap(conn, funded)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "unseen_count",
        "static_first",
        "benchmark_all_first",
        "balance",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    )
    for name in names:
        conn = _private()

        def named(result: dict[str, object], flag: str = name) -> None:
            result[flag] = True

        _swap(conn, named)


def test_a_count_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["unseen_count"] = 0

    _swap(conn, marked)


def test_a_positive_count_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["unseen_count"] = 4

    _swap(conn, marked)


def test_a_static_first_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["static_first"] = True

    _swap(conn, marked)


def test_a_benchmark_all_first_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["benchmark_all_first"] = True

    _swap(conn, marked)


def test_a_missing_unseen_count_still_records_the_row() -> None:
    original = live.check_room_prediction
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("unseen_count", None)
        return result

    live.check_room_prediction = missing
    try:
        created = _store(conn, unseen_count=4)
    finally:
        live.check_room_prediction = original
    assert "unseen_count" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "unseen_count" not in _dump(conn)


def test_a_missing_static_first_bit_still_records_the_row() -> None:
    original = live.check_room_prediction
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("static_first", None)
        return result

    live.check_room_prediction = missing
    try:
        created = _store(conn, static_first=True)
    finally:
        live.check_room_prediction = original
    assert "static_first" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "static_first" not in _dump(conn)


def test_a_missing_benchmark_all_first_bit_still_records_the_row() -> None:
    original = live.check_room_prediction
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("benchmark_all_first", None)
        return result

    live.check_room_prediction = missing
    try:
        created = _store(conn, room_id="room-2", benchmark_all_first=False)
    finally:
        live.check_room_prediction = original
    assert "benchmark_all_first" not in created
    _quiet(created, room_id="room-2")
    assert _rows(conn) == [OTHER]
    assert "benchmark_all_first" not in _dump(conn)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_room_prediction
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["unseen_count"] = False
        result["static_first"] = False
        result["benchmark_all_first"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_room_prediction = marked
    try:
        created = _store(conn, unseen_count=4)
    finally:
        live.check_room_prediction = original
    assert created["unseen_count"] is False
    assert created["static_first"] is False
    assert created["benchmark_all_first"] is False
    assert created["room_id"] == "room-1"
    assert created["ghost_until_measured"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    assert "unseen_count" not in dumped
    assert "static_first" not in dumped
    assert "benchmark_all_first" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_room_prediction (
            kind, room_id, ghost_until_measured, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_prediction_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PAIR)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, unseen_count=4)
    _quiet(again)
    omitted = live.store_room_prediction(
        conn,
        room_id="room-1",
        unseen_count=0,
    )
    _quiet(omitted)
    explicit = _store(conn, unseen_count=40, routes_sol=False)
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_planted_ghost_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "room_prediction",
        "room-1",
        0,
        1,
    )
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "room_prediction",
        "room-1",
        1,
        0,
    )
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_whitespace_room_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, room_id=" ", unseen_count=4)
    _quiet(created, room_id=" ")
    again = _store(conn, room_id=" ", holds_sol=False)
    _quiet(again, room_id=" ")
    assert _rows(conn) == [BLANK, PAIR]
    _stays_off(_dump(conn))


def test_a_spaced_room_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, room_id=" room-1", unseen_count=9)
    _quiet(created, room_id=" room-1")
    again = _store(conn, room_id=" room-1", routes_sol=False)
    _quiet(again, room_id=" room-1")
    assert _rows(conn) == [LEAD, PAIR]
    _stays_off(_dump(conn))


def test_a_different_room_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, room_id="room-2", unseen_count=4)
    _quiet(created, room_id="room-2")
    again = _store(conn, room_id="room-2", unseen_count=0)
    _quiet(again, room_id="room-2")
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_case_different_room_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, room_id="ROOM-1", unseen_count=2)
    _quiet(created, room_id="ROOM-1")
    again = _store(conn, room_id="ROOM-1", benchmark_all_first=False)
    _quiet(again, room_id="ROOM-1")
    assert _rows(conn) == [CASE, PAIR]
    _stays_off(_dump(conn))


def test_a_returned_room_is_the_row() -> None:
    original = live.check_room_prediction
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["room_id"] = "room-2"
        return result

    live.check_room_prediction = marked
    try:
        seen = _store(conn, unseen_count=4)
        _quiet(seen, room_id="room-2")
    finally:
        live.check_room_prediction = original
    assert _rows(conn) == [OTHER]
    _stays_off(_dump(conn))


def test_an_int_subclass_count_stays_off_the_row() -> None:
    conn = _private()
    _refuses(conn, "bad_count", unseen_count=_Count(4))
    assert _tables(conn) == []


def test_a_leaked_count_stays_off_the_row() -> None:
    original = live.check_room_prediction
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "prediction-secret"
        result["note"] = "prediction-unstored"
        result["label"] = "prediction-subclass-print"
        result["unseen_count"] = False
        result["static_first"] = False
        result["benchmark_all_first"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_room_prediction = leaked
    try:
        created = _store(conn, unseen_count=4)
        other = _store(conn, room_id="room-2", unseen_count=9)
    finally:
        live.check_room_prediction = original
    assert created["kind"] == "room_prediction"
    assert created["room_id"] == "room-1"
    assert created["ghost_until_measured"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["room_id"] == "room-2"
    assert other["stored"] is False
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "room_prediction" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_room_prediction SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_room_prediction")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_count_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_room_prediction(  # type: ignore[call-arg]
            conn,
            room_id="room-1",
            unseen_count=0,
            body="prediction-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_room_prediction(conn, "room-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_room_prediction(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
