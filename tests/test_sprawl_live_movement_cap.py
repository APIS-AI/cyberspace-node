"""A movement cap is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_movement_cap as live  # noqa: E402
import sprawl_movement_cap as cap_check  # noqa: E402


COLUMNS = [
    "kind",
    "actor_id",
    "subject",
    "cap_kind",
    "cap_text",
    "capped",
    "readable",
]

HUMAN = (
    "movement_cap",
    "actor-1",
    "human",
    "int",
    "4",
    1,
    1,
)
AGENT = (
    "movement_cap",
    "actor-1",
    "agent",
    "int",
    "4",
    1,
    1,
)
FLOAT = (
    "movement_cap",
    "actor-1",
    "human",
    "float",
    "1.5",
    1,
    1,
)
FLOAT_FOUR = (
    "movement_cap",
    "actor-1",
    "human",
    "float",
    "4.0",
    1,
    1,
)
INFINITY = (
    "movement_cap",
    "actor-1",
    "human",
    "float",
    "inf",
    1,
    1,
)
BLANK = (
    "movement_cap",
    " ",
    "human",
    "int",
    "4",
    1,
    1,
)
OTHER = (
    "movement_cap",
    "actor-2",
    "human",
    "int",
    "4",
    1,
    1,
)
FASTER = (
    "movement_cap",
    "actor-1",
    "human",
    "int",
    "8",
    1,
    1,
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "actor_id": "actor-1",
        "subject": "human",
        "cap_mps": 4,
        "override": False,
        "explicit_rule": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-movement-cap-")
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
    return live.store_movement_cap(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, actor_id, subject, cap_kind, cap_text, capped,
                   readable
            FROM live_movement_cap
            ORDER BY actor_id, subject, cap_kind, cap_text
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except cap_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    actor_id: str = "actor-1",
    subject: str = "human",
    cap_mps: object = 4,
) -> None:
    assert result == {
        "kind": "movement_cap",
        "readable": True,
        "stored": False,
        "capped": True,
        "subject": subject,
        "actor_id": actor_id,
        "cap_mps": cap_mps,
    }
    assert "override" not in result
    assert "explicit_rule" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    assert "balance" not in result
    rendered = repr(result)
    assert "cap-secret" not in rendered
    assert "cap-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "cap-secret" not in dumped
    assert "cap-unstored" not in dumped
    assert "override" not in dumped
    assert "explicit_rule" not in dumped
    assert "silent_override" not in dumped
    assert "uncapped" not in dumped
    assert "bad_actor" not in dumped
    assert "bad_subject" not in dumped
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
    _refuses(conn, "bad_actor", actor_id="")
    _refuses(conn, "bad_actor", actor_id=None)
    _refuses(conn, "bad_actor", actor_id=1)
    _refuses(conn, "bad_subject", subject="room")
    _refuses(conn, "bad_subject", subject="")
    _refuses(conn, "bad_subject", subject=None)
    _refuses(conn, "bad_subject", subject=1)
    _refuses(conn, "uncapped", cap_mps=0)
    _refuses(conn, "uncapped", cap_mps=-2.5)
    _refuses(conn, "uncapped", cap_mps=float("-inf"))
    _refuses(conn, "uncapped", cap_mps="fast")
    _refuses(conn, "uncapped", cap_mps=None)
    _refuses(conn, "dishonest_claim", cap_mps=True)
    _refuses(conn, "dishonest_claim", cap_mps=False)
    _refuses(conn, "dishonest_claim", override=1)
    _refuses(conn, "dishonest_claim", override=None)
    _refuses(conn, "dishonest_claim", explicit_rule="cap-secret")
    _refuses(conn, "dishonest_claim", explicit_rule=1)
    _refuses(conn, "silent_override", override=True, explicit_rule=False)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", holds_sol="cap-unstored")
    _refuses(conn, "dishonest_claim", writes_balance=None)
    _refuses(conn, "dishonest_claim", routes_sol=1)
    _refuses(conn, "bad_actor", actor_id="", subject="room")
    _refuses(conn, "bad_subject", subject="room", cap_mps=0)
    _refuses(conn, "uncapped", cap_mps=0, override=True, explicit_rule=False)
    _refuses(conn, "dishonest_claim", cap_mps=True, holds_sol=True)
    _refuses(
        conn,
        "silent_override",
        override=True,
        explicit_rule=False,
        holds_sol=True,
    )
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)


def test_a_claim_records_the_cap_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_movement_cap"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_movement_cap)")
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
        assert "override" not in lowered
        assert "explicit" not in lowered
        assert "rule" not in lowered
        assert "home" not in lowered
    assert _rows(conn) == [HUMAN]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        override=False,
        explicit_rule=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_movement_cap(
        conn,
        actor_id="actor-1",
        subject="human",
        cap_mps=4,
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [HUMAN]
    _stays_off(before)


def test_an_agent_records_the_subject_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn, subject="agent")
    _quiet(created, subject="agent")
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, subject="agent", override=False, holds_sol=False)
    _quiet(again, subject="agent")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [AGENT]
    _stays_off(before)


def test_a_float_cap_stays_a_float_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn, cap_mps=1.5)
    _quiet(created, cap_mps=1.5)
    assert isinstance(created["cap_mps"], float)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, cap_mps=1.5, explicit_rule=False, routes_sol=False)
    _quiet(again, cap_mps=1.5)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [FLOAT]
    _stays_off(before)


def test_an_int_and_a_float_of_the_same_number_are_different_rows() -> None:
    conn = _private()
    whole = _store(conn, cap_mps=4)
    _quiet(whole, cap_mps=4)
    fractional = _store(conn, cap_mps=4.0)
    _quiet(fractional, cap_mps=4.0)
    assert isinstance(fractional["cap_mps"], float)
    again = _store(conn, cap_mps=4.0, override=False, writes_balance=False)
    _quiet(again, cap_mps=4.0)
    assert _rows(conn) == [FLOAT_FOUR, HUMAN]
    _stays_off(_dump(conn))


def test_an_explicit_override_does_not_change_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, override=True, explicit_rule=True)
    _quiet(again)
    assert "override" not in again
    assert "explicit_rule" not in again
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [HUMAN]
    _stays_off(before)


def test_an_explicit_rule_without_an_override_does_not_change_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, override=False, explicit_rule=True)
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [HUMAN]
    _stays_off(before)


def test_a_false_flag_does_not_change_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        override=False,
        explicit_rule=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_the_subjects_and_caps_are_different_rows() -> None:
    conn = _private()
    human = _store(conn)
    _quiet(human)
    agent = _store(conn, subject="agent")
    _quiet(agent, subject="agent")
    slow = _store(conn, cap_mps=1.5)
    _quiet(slow, cap_mps=1.5)
    same = _store(conn, cap_mps=4.0)
    _quiet(same, cap_mps=4.0)
    faster = _store(conn, cap_mps=8)
    _quiet(faster, cap_mps=8)
    again = _store(
        conn,
        subject="agent",
        override=False,
        explicit_rule=False,
        holds_sol=False,
    )
    _quiet(again, subject="agent")
    assert _rows(conn) == [AGENT, FLOAT, FLOAT_FOUR, HUMAN, FASTER]
    _stays_off(_dump(conn))


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_movement_cap
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_movement_cap = missing
    try:
        created = _store(conn)
    finally:
        live.check_movement_cap = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_movement_cap
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_movement_cap = noisy
    try:
        created = _store(conn)
    finally:
        live.check_movement_cap = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_movement_cap_writes_nothing() -> None:
    original = live.check_movement_cap
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "home_destination"
        return result

    live.check_movement_cap = other
    try:
        created = _store(conn)
    finally:
        live.check_movement_cap = original
    assert created["kind"] == "home_destination"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_movement_cap
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_movement_cap = missing
    try:
        created = _store(conn)
    finally:
        live.check_movement_cap = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_movement_cap
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_movement_cap = noisy
    try:
        created = _store(conn)
    finally:
        live.check_movement_cap = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_movement_cap
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_movement_cap = missing
    try:
        created = _store(conn)
    finally:
        live.check_movement_cap = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_movement_cap
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_movement_cap = noisy
    try:
        created = _store(conn)
    finally:
        live.check_movement_cap = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_movement_cap

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_movement_cap = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_movement_cap = original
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


def test_a_missing_actor_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["actor_id"]

    _swap(conn, missing)


def test_an_empty_actor_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["actor_id"] = ""

    _swap(conn, empty)


def test_an_actor_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("actor-1",), b"actor-1"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["actor_id"] = value

        _swap(conn, noisy)


def test_a_missing_subject_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["subject"]

    _swap(conn, missing)


def test_an_empty_subject_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["subject"] = ""

    _swap(conn, empty)


def test_a_subject_that_is_not_a_member_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["subject"] = "room"

    _swap(conn, other)


def test_a_subject_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("human",), b"human"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["subject"] = value

        _swap(conn, noisy)


def test_a_missing_cap_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["cap_mps"]

    _swap(conn, missing)


def test_a_cap_that_is_not_positive_is_history_rewrite() -> None:
    for bad in (0, -1, -1.5, 0.0, float("-inf"), float("nan")):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["cap_mps"] = value

        _swap(conn, noisy)


def test_a_cap_that_is_not_a_number_is_history_rewrite() -> None:
    for bad in (None, True, False, "4", (4,), b"4"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["cap_mps"] = value

        _swap(conn, noisy)


def test_a_missing_capped_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["capped"]

    _swap(conn, missing)


def test_a_false_capped_bit_is_history_rewrite() -> None:
    conn = _private()

    def opened(result: dict[str, object]) -> None:
        result["capped"] = False

    _swap(conn, opened)


def test_a_capped_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["capped"] = value

        _swap(conn, noisy)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "override",
        "explicit_rule",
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
        result["override"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_movement_cap (
            kind, actor_id, subject, cap_kind, cap_text, capped, readable
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, HUMAN)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    omitted = live.store_movement_cap(
        conn,
        actor_id="actor-1",
        subject="human",
        cap_mps=4,
    )
    _quiet(omitted)
    explicit = _store(
        conn,
        override=True,
        explicit_rule=True,
        holds_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [HUMAN]
    assert "cap-secret" not in before


def test_a_planted_capped_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "movement_cap",
        "actor-1",
        "human",
        "int",
        "4",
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
        "movement_cap",
        "actor-1",
        "human",
        "int",
        "4",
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


def test_a_whitespace_actor_is_another_row() -> None:
    conn = _private()
    _plant(conn, HUMAN)
    created = _store(conn, actor_id=" ")
    _quiet(created, actor_id=" ")
    again = _store(conn, actor_id=" ", holds_sol=False)
    _quiet(again, actor_id=" ")
    assert _rows(conn) == [BLANK, HUMAN]
    _stays_off(_dump(conn))


def test_a_different_actor_is_another_row() -> None:
    conn = _private()
    _plant(conn, HUMAN)
    created = _store(conn, actor_id="actor-2")
    _quiet(created, actor_id="actor-2")
    again = _store(conn, actor_id="actor-2", override=False, routes_sol=False)
    _quiet(again, actor_id="actor-2")
    assert _rows(conn) == [HUMAN, OTHER]
    _stays_off(_dump(conn))


def test_a_different_subject_is_another_row() -> None:
    conn = _private()
    _plant(conn, HUMAN)
    created = _store(conn, subject="agent")
    _quiet(created, subject="agent")
    again = _store(conn, subject="agent", explicit_rule=False, writes_balance=False)
    _quiet(again, subject="agent")
    assert _rows(conn) == [AGENT, HUMAN]
    _stays_off(_dump(conn))


def test_a_different_cap_is_another_row() -> None:
    conn = _private()
    _plant(conn, HUMAN)
    created = _store(conn, cap_mps=8)
    _quiet(created, cap_mps=8)
    again = _store(conn, cap_mps=8, override=False, holds_sol=False)
    _quiet(again, cap_mps=8)
    assert _rows(conn) == [HUMAN, FASTER]
    _stays_off(_dump(conn))


def test_a_positive_infinity_cap_is_its_own_row() -> None:
    conn = _private()
    created = _store(conn, cap_mps=float("inf"))
    _quiet(created, cap_mps=float("inf"))
    again = _store(conn, cap_mps=float("inf"), explicit_rule=True)
    _quiet(again, cap_mps=float("inf"))
    assert _rows(conn) == [INFINITY]
    _stays_off(_dump(conn))


def test_a_returned_actor_subject_and_cap_are_the_row() -> None:
    original = live.check_movement_cap
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["actor_id"] = "actor-2"
        result["subject"] = "agent"
        result["cap_mps"] = 1.5
        return result

    live.check_movement_cap = marked
    try:
        seen = _store(conn)
        _quiet(seen, actor_id="actor-2", subject="agent", cap_mps=1.5)
    finally:
        live.check_movement_cap = original
    assert _rows(conn) == [
        (
            "movement_cap",
            "actor-2",
            "agent",
            "float",
            "1.5",
            1,
            1,
        )
    ]
    _stays_off(_dump(conn))


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_movement_cap
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "cap-secret"
        result["note"] = "cap-unstored"
        result["override"] = False
        result["explicit_rule"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_movement_cap = leaked
    try:
        created = _store(conn)
        other = _store(conn, actor_id="actor-2")
    finally:
        live.check_movement_cap = original
    assert created["kind"] == "movement_cap"
    assert created["actor_id"] == "actor-1"
    assert created["subject"] == "human"
    assert created["cap_mps"] == 4
    assert created["capped"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["actor_id"] == "actor-2"
    assert other["capped"] is True
    assert other["stored"] is False
    assert _rows(conn) == [HUMAN, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "movement_cap" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_movement_cap SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_movement_cap")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [HUMAN]


def test_a_note_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_movement_cap(  # type: ignore[call-arg]
            conn,
            actor_id="actor-1",
            subject="human",
            cap_mps=4,
            body="cap-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_actor_is_type_error() -> None:
    conn = _private()
    try:
        live.store_movement_cap(  # type: ignore[call-arg]
            conn,
            subject="human",
            cap_mps=4,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("actor")
    assert _tables(conn) == []


def test_a_missing_subject_is_type_error() -> None:
    conn = _private()
    try:
        live.store_movement_cap(  # type: ignore[call-arg]
            conn,
            actor_id="actor-1",
            cap_mps=4,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("subject")
    assert _tables(conn) == []


def test_a_missing_cap_is_type_error() -> None:
    conn = _private()
    try:
        live.store_movement_cap(  # type: ignore[call-arg]
            conn,
            actor_id="actor-1",
            subject="human",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("cap")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_movement_cap(conn, "actor-1", "human", 4)  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_movement_cap(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
