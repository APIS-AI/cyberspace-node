"""A node edge is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_node_edge as live  # noqa: E402
import sprawl_node_edge as edge_check  # noqa: E402


COLUMNS = [
    "kind",
    "user_id",
    "event",
    "ejects",
    "readable",
]

INSIDE = (
    "node_edge",
    "walker",
    "inside",
    0,
    1,
)
HIT = (
    "node_edge",
    "walker",
    "hit_edge",
    0,
    1,
)
OUTSIDE = (
    "node_edge",
    "walker",
    "outside_bounds",
    0,
    1,
)
BLANK = (
    "node_edge",
    " ",
    "inside",
    0,
    1,
)
OTHER = (
    "node_edge",
    "walker-2",
    "inside",
    0,
    1,
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "user_id": "walker",
        "event": "inside",
        "blocked": False,
        "eject": False,
        "go_home": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-node-edge-")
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
    return live.store_node_edge(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, user_id, event, ejects, readable
            FROM live_node_edge
            ORDER BY user_id, event
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except edge_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    user_id: str = "walker",
    event: str = "inside",
) -> None:
    assert result == {
        "kind": "node_edge",
        "readable": True,
        "stored": False,
        "ejects": False,
        "event": event,
        "user_id": user_id,
    }
    assert "blocked" not in result
    assert "eject" not in result
    assert "go_home" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "session_id" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "edge-secret" not in rendered
    assert "edge-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "edge-secret" not in dumped
    assert "edge-unstored" not in dumped
    assert "blocked" not in dumped
    assert "go_home" not in dumped
    assert "not_blocked" not in dumped
    assert "eject_on_edge" not in dumped
    assert "stay_outside" not in dumped
    assert "still_blocked" not in dumped
    assert "bad_inside" not in dumped
    assert "bad_user" not in dumped
    assert "bad_event" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "session_id" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_user", user_id="")
    _refuses(conn, "bad_user", user_id=None)
    _refuses(conn, "bad_user", user_id=1)
    _refuses(conn, "bad_event", event="teleport")
    _refuses(conn, "bad_event", event="")
    _refuses(conn, "bad_event", event=None)
    _refuses(conn, "bad_event", event=1)
    _refuses(conn, "bad_event", event=" ")
    _refuses(conn, "not_blocked", event="hit_edge", blocked=False)
    _refuses(
        conn,
        "eject_on_edge",
        event="hit_edge",
        blocked=True,
        eject=True,
    )
    _refuses(conn, "stay_outside", event="outside_bounds", go_home=False)
    _refuses(
        conn,
        "still_blocked",
        event="outside_bounds",
        go_home=True,
        blocked=True,
    )
    _refuses(conn, "bad_inside", blocked=True)
    _refuses(conn, "bad_inside", go_home=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", blocked=1)
    _refuses(conn, "dishonest_claim", blocked="edge-secret")
    _refuses(conn, "dishonest_claim", blocked=None)
    _refuses(conn, "dishonest_claim", eject=0)
    _refuses(conn, "dishonest_claim", eject="edge-unstored")
    _refuses(conn, "dishonest_claim", go_home=1)
    _refuses(conn, "dishonest_claim", go_home=None)
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance=None)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "bad_user", user_id="", event="teleport")
    _refuses(conn, "bad_event", event="teleport", holds_sol=True)
    _refuses(
        conn,
        "holds_sol",
        event="hit_edge",
        blocked=False,
        holds_sol=True,
    )
    _refuses(
        conn,
        "not_blocked",
        event="hit_edge",
        blocked=False,
        eject=True,
    )
    _refuses(
        conn,
        "eject_on_edge",
        event="hit_edge",
        blocked=True,
        eject=True,
        holds_sol=False,
    )
    _refuses(
        conn,
        "stay_outside",
        event="outside_bounds",
        go_home=False,
        blocked=True,
    )
    _refuses(
        conn,
        "still_blocked",
        event="outside_bounds",
        go_home=True,
        blocked=True,
        eject=True,
    )
    _refuses(conn, "bad_inside", blocked=True, go_home=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(
        conn,
        "holds_sol",
        blocked="edge-secret",
        holds_sol=True,
    )
    _refuses(
        conn,
        "dishonest_claim",
        event="hit_edge",
        blocked="edge-secret",
    )


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_node_edge"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_node_edge)")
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
        assert "extent" not in lowered
        assert "block" not in lowered
        assert "home" not in lowered
        assert "bound" not in lowered
        assert "meter" not in lowered
        assert "sol" not in lowered
        assert "route" not in lowered
        assert "host" not in lowered
        assert "transfer" not in lowered
        assert "owner" not in lowered
        assert "required" not in lowered
    assert _rows(conn) == [INSIDE]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        blocked=False,
        eject=False,
        go_home=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_node_edge(
        conn,
        user_id="walker",
        event="inside",
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [INSIDE]
    _stays_off(before)


def test_a_hit_records_the_event_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn, event="hit_edge", blocked=True)
    _quiet(created, event="hit_edge")
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        event="hit_edge",
        blocked=True,
        go_home=False,
        eject=False,
    )
    _quiet(again, event="hit_edge")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [HIT]
    _stays_off(before)


def test_a_go_home_on_a_hit_does_not_change_the_row() -> None:
    conn = _private()
    created = _store(conn, event="hit_edge", blocked=True, go_home=False)
    _quiet(created, event="hit_edge")
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, event="hit_edge", blocked=True, go_home=True)
    _quiet(again, event="hit_edge")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [HIT]
    _stays_off(before)


def test_an_outside_claim_records_the_event() -> None:
    conn = _private()
    created = _store(conn, event="outside_bounds", go_home=True)
    _quiet(created, event="outside_bounds")
    again = _store(
        conn,
        event="outside_bounds",
        go_home=True,
        blocked=False,
        eject=False,
        holds_sol=False,
    )
    _quiet(again, event="outside_bounds")
    assert _rows(conn) == [OUTSIDE]
    _stays_off(_dump(conn))


def test_the_three_events_are_different_rows() -> None:
    conn = _private()
    inside = _store(conn)
    _quiet(inside)
    hit = _store(conn, event="hit_edge", blocked=True)
    _quiet(hit, event="hit_edge")
    outside = _store(conn, event="outside_bounds", go_home=True)
    _quiet(outside, event="outside_bounds")
    again = _store(conn, event="hit_edge", blocked=True, go_home=True)
    _quiet(again, event="hit_edge")
    assert _rows(conn) == [HIT, INSIDE, OUTSIDE]
    _stays_off(_dump(conn))


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []


def test_a_false_flag_does_not_change_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        blocked=False,
        eject=False,
        go_home=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_node_edge
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_node_edge = missing
    try:
        created = _store(conn)
    finally:
        live.check_node_edge = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_node_edge
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_node_edge = noisy
    try:
        created = _store(conn)
    finally:
        live.check_node_edge = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_node_edge_writes_nothing() -> None:
    original = live.check_node_edge
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "node_footprint"
        return result

    live.check_node_edge = other
    try:
        created = _store(conn)
    finally:
        live.check_node_edge = original
    assert created["kind"] == "node_footprint"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_node_edge
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_node_edge = missing
    try:
        created = _store(conn)
    finally:
        live.check_node_edge = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_node_edge
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_node_edge = noisy
    try:
        created = _store(conn)
    finally:
        live.check_node_edge = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_node_edge
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_node_edge = missing
    try:
        created = _store(conn)
    finally:
        live.check_node_edge = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_node_edge
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_node_edge = noisy
    try:
        created = _store(conn)
    finally:
        live.check_node_edge = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_node_edge

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_node_edge = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_node_edge = original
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


def test_a_missing_user_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["user_id"]

    _swap(conn, missing)


def test_an_empty_user_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["user_id"] = ""

    _swap(conn, empty)


def test_a_user_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("walker",), b"walker"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["user_id"] = value

        _swap(conn, noisy)


def test_a_missing_event_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["event"]

    _swap(conn, missing)


def test_an_empty_event_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["event"] = ""

    _swap(conn, empty)


def test_an_event_that_is_not_a_member_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["event"] = "teleport"

    _swap(conn, other)


def test_an_event_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("inside",), b"inside"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["event"] = value

        _swap(conn, noisy)


def test_a_missing_ejects_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["ejects"]

    _swap(conn, missing)


def test_a_true_ejects_bit_is_history_rewrite() -> None:
    conn = _private()

    def closed(result: dict[str, object]) -> None:
        result["ejects"] = True

    _swap(conn, closed)


def test_an_ejects_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["ejects"] = value

        _swap(conn, noisy)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "blocked",
        "eject",
        "go_home",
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
        result["go_home"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_node_edge (
            kind, user_id, event, ejects, readable
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, INSIDE)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    omitted = live.store_node_edge(
        conn,
        user_id="walker",
        event="inside",
    )
    _quiet(omitted)
    explicit = _store(conn, blocked=False, eject=False, go_home=False)
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [INSIDE]
    assert "edge-secret" not in before


def test_a_planted_ejects_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "node_edge",
        "walker",
        "inside",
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
        "node_edge",
        "walker",
        "inside",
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


def test_a_whitespace_user_is_another_row() -> None:
    conn = _private()
    _plant(conn, INSIDE)
    created = _store(conn, user_id=" ")
    _quiet(created, user_id=" ")
    again = _store(conn, user_id=" ", blocked=False, go_home=False)
    _quiet(again, user_id=" ")
    assert _rows(conn) == [BLANK, INSIDE]
    _stays_off(_dump(conn))


def test_a_different_user_is_another_row() -> None:
    conn = _private()
    _plant(conn, INSIDE)
    created = _store(conn, user_id="walker-2")
    _quiet(created, user_id="walker-2")
    again = _store(conn, user_id="walker-2", holds_sol=False, routes_sol=False)
    _quiet(again, user_id="walker-2")
    assert _rows(conn) == [INSIDE, OTHER]
    _stays_off(_dump(conn))


def test_a_different_event_is_another_row() -> None:
    conn = _private()
    _plant(conn, INSIDE)
    created = _store(conn, event="hit_edge", blocked=True, go_home=True)
    _quiet(created, event="hit_edge")
    again = _store(conn, event="hit_edge", blocked=True, eject=False)
    _quiet(again, event="hit_edge")
    assert _rows(conn) == [HIT, INSIDE]
    _stays_off(_dump(conn))


def test_a_returned_user_and_event_are_the_row() -> None:
    original = live.check_node_edge
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["user_id"] = "walker-2"
        result["event"] = "hit_edge"
        return result

    live.check_node_edge = marked
    try:
        seen = _store(conn)
        _quiet(seen, user_id="walker-2", event="hit_edge")
    finally:
        live.check_node_edge = original
    assert _rows(conn) == [
        (
            "node_edge",
            "walker-2",
            "hit_edge",
            0,
            1,
        )
    ]
    _stays_off(_dump(conn))


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_node_edge
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "edge-secret"
        result["note"] = "edge-unstored"
        result["blocked"] = False
        result["eject"] = False
        result["go_home"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_node_edge = leaked
    try:
        created = _store(conn)
        other = _store(conn, user_id="walker-2")
    finally:
        live.check_node_edge = original
    assert created["kind"] == "node_edge"
    assert created["user_id"] == "walker"
    assert created["event"] == "inside"
    assert created["ejects"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["user_id"] == "walker-2"
    assert other["event"] == "inside"
    assert other["stored"] is False
    assert _rows(conn) == [INSIDE, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "node_edge" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_node_edge SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_node_edge")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [INSIDE]


def test_a_block_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_node_edge(  # type: ignore[call-arg]
            conn,
            user_id="walker",
            event="inside",
            body="edge-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_event_is_type_error() -> None:
    conn = _private()
    try:
        live.store_node_edge(  # type: ignore[call-arg]
            conn,
            user_id="walker",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("event")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_node_edge(  # type: ignore[misc]
            conn,
            "walker",
            "inside",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_node_edge(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
