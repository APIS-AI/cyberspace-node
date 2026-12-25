"""A runtime ghost claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_runtime_ghost as live  # noqa: E402
import sprawl_runtime_ghost as ghost  # noqa: E402


class _Text(str):
    pass


class _KindName(str):
    pass


class _Count(int):
    pass


class _Bit:
    def __bool__(self) -> bool:
        return True


COLUMNS = [
    "kind",
    "invalidated",
    "accepted",
    "readable",
]

INVALIDATED = (
    "runtime_ghost",
    1,
    1,
    1,
)

KEPT = (
    "runtime_ghost",
    0,
    1,
    1,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-runtime-ghost-")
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
        "same_identity": True,
        "same_room": True,
        "active_memberships": 1,
        "shared_heartbeat_required": False,
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_runtime_ghost(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, invalidated, accepted, readable
            FROM live_runtime_ghost
            ORDER BY invalidated
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except ghost.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(result: dict[str, object], invalidated: bool = True) -> None:
    assert result == {
        "accepted": True,
        "invalidated": invalidated,
        "active": 1,
    }
    assert type(result["invalidated"]) is bool
    assert type(result["accepted"]) is bool
    assert type(result["active"]) is int
    assert result["accepted"] is True
    assert result["invalidated"] is invalidated
    assert result["active"] == 1
    assert "stored" not in result
    assert "kind" not in result
    assert "readable" not in result
    assert "same_identity" not in result
    assert "same_room" not in result
    assert "shared_heartbeat_required" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "internal_economy" not in result
    assert "plugin_object_semantics" not in result
    assert "fee" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "ghost-secret" not in rendered
    assert "ghost-unstored" not in rendered
    assert "ghost-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "ghost-secret" not in dumped
    assert "ghost-unstored" not in dumped
    assert "ghost-subclass-print" not in dumped
    assert "dishonest_claim" not in dumped
    assert "bad_count" not in dumped
    assert "heartbeat_not_required" not in dumped
    assert "membership_not_unique" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "fee" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "active" not in dumped
    assert "same_identity" not in dumped
    assert "same_room" not in dumped
    assert "shared_heartbeat_required" not in dumped
    assert "stored" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(
        conn,
        "dishonest_claim",
        same_identity=1,
        active_memberships=True,
        shared_heartbeat_required=True,
    )
    _refuses(conn, "dishonest_claim", same_identity=None)
    _refuses(conn, "dishonest_claim", same_identity="true")
    _refuses(conn, "dishonest_claim", same_identity=_Text("true"))
    _refuses(conn, "dishonest_claim", same_identity=b"true")
    _refuses(
        conn,
        "dishonest_claim",
        same_identity=True,
        same_room=0,
        active_memberships=True,
        shared_heartbeat_required=True,
    )
    _refuses(conn, "dishonest_claim", same_room=None)
    _refuses(conn, "dishonest_claim", same_room="true")
    _refuses(
        conn,
        "dishonest_claim",
        shared_heartbeat_required=1,
        active_memberships=True,
    )
    _refuses(conn, "dishonest_claim", shared_heartbeat_required=None)
    _refuses(conn, "dishonest_claim", shared_heartbeat_required="false")
    _refuses(
        conn,
        "bad_count",
        active_memberships=True,
        shared_heartbeat_required=True,
    )
    _refuses(conn, "bad_count", active_memberships=1.5)
    _refuses(conn, "bad_count", active_memberships=_Count(1))
    _refuses(conn, "bad_count", active_memberships="1")
    _refuses(conn, "bad_count", active_memberships=None)
    _refuses(
        conn,
        "heartbeat_not_required",
        active_memberships=2,
        shared_heartbeat_required=True,
    )
    _refuses(
        conn,
        "heartbeat_not_required",
        active_memberships=0,
        shared_heartbeat_required=True,
    )
    _refuses(conn, "membership_not_unique", active_memberships=0)
    _refuses(conn, "membership_not_unique", active_memberships=2)
    _refuses(conn, "membership_not_unique", active_memberships=-1)
    _refuses(
        conn,
        "membership_not_unique",
        same_identity=False,
        same_room=False,
        active_memberships=3,
    )


def test_a_claim_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _rows(conn) == [INVALIDATED]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [INVALIDATED]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_runtime_ghost)")
    ]
    assert columns == COLUMNS
    _stays_off(before)
    assert _tables(conn) == ["live_runtime_ghost"]


def test_the_two_bits_are_two_rows() -> None:
    conn = _private()
    kept = _store(conn, same_identity=False, same_room=True)
    _claim(kept, False)
    dropped = _store(conn)
    _claim(dropped, True)
    assert _rows(conn) == [KEPT, INVALIDATED]
    before = _dump(conn)
    changes = conn.total_changes
    again_kept = _store(conn, same_identity=True, same_room=False)
    again_dropped = _store(conn, same_identity=True, same_room=True)
    _claim(again_kept, False)
    _claim(again_dropped, True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [KEPT, INVALIDATED]


def test_each_kept_pair_is_the_same_row() -> None:
    conn = _private()
    pairs = (
        (True, False),
        (False, True),
        (False, False),
    )
    first = True
    for same_identity, same_room in pairs:
        stored = _store(
            conn,
            same_identity=same_identity,
            same_room=same_room,
        )
        _claim(stored, False)
        assert _rows(conn) == [KEPT]
        if not first:
            assert conn.total_changes == 1
        first = False
    assert _rows(conn) == [KEPT]


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []


def test_a_refusal_after_a_row_leaves_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    before = _dump(conn)
    changes = conn.total_changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [INVALIDATED]


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_runtime_ghost
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_runtime_ghost = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_ghost = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_runtime_ghost_writes_nothing() -> None:
    original = live.check_runtime_ghost
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "runtime_login"
        return result

    live.check_runtime_ghost = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_ghost = original
    assert created["kind"] == "runtime_login"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(conn) == [INVALIDATED]


def test_a_plain_kind_on_the_result_is_the_same_row() -> None:
    original = live.check_runtime_ghost
    conn = _private()

    def named(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "runtime_ghost"
        return result

    live.check_runtime_ghost = named
    try:
        created = _store(conn)
        again = _store(conn)
    finally:
        live.check_runtime_ghost = original
    assert created["kind"] == "runtime_ghost"
    assert created["invalidated"] is True
    assert again["invalidated"] is True
    assert _rows(conn) == [INVALIDATED]


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_runtime_ghost

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_runtime_ghost = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_runtime_ghost = original
    assert _tables(conn) == []


def test_a_kind_subclass_of_runtime_ghost_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _KindName("runtime_ghost")

    _swap(conn, named)


def test_a_kind_subclass_of_another_word_writes_nothing() -> None:
    original = live.check_runtime_ghost
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("runtime_login")
        return result

    live.check_runtime_ghost = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_ghost = original
    assert created["kind"] == "runtime_login"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_stored_bit_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    assert "stored" not in created
    assert _rows(conn) == [INVALIDATED]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_runtime_ghost)")
    ]
    assert "stored" not in columns
    assert "active" not in columns


def test_a_stored_bit_that_is_false_still_records_the_row() -> None:
    original = live.check_runtime_ghost
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = False
        return result

    live.check_runtime_ghost = marked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_ghost = original
    assert created["stored"] is False
    assert created["invalidated"] is True
    assert _rows(conn) == [INVALIDATED]


def test_a_missing_active_still_records_the_row() -> None:
    original = live.check_runtime_ghost
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("active", None)
        return result

    live.check_runtime_ghost = missing
    try:
        created = _store(conn)
        again = _store(conn)
    finally:
        live.check_runtime_ghost = original
    assert "active" not in created
    assert created["invalidated"] is True
    assert again["invalidated"] is True
    assert _rows(conn) == [INVALIDATED]


def test_an_active_of_one_stays_off_the_row() -> None:
    conn = _private()
    created = _store(conn)
    assert created["active"] == 1
    assert type(created["active"]) is int
    assert _rows(conn) == [INVALIDATED]
    dumped = _dump(conn)
    assert "active" not in dumped


def test_an_active_that_is_not_an_int_writes_nothing() -> None:
    original = live.check_runtime_ghost
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["active"] = True
        return result

    live.check_runtime_ghost = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_ghost = original
    assert created["active"] is True
    assert _tables(conn) == []


def test_an_active_subclass_writes_nothing() -> None:
    original = live.check_runtime_ghost
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["active"] = _Count(1)
        return result

    live.check_runtime_ghost = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_ghost = original
    assert created["active"] == 1
    assert type(created["active"]) is not int
    assert _tables(conn) == []


def test_an_active_string_writes_nothing() -> None:
    original = live.check_runtime_ghost
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["active"] = _Text("ghost-subclass-print")
        return result

    live.check_runtime_ghost = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_ghost = original
    assert created["active"] == "ghost-subclass-print"
    assert _tables(conn) == []
    assert "ghost-subclass-print" not in _dump(conn)


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_runtime_ghost
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_runtime_ghost = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_ghost = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_runtime_ghost
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_runtime_ghost = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_ghost = original
    assert created["stored"] == 0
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


def test_an_active_other_than_one_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["active"] = 0

    _swap(conn, other)


def test_an_active_of_two_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["active"] = 2

    _swap(conn, other)


def test_a_missing_invalidated_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("invalidated", None)

    _swap(conn, missing)


def test_an_invalidated_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["invalidated"] = 1

    _swap(conn, noisy)


def test_an_invalidated_zero_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["invalidated"] = 0

    _swap(conn, noisy)


def test_an_invalidated_stand_in_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["invalidated"] = _Bit()

    _swap(conn, noisy)


def test_a_missing_accepted_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("accepted")

    _swap(conn, missing)


def test_an_accepted_bit_that_is_false_is_history_rewrite() -> None:
    conn = _private()

    def denied(result: dict[str, object]) -> None:
        result["accepted"] = False

    _swap(conn, denied)


def test_an_accepted_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["accepted"] = 1

    _swap(conn, noisy)


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["balance"] = "ghost-secret"

    _swap(conn, named)


def test_a_sol_hold_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["holds_sol"] = True

    _swap(conn, named)


def test_a_written_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["writes_balance"] = True

    _swap(conn, named)


def test_a_routed_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["routes_sol"] = True

    _swap(conn, named)


def test_an_internal_economy_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["internal_economy"] = True

    _swap(conn, named)


def test_plugin_object_semantics_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["plugin_object_semantics"] = True

    _swap(conn, named)


def test_a_fee_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["fee"] = True

    _swap(conn, named)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["holds_sol"] = 0

    _swap(conn, noisy)


def test_a_closed_flag_subclass_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["balance"] = _Text("ghost-subclass-print")

    _swap(conn, named)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_runtime_ghost
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        for name in (
            "balance",
            "holds_sol",
            "writes_balance",
            "routes_sol",
            "internal_economy",
            "plugin_object_semantics",
            "fee",
        ):
            result[name] = False
        return result

    live.check_runtime_ghost = marked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_ghost = original
    assert created["holds_sol"] is False
    assert created["balance"] is False
    assert created["fee"] is False
    assert created["invalidated"] is True
    assert created["active"] == 1
    assert _rows(conn) == [INVALIDATED]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "balance" not in dumped
    assert "fee" not in dumped
    assert "active" not in dumped


def test_identity_and_room_on_the_result_stay_off_the_row() -> None:
    original = live.check_runtime_ghost
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["same_identity"] = True
        result["same_room"] = False
        result["shared_heartbeat_required"] = False
        result["secret"] = "ghost-secret"
        result["note"] = "ghost-unstored"
        return result

    live.check_runtime_ghost = leaked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_ghost = original
    assert created["invalidated"] is True
    assert created["same_identity"] is True
    assert created["active"] == 1
    assert _rows(conn) == [INVALIDATED]
    dumped = _dump(conn)
    assert "ghost-secret" not in dumped
    assert "ghost-unstored" not in dumped
    assert "same_identity" not in dumped
    assert "same_room" not in dumped
    assert "shared_heartbeat_required" not in dumped
    assert "runtime_ghost" in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_runtime_ghost (
            kind, invalidated, accepted, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_bit_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, INVALIDATED)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again, True)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def _planted_differs(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    _plant(conn, row)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [row]


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("runtime_ghost", 1, 0, 1))


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("runtime_ghost", 1, 1, 0))


def test_a_rewritten_result_after_a_row_leaves_the_row() -> None:
    original = live.check_runtime_ghost
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes

    def denied(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepted"] = False
        result["holds_sol"] = "ghost-secret"
        return result

    live.check_runtime_ghost = denied
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_runtime_ghost = original
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [INVALIDATED]
    _stays_off(before)


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_runtime_ghost SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_runtime_ghost")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [INVALIDATED]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_runtime_ghost(  # type: ignore[call-arg]
            conn,
            **_fields(body="ghost-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_runtime_ghost(  # type: ignore[call-arg]
            conn,
            **_fields(holds_sol=True),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("holds_sol")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_runtime_ghost(  # type: ignore[misc]
            conn,
            True,
            True,
            1,
            False,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_runtime_ghost(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
