"""A presence consensus is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_presence_consensus as live  # noqa: E402
import sprawl_presence_consensus as consensus_check  # noqa: E402


COLUMNS = [
    "kind",
    "node_id",
    "presence_nonce",
    "set_count",
    "room_placement",
    "readable",
]

PAIR = (
    "presence_consensus",
    "node-1",
    "4",
    "2",
    0,
    1,
)
EMPTY = (
    "presence_consensus",
    "node-1",
    "4",
    "0",
    0,
    1,
)
ONE = (
    "presence_consensus",
    "node-1",
    "4",
    "1",
    0,
    1,
)
THREE = (
    "presence_consensus",
    "node-1",
    "4",
    "3",
    0,
    1,
)
ZERO = (
    "presence_consensus",
    "node-1",
    "0",
    "2",
    0,
    1,
)
NEXT = (
    "presence_consensus",
    "node-1",
    "5",
    "2",
    0,
    1,
)
LARGE = (
    "presence_consensus",
    "node-1",
    str(2**80),
    "2",
    0,
    1,
)
BLANK = (
    "presence_consensus",
    " ",
    "4",
    "2",
    0,
    1,
)
OTHER = (
    "presence_consensus",
    "node-2",
    "4",
    "2",
    0,
    1,
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "presence_nonce": 4,
        "participant_ids": ["alpha", "beta"],
        "compared_nonce": 4,
        "room_ids": None,
        "mismatch": False,
        "grace": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-presence-consensus-")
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
    return live.store_presence_consensus(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, node_id, presence_nonce, set_count, room_placement,
                   readable
            FROM live_presence_consensus
            ORDER BY node_id, presence_nonce, set_count
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except consensus_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    node_id: str = "node-1",
    presence_nonce: int = 4,
    count: int = 2,
) -> None:
    assert result == {
        "kind": "presence_consensus",
        "readable": True,
        "stored": False,
        "room_placement": False,
        "node_id": node_id,
        "presence_nonce": presence_nonce,
        "count": count,
    }
    assert type(result["presence_nonce"]) is int
    assert type(result["count"]) is int
    assert "participant_ids" not in result
    assert "compared_nonce" not in result
    assert "room_ids" not in result
    assert "mismatch" not in result
    assert "grace" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    assert "balance" not in result
    assert "alpha" not in result.values()
    assert "beta" not in result.values()
    rendered = repr(result)
    assert "consensus-secret" not in rendered
    assert "consensus-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "consensus-secret" not in dumped
    assert "consensus-unstored" not in dumped
    assert "alpha" not in dumped
    assert "beta" not in dumped
    assert "participant_ids" not in dumped
    assert "compared_nonce" not in dumped
    assert "room_ids" not in dumped
    assert "room-a" not in dumped
    assert "mismatch" not in dumped
    assert "grace" not in dumped
    assert "room_in_hash" not in dumped
    assert "mismatched_nonce" not in dumped
    assert "persistent_mismatch" not in dumped
    assert "bad_node" not in dumped
    assert "bad_nonce" not in dumped
    assert "bad_participants" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_node", node_id="")
    _refuses(conn, "bad_node", node_id=None)
    _refuses(conn, "bad_node", node_id=1)
    _refuses(conn, "bad_nonce", presence_nonce=-1, compared_nonce=-1)
    _refuses(conn, "bad_nonce", presence_nonce=True, compared_nonce=1)
    _refuses(conn, "bad_nonce", presence_nonce=False, compared_nonce=0)
    _refuses(conn, "bad_nonce", presence_nonce=1.0)
    _refuses(conn, "bad_nonce", presence_nonce=None)
    _refuses(conn, "bad_nonce", presence_nonce="4")
    _refuses(conn, "bad_participants", participant_ids=("alpha",))
    _refuses(conn, "bad_participants", participant_ids=["alpha", ""])
    _refuses(conn, "bad_participants", participant_ids=["alpha", 2])
    _refuses(conn, "bad_participants", participant_ids=["alpha", "alpha"])
    _refuses(conn, "bad_participants", participant_ids=None)
    _refuses(conn, "bad_participants", participant_ids="consensus-secret")
    _refuses(conn, "room_in_hash", room_ids=["room-a"])
    _refuses(conn, "room_in_hash", room_ids="")
    _refuses(conn, "room_in_hash", room_ids="room-a")
    _refuses(conn, "room_in_hash", room_ids=())
    _refuses(conn, "mismatched_nonce", compared_nonce=5)
    _refuses(conn, "mismatched_nonce", compared_nonce=True)
    _refuses(conn, "mismatched_nonce", compared_nonce=None)
    _refuses(conn, "mismatched_nonce", compared_nonce=4.0)
    _refuses(conn, "persistent_mismatch", mismatch=True, grace=False)
    _refuses(conn, "persistent_mismatch", mismatch=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance="yes")
    _refuses(conn, "dishonest_claim", routes_sol=None)
    _refuses(conn, "dishonest_claim", mismatch=1)
    _refuses(conn, "dishonest_claim", grace=0)
    _refuses(conn, "dishonest_claim", grace="consensus-unstored")
    _refuses(conn, "dishonest_claim", mismatch="consensus-secret")
    _refuses(conn, "holds_sol", holds_sol=True, node_id="")
    _refuses(
        conn,
        "bad_node",
        node_id="",
        presence_nonce=-1,
        compared_nonce=-1,
    )
    _refuses(
        conn,
        "bad_nonce",
        presence_nonce=-1,
        compared_nonce=-1,
        participant_ids=["alpha", "alpha"],
    )
    _refuses(
        conn,
        "bad_participants",
        participant_ids=["alpha", ""],
        room_ids=["room-a"],
    )
    _refuses(conn, "room_in_hash", room_ids=["room-a"], compared_nonce=5)
    _refuses(
        conn,
        "mismatched_nonce",
        compared_nonce=5,
        mismatch=True,
        grace=False,
    )
    _refuses(conn, "dishonest_claim", mismatch=1, grace=False)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)


def test_a_claim_records_the_count_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_presence_consensus"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_presence_consensus)")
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
        assert "host" not in lowered
        assert "transfer" not in lowered
        assert "owner" not in lowered
        assert "participant" not in lowered
        assert "mismatch" not in lowered
        assert "grace" not in lowered
        assert "hash" not in lowered
        assert "compared" not in lowered
        assert "ids" not in lowered
        assert "home" not in lowered
    assert _rows(conn) == [PAIR]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        mismatch=False,
        grace=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_presence_consensus(
        conn,
        node_id="node-1",
        presence_nonce=4,
        participant_ids=["alpha", "beta"],
        compared_nonce=4,
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_different_set_with_the_same_count_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    ordered = _store(conn, participant_ids=["beta", "alpha"])
    _quiet(ordered)
    renamed = _store(
        conn,
        participant_ids=["consensus-secret", "consensus-unstored"],
        mismatch=False,
        grace=False,
    )
    _quiet(renamed)
    spaced = _store(conn, participant_ids=["alpha", " "])
    _quiet(spaced)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_an_empty_set_records_zero_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn, participant_ids=[], room_ids=[])
    _quiet(created, count=0)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, participant_ids=[], room_ids=[], holds_sol=False)
    _quiet(again, count=0)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [EMPTY]
    _stays_off(before)


def test_a_zero_nonce_records_the_nonce_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn, presence_nonce=0, compared_nonce=0)
    _quiet(created, presence_nonce=0)
    assert type(created["presence_nonce"]) is int
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        presence_nonce=0,
        compared_nonce=0,
        grace=False,
        routes_sol=False,
    )
    _quiet(again, presence_nonce=0)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ZERO]
    _stays_off(before)


def test_a_large_nonce_stays_text_and_a_repeat_does_not_write() -> None:
    conn = _private()
    nonce = 2**80
    created = _store(conn, presence_nonce=nonce, compared_nonce=nonce)
    _quiet(created, presence_nonce=nonce)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        presence_nonce=nonce,
        compared_nonce=nonce,
        writes_balance=False,
    )
    _quiet(again, presence_nonce=nonce)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [LARGE]
    _stays_off(before)


def test_a_grace_mismatch_does_not_change_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    covered = _store(conn, mismatch=True, grace=True)
    _quiet(covered)
    quiet = _store(conn, mismatch=False, grace=True, holds_sol=False)
    _quiet(quiet)
    assert "mismatch" not in covered
    assert "grace" not in covered
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_an_empty_room_list_does_not_change_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, room_ids=[], routes_sol=False)
    _quiet(again)
    assert "room_ids" not in again
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_false_flag_does_not_change_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        mismatch=False,
        grace=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_the_nonce_and_the_count_are_different_rows() -> None:
    conn = _private()
    pair = _store(conn)
    _quiet(pair)
    empty = _store(conn, participant_ids=[])
    _quiet(empty, count=0)
    one = _store(conn, participant_ids=[" "])
    _quiet(one, count=1)
    three = _store(conn, participant_ids=["alpha", "beta", "consensus-secret"])
    _quiet(three, count=3)
    zero = _store(conn, presence_nonce=0, compared_nonce=0)
    _quiet(zero, presence_nonce=0)
    nxt = _store(conn, presence_nonce=5, compared_nonce=5)
    _quiet(nxt, presence_nonce=5)
    again = _store(
        conn,
        participant_ids=["beta", "alpha"],
        room_ids=[],
        mismatch=True,
        grace=True,
        holds_sol=False,
    )
    _quiet(again)
    assert _rows(conn) == [ZERO, EMPTY, ONE, PAIR, THREE, NEXT]
    _stays_off(_dump(conn))


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_presence_consensus
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_presence_consensus = missing
    try:
        created = _store(conn)
    finally:
        live.check_presence_consensus = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_presence_consensus
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_presence_consensus = noisy
    try:
        created = _store(conn)
    finally:
        live.check_presence_consensus = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_presence_consensus_writes_nothing() -> None:
    original = live.check_presence_consensus
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "movement_cap"
        return result

    live.check_presence_consensus = other
    try:
        created = _store(conn)
    finally:
        live.check_presence_consensus = original
    assert created["kind"] == "movement_cap"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_presence_consensus
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_presence_consensus = missing
    try:
        created = _store(conn)
    finally:
        live.check_presence_consensus = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_presence_consensus
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_presence_consensus = noisy
    try:
        created = _store(conn)
    finally:
        live.check_presence_consensus = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_presence_consensus
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_presence_consensus = missing
    try:
        created = _store(conn)
    finally:
        live.check_presence_consensus = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_presence_consensus
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_presence_consensus = noisy
    try:
        created = _store(conn)
    finally:
        live.check_presence_consensus = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_presence_consensus

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_presence_consensus = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_presence_consensus = original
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


def test_a_missing_node_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["node_id"]

    _swap(conn, missing)


def test_an_empty_node_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["node_id"] = ""

    _swap(conn, empty)


def test_a_node_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("node-1",), b"node-1"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["node_id"] = value

        _swap(conn, noisy)


def test_a_missing_nonce_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["presence_nonce"]

    _swap(conn, missing)


def test_a_negative_nonce_is_history_rewrite() -> None:
    conn = _private()

    def negative(result: dict[str, object]) -> None:
        result["presence_nonce"] = -1

    _swap(conn, negative)


def test_a_nonce_that_is_not_an_int_is_history_rewrite() -> None:
    for bad in (None, True, False, 4.0, "4", (4,), b"4"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["presence_nonce"] = value

        _swap(conn, noisy)


def test_a_missing_count_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["count"]

    _swap(conn, missing)


def test_a_negative_count_is_history_rewrite() -> None:
    conn = _private()

    def negative(result: dict[str, object]) -> None:
        result["count"] = -1

    _swap(conn, negative)


def test_a_count_that_is_not_an_int_is_history_rewrite() -> None:
    for bad in (None, True, False, 2.0, "2", (2,), b"2"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["count"] = value

        _swap(conn, noisy)


def test_a_missing_room_placement_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["room_placement"]

    _swap(conn, missing)


def test_a_true_room_placement_bit_is_history_rewrite() -> None:
    conn = _private()

    def placed(result: dict[str, object]) -> None:
        result["room_placement"] = True

    _swap(conn, placed)


def test_a_room_placement_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "no", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["room_placement"] = value

        _swap(conn, noisy)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "participant_ids",
        "compared_nonce",
        "room_ids",
        "mismatch",
        "grace",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    )
    for name in names:
        conn = _private()

        def named(result: dict[str, object], flag: str = name) -> None:
            result[flag] = True

        _swap(conn, named)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["mismatch"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_presence_consensus (
            kind, node_id, presence_nonce, set_count, room_placement, readable
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PAIR)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    omitted = live.store_presence_consensus(
        conn,
        node_id="node-1",
        presence_nonce=4,
        participant_ids=["beta", "alpha"],
        compared_nonce=4,
    )
    _quiet(omitted)
    explicit = _store(
        conn,
        mismatch=True,
        grace=True,
        room_ids=[],
        holds_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    assert "consensus-secret" not in before


def test_a_planted_room_placement_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "presence_consensus",
        "node-1",
        "4",
        "2",
        1,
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
        "presence_consensus",
        "node-1",
        "4",
        "2",
        0,
        0,
    )
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_whitespace_node_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, node_id=" ")
    _quiet(created, node_id=" ")
    again = _store(conn, node_id=" ", holds_sol=False)
    _quiet(again, node_id=" ")
    assert _rows(conn) == [BLANK, PAIR]
    _stays_off(_dump(conn))


def test_a_different_node_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, node_id="node-2")
    _quiet(created, node_id="node-2")
    again = _store(conn, node_id="node-2", grace=False, routes_sol=False)
    _quiet(again, node_id="node-2")
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_different_nonce_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, presence_nonce=5, compared_nonce=5)
    _quiet(created, presence_nonce=5)
    again = _store(
        conn,
        presence_nonce=5,
        compared_nonce=5,
        room_ids=[],
        writes_balance=False,
    )
    _quiet(again, presence_nonce=5)
    assert _rows(conn) == [PAIR, NEXT]
    _stays_off(_dump(conn))


def test_a_different_count_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, participant_ids=["alpha"])
    _quiet(created, count=1)
    again = _store(conn, participant_ids=["beta"], mismatch=False, holds_sol=False)
    _quiet(again, count=1)
    assert _rows(conn) == [ONE, PAIR]
    _stays_off(_dump(conn))


def test_a_returned_node_nonce_and_count_are_the_row() -> None:
    original = live.check_presence_consensus
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["node_id"] = "node-2"
        result["presence_nonce"] = 0
        result["count"] = 1
        return result

    live.check_presence_consensus = marked
    try:
        seen = _store(conn)
        _quiet(seen, node_id="node-2", presence_nonce=0, count=1)
    finally:
        live.check_presence_consensus = original
    assert _rows(conn) == [
        (
            "presence_consensus",
            "node-2",
            "0",
            "1",
            0,
            1,
        )
    ]
    _stays_off(_dump(conn))


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_presence_consensus
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "consensus-secret"
        result["note"] = "consensus-unstored"
        result["participant_ids"] = False
        result["compared_nonce"] = False
        result["room_ids"] = False
        result["mismatch"] = False
        result["grace"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_presence_consensus = leaked
    try:
        created = _store(conn)
        other = _store(conn, node_id="node-2")
    finally:
        live.check_presence_consensus = original
    assert created["kind"] == "presence_consensus"
    assert created["node_id"] == "node-1"
    assert created["presence_nonce"] == 4
    assert created["count"] == 2
    assert created["room_placement"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["node_id"] == "node-2"
    assert other["room_placement"] is False
    assert other["stored"] is False
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "presence_consensus" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_presence_consensus SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_presence_consensus")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_note_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_presence_consensus(  # type: ignore[call-arg]
            conn,
            node_id="node-1",
            presence_nonce=4,
            participant_ids=["alpha", "beta"],
            compared_nonce=4,
            body="consensus-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_compared_nonce_is_type_error() -> None:
    conn = _private()
    try:
        live.store_presence_consensus(  # type: ignore[call-arg]
            conn,
            node_id="node-1",
            presence_nonce=4,
            participant_ids=["alpha", "beta"],
        )
    except TypeError:
        pass
    else:
        raise AssertionError("compared")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_presence_consensus(  # type: ignore[misc]
            conn,
            "node-1",
            4,
            ["alpha", "beta"],
            4,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_presence_consensus(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
