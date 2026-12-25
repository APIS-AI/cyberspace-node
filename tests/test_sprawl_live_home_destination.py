"""A home destination is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_home_destination as destination_check  # noqa: E402
import sprawl_live_home_destination as live  # noqa: E402


COLUMNS = [
    "kind",
    "user_id",
    "destination_id",
    "trigger",
    "admin_only",
    "readable",
]

ANYTIME = (
    "home_destination",
    "user-1",
    "dest-home",
    "anytime",
    0,
    1,
)
KICKED = (
    "home_destination",
    "user-1",
    "dest-home",
    "kicked",
    0,
    1,
)
BANNED = (
    "home_destination",
    "user-1",
    "dest-home",
    "banned",
    0,
    1,
)
EJECTED = (
    "home_destination",
    "user-1",
    "dest-home",
    "ejected",
    0,
    1,
)
NODE_FAILURE = (
    "home_destination",
    "user-1",
    "dest-home",
    "node_failure",
    0,
    1,
)
OUT_OF_BOUNDS = (
    "home_destination",
    "user-1",
    "dest-home",
    "out_of_bounds",
    0,
    1,
)
OUTSIDE = (
    "home_destination",
    "user-1",
    "dest-home",
    "outside_room",
    0,
    1,
)
BLANK_USER = (
    "home_destination",
    " ",
    "dest-home",
    "anytime",
    0,
    1,
)
BLANK_DESTINATION = (
    "home_destination",
    "user-1",
    " ",
    "anytime",
    0,
    1,
)
OTHER = (
    "home_destination",
    "user-2",
    "dest-home",
    "anytime",
    0,
    1,
)
OTHER_DESTINATION = (
    "home_destination",
    "user-1",
    "dest-2",
    "anytime",
    0,
    1,
)

_FORCED = (
    "kicked",
    "banned",
    "ejected",
    "node_failure",
    "out_of_bounds",
)

_FORCED_ROWS = (
    BANNED,
    EJECTED,
    KICKED,
    NODE_FAILURE,
    OUT_OF_BOUNDS,
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "user_id": "user-1",
        "destination_id": "dest-home",
        "trigger": "anytime",
        "allowed": True,
        "go_home": True,
        "admin_only": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-home-destination-")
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
    return live.store_home_destination(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, user_id, destination_id, trigger, admin_only,
                   readable
            FROM live_home_destination
            ORDER BY user_id, destination_id, trigger
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except destination_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    user_id: str = "user-1",
    destination_id: str = "dest-home",
    trigger: str = "anytime",
) -> None:
    assert result == {
        "kind": "home_destination",
        "readable": True,
        "stored": False,
        "admin_only": False,
        "trigger": trigger,
        "user_id": user_id,
        "destination_id": destination_id,
    }
    assert "allowed" not in result
    assert "go_home" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "home-secret" not in rendered
    assert "home-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "home-secret" not in dumped
    assert "home-unstored" not in dumped
    assert "allowed" not in dumped
    assert "go_home" not in dumped
    assert "forbidden_home" not in dumped
    assert "not_home" not in dumped
    assert "stay_outside" not in dumped
    assert "outside_room_eject" not in dumped
    assert "bad_user" not in dumped
    assert "bad_destination" not in dumped
    assert "bad_trigger" not in dumped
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
    _refuses(conn, "bad_user", user_id="")
    _refuses(conn, "bad_user", user_id=None)
    _refuses(conn, "bad_user", user_id=1)
    _refuses(conn, "bad_destination", destination_id="")
    _refuses(conn, "bad_destination", destination_id=None)
    _refuses(conn, "bad_destination", destination_id=1)
    _refuses(conn, "forbidden_home", allowed=False)
    _refuses(conn, "bad_trigger", trigger="eject")
    _refuses(conn, "bad_trigger", trigger="")
    _refuses(conn, "bad_trigger", trigger=None)
    _refuses(conn, "bad_trigger", trigger=1)
    _refuses(conn, "bad_trigger", trigger=" ")
    _refuses(conn, "bad_trigger", trigger="anytime ")
    _refuses(conn, "admin_only", admin_only=True)
    _refuses(conn, "not_home", go_home=False)
    _refuses(conn, "outside_room_eject", trigger="outside_room", go_home=True)
    _refuses(
        conn,
        "admin_only",
        trigger="outside_room",
        go_home=False,
        admin_only=True,
    )
    for trigger in _FORCED:
        _refuses(conn, "stay_outside", trigger=trigger, go_home=False)
        _refuses(conn, "admin_only", trigger=trigger, admin_only=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", allowed=1)
    _refuses(conn, "dishonest_claim", allowed=None)
    _refuses(conn, "dishonest_claim", go_home="home-secret")
    _refuses(conn, "dishonest_claim", go_home=1)
    _refuses(conn, "dishonest_claim", go_home=None)
    _refuses(conn, "dishonest_claim", admin_only="home-unstored")
    _refuses(conn, "dishonest_claim", admin_only=1)
    _refuses(conn, "dishonest_claim", admin_only=None)
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance=None)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "bad_user", user_id="", destination_id="")
    _refuses(conn, "bad_destination", destination_id="", allowed=False)
    _refuses(conn, "forbidden_home", allowed=False, trigger="eject")
    _refuses(conn, "bad_trigger", trigger="eject", admin_only=True)
    _refuses(conn, "admin_only", admin_only=True, go_home=False)
    _refuses(conn, "not_home", go_home=False, holds_sol=True)
    _refuses(
        conn,
        "outside_room_eject",
        trigger="outside_room",
        go_home=True,
        admin_only=True,
    )
    _refuses(
        conn,
        "stay_outside",
        trigger="kicked",
        go_home=False,
        admin_only=True,
    )
    _refuses(conn, "dishonest_claim", allowed="home-secret", holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_home_destination"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_home_destination)")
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
        assert "presence" not in lowered
        assert "pending" not in lowered
        assert "sol" not in lowered
        assert "route" not in lowered
        assert "host" not in lowered
        assert "transfer" not in lowered
        assert "owner" not in lowered
        assert "home" not in lowered
        assert "allowed" not in lowered
        assert "eject" not in lowered
    assert _rows(conn) == [ANYTIME]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        allowed=True,
        go_home=True,
        admin_only=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_home_destination(
        conn,
        user_id="user-1",
        destination_id="dest-home",
        trigger="anytime",
        allowed=True,
        go_home=True,
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ANYTIME]
    _stays_off(before)


def test_a_forced_claim_records_the_trigger_and_a_repeat_does_not_write() -> None:
    conn = _private()
    for trigger in _FORCED:
        created = _store(conn, trigger=trigger, go_home=True)
        _quiet(created, trigger=trigger)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        trigger="kicked",
        go_home=True,
        admin_only=False,
        holds_sol=False,
    )
    _quiet(again, trigger="kicked")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == list(_FORCED_ROWS)
    _stays_off(before)


def test_an_outside_room_claim_records_the_trigger_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn, trigger="outside_room", go_home=False)
    _quiet(created, trigger="outside_room")
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        trigger="outside_room",
        go_home=False,
        admin_only=False,
        routes_sol=False,
    )
    _quiet(again, trigger="outside_room")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [OUTSIDE]
    _stays_off(before)


def test_going_home_does_not_change_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, allowed=True, go_home=True, admin_only=False)
    _quiet(again)
    assert "go_home" not in again
    assert "allowed" not in again
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ANYTIME]
    _stays_off(before)


def test_the_triggers_are_different_rows() -> None:
    conn = _private()
    anytime = _store(conn)
    _quiet(anytime)
    outside = _store(conn, trigger="outside_room", go_home=False)
    _quiet(outside, trigger="outside_room")
    for trigger in _FORCED:
        created = _store(conn, trigger=trigger, go_home=True)
        _quiet(created, trigger=trigger)
    again = _store(
        conn,
        trigger="outside_room",
        go_home=False,
        admin_only=False,
        holds_sol=False,
    )
    _quiet(again, trigger="outside_room")
    assert _rows(conn) == [
        ANYTIME,
        BANNED,
        EJECTED,
        KICKED,
        NODE_FAILURE,
        OUT_OF_BOUNDS,
        OUTSIDE,
    ]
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
        admin_only=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_home_destination
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_home_destination = missing
    try:
        created = _store(conn)
    finally:
        live.check_home_destination = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_home_destination
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_home_destination = noisy
    try:
        created = _store(conn)
    finally:
        live.check_home_destination = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_home_destination_writes_nothing() -> None:
    original = live.check_home_destination
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "avatar_collision"
        return result

    live.check_home_destination = other
    try:
        created = _store(conn)
    finally:
        live.check_home_destination = original
    assert created["kind"] == "avatar_collision"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_home_destination
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_home_destination = missing
    try:
        created = _store(conn)
    finally:
        live.check_home_destination = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_home_destination
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_home_destination = noisy
    try:
        created = _store(conn)
    finally:
        live.check_home_destination = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_home_destination
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_home_destination = missing
    try:
        created = _store(conn)
    finally:
        live.check_home_destination = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_home_destination
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_home_destination = noisy
    try:
        created = _store(conn)
    finally:
        live.check_home_destination = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_home_destination

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_home_destination = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_home_destination = original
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
    for bad in (None, 1, True, ("user-1",), b"user-1"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["user_id"] = value

        _swap(conn, noisy)


def test_a_missing_destination_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["destination_id"]

    _swap(conn, missing)


def test_an_empty_destination_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["destination_id"] = ""

    _swap(conn, empty)


def test_a_destination_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("dest-home",), b"dest-home"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["destination_id"] = value

        _swap(conn, noisy)


def test_a_missing_trigger_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["trigger"]

    _swap(conn, missing)


def test_an_empty_trigger_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["trigger"] = ""

    _swap(conn, empty)


def test_a_trigger_that_is_not_a_member_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["trigger"] = "eject"

    _swap(conn, other)


def test_a_trigger_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("anytime",), b"anytime"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["trigger"] = value

        _swap(conn, noisy)


def test_a_missing_admin_only_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["admin_only"]

    _swap(conn, missing)


def test_a_true_admin_only_bit_is_history_rewrite() -> None:
    conn = _private()

    def opened(result: dict[str, object]) -> None:
        result["admin_only"] = True

    _swap(conn, opened)


def test_an_admin_only_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["admin_only"] = value

        _swap(conn, noisy)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "allowed",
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
        INSERT INTO live_home_destination (
            kind, user_id, destination_id, trigger, admin_only, readable
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, ANYTIME)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    omitted = live.store_home_destination(
        conn,
        user_id="user-1",
        destination_id="dest-home",
        trigger="anytime",
        allowed=True,
        go_home=True,
    )
    _quiet(omitted)
    explicit = _store(
        conn,
        allowed=True,
        go_home=True,
        admin_only=False,
        holds_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ANYTIME]
    assert "home-secret" not in before


def test_a_planted_admin_only_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "home_destination",
        "user-1",
        "dest-home",
        "anytime",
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
        "home_destination",
        "user-1",
        "dest-home",
        "anytime",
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
    _plant(conn, ANYTIME)
    created = _store(conn, user_id=" ")
    _quiet(created, user_id=" ")
    again = _store(conn, user_id=" ", holds_sol=False)
    _quiet(again, user_id=" ")
    assert _rows(conn) == [BLANK_USER, ANYTIME]
    _stays_off(_dump(conn))


def test_a_whitespace_destination_is_another_row() -> None:
    conn = _private()
    _plant(conn, ANYTIME)
    created = _store(conn, destination_id=" ")
    _quiet(created, destination_id=" ")
    again = _store(conn, destination_id=" ", routes_sol=False)
    _quiet(again, destination_id=" ")
    assert _rows(conn) == [BLANK_DESTINATION, ANYTIME]
    _stays_off(_dump(conn))


def test_a_different_user_is_another_row() -> None:
    conn = _private()
    _plant(conn, ANYTIME)
    created = _store(conn, user_id="user-2")
    _quiet(created, user_id="user-2")
    again = _store(conn, user_id="user-2", go_home=True, admin_only=False)
    _quiet(again, user_id="user-2")
    assert _rows(conn) == [ANYTIME, OTHER]
    _stays_off(_dump(conn))


def test_a_different_destination_is_another_row() -> None:
    conn = _private()
    _plant(conn, ANYTIME)
    created = _store(conn, destination_id="dest-2")
    _quiet(created, destination_id="dest-2")
    again = _store(conn, destination_id="dest-2", allowed=True, writes_balance=False)
    _quiet(again, destination_id="dest-2")
    assert _rows(conn) == [OTHER_DESTINATION, ANYTIME]
    _stays_off(_dump(conn))


def test_a_different_trigger_is_another_row() -> None:
    conn = _private()
    _plant(conn, ANYTIME)
    created = _store(conn, trigger="outside_room", go_home=False)
    _quiet(created, trigger="outside_room")
    again = _store(
        conn,
        trigger="outside_room",
        go_home=False,
        admin_only=False,
        holds_sol=False,
    )
    _quiet(again, trigger="outside_room")
    assert _rows(conn) == [ANYTIME, OUTSIDE]
    _stays_off(_dump(conn))


def test_a_returned_user_destination_and_trigger_are_the_row() -> None:
    original = live.check_home_destination
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["user_id"] = "user-2"
        result["destination_id"] = "dest-2"
        result["trigger"] = "kicked"
        return result

    live.check_home_destination = marked
    try:
        seen = _store(conn)
        _quiet(
            seen,
            user_id="user-2",
            destination_id="dest-2",
            trigger="kicked",
        )
    finally:
        live.check_home_destination = original
    assert _rows(conn) == [
        (
            "home_destination",
            "user-2",
            "dest-2",
            "kicked",
            0,
            1,
        )
    ]
    _stays_off(_dump(conn))


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_home_destination
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "home-secret"
        result["note"] = "home-unstored"
        result["allowed"] = False
        result["go_home"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_home_destination = leaked
    try:
        created = _store(conn)
        other = _store(conn, user_id="user-2")
    finally:
        live.check_home_destination = original
    assert created["kind"] == "home_destination"
    assert created["user_id"] == "user-1"
    assert created["destination_id"] == "dest-home"
    assert created["trigger"] == "anytime"
    assert created["admin_only"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["user_id"] == "user-2"
    assert other["admin_only"] is False
    assert other["stored"] is False
    assert _rows(conn) == [ANYTIME, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "home_destination" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_home_destination SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_home_destination")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ANYTIME]


def test_a_note_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_home_destination(  # type: ignore[call-arg]
            conn,
            user_id="user-1",
            destination_id="dest-home",
            trigger="anytime",
            allowed=True,
            go_home=True,
            body="home-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_an_omitted_allowed_writes_nothing() -> None:
    conn = _private()
    try:
        live.store_home_destination(
            conn,
            user_id="user-1",
            destination_id="dest-home",
            trigger="anytime",
            go_home=True,
        )
    except destination_check.ObservationError as exc:
        assert exc.code == "forbidden_home"
    else:
        raise AssertionError("allowed")
    assert _tables(conn) == []


def test_an_omitted_go_home_on_anytime_writes_nothing() -> None:
    conn = _private()
    try:
        live.store_home_destination(
            conn,
            user_id="user-1",
            destination_id="dest-home",
            trigger="anytime",
            allowed=True,
        )
    except destination_check.ObservationError as exc:
        assert exc.code == "not_home"
    else:
        raise AssertionError("go_home")
    assert _tables(conn) == []


def test_a_missing_trigger_is_type_error() -> None:
    conn = _private()
    try:
        live.store_home_destination(  # type: ignore[call-arg]
            conn,
            user_id="user-1",
            destination_id="dest-home",
            allowed=True,
            go_home=True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("trigger")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_home_destination(  # type: ignore[misc]
            conn,
            "user-1",
            "dest-home",
            "anytime",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_home_destination(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
