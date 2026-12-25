"""An inbox-collect claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_inbox_collect as collect_check  # noqa: E402
import sprawl_live_inbox_collect as live  # noqa: E402


COLUMNS = [
    "kind",
    "taken",
    "pending_remaining",
    "pending_matching_remaining",
    "readable",
]

ROW = ("inbox_collect", 3, 7, 7, 1)

_INPUT = {
    "limit": 3,
    "pending": 10,
    "room_id": None,
    "event_kinds": None,
    "node_owns_backlog": False,
    "force_full_read": False,
    "high_volume_invalid": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
    "includes_private_key": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-inbox-collect-")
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
    fields = dict(_INPUT)
    fields.update(overrides)
    return live.store_inbox_collect(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT
                kind,
                taken,
                pending_remaining,
                pending_matching_remaining,
                readable
            FROM live_inbox_collect
            ORDER BY taken, pending_remaining
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except collect_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    taken: int = 3,
    remaining: int = 7,
) -> None:
    assert result == {
        "kind": "inbox_collect",
        "readable": True,
        "stored": False,
        "taken": taken,
        "pending_remaining": remaining,
        "pending_matching_remaining": remaining,
    }
    assert "limit" not in result
    assert "pending" not in result
    assert "room_id" not in result
    assert "event_kinds" not in result
    assert "node_owns_backlog" not in result
    assert "force_full_read" not in result
    assert "high_volume_invalid" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "includes_private_key" not in result
    rendered = repr(result)
    assert "inbox-collect-secret" not in rendered
    assert "room-inbox-unstored" not in rendered
    assert "inbox-collect-kind" not in rendered


def _stays_off(dumped: str) -> None:
    assert "inbox-collect-secret" not in dumped
    assert "room-inbox-unstored" not in dumped
    assert "inbox-collect-kind" not in dumped
    assert "node_owns_backlog" not in dumped
    assert "force_full_read" not in dumped
    assert "high_volume_invalid" not in dumped
    assert "event_kinds" not in dumped
    assert "includes_private_key" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "live_client_storage" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_limit", limit=0)
    _refuses(conn, "bad_limit", limit=-1)
    _refuses(conn, "bad_limit", limit=True)
    _refuses(conn, "bad_limit", limit=False)
    _refuses(conn, "bad_limit", limit=1.5)
    _refuses(conn, "bad_limit", limit="2")
    _refuses(conn, "bad_pending", pending=-1)
    _refuses(conn, "bad_pending", pending=True)
    _refuses(conn, "bad_pending", pending=False)
    _refuses(conn, "bad_pending", pending=None)
    _refuses(conn, "bad_pending", pending=1.0)
    _refuses(conn, "bad_filter", room_id="")
    _refuses(conn, "bad_filter", event_kinds="")
    _refuses(conn, "bad_filter", room_id=())
    _refuses(conn, "bad_filter", event_kinds=())
    _refuses(conn, "bad_filter", room_id=["room-inbox-unstored"])
    _refuses(conn, "bad_filter", event_kinds=["inbox-collect-kind"])
    _refuses(conn, "bad_filter", room_id=("room-inbox-unstored", ""))
    _refuses(conn, "bad_filter", event_kinds=("inbox-collect-kind", None))
    _refuses(conn, "bad_filter", room_id=1)
    _refuses(conn, "bad_filter", event_kinds=1)
    _refuses(conn, "node_backlog", node_owns_backlog=True)
    _refuses(conn, "force_full_read", limit=None, force_full_read=True)
    _refuses(conn, "high_volume_invalid", high_volume_invalid=True)
    _refuses(
        conn,
        "dishonest_claim",
        high_volume_invalid="inbox-collect-secret",
    )
    _refuses(conn, "dishonest_claim", node_owns_backlog=None)
    _refuses(conn, "dishonest_claim", force_full_read=0)
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance=None)
    _refuses(conn, "dishonest_claim", routes_sol="yes")
    _refuses(conn, "dishonest_claim", includes_private_key=0)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "private_key", includes_private_key=True)


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_inbox_collect"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_inbox_collect)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "limit" not in lowered
        assert "room" not in lowered
        assert "event" not in lowered
        assert "backlog" not in lowered
        assert "filter" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert "sol" not in lowered
        assert "private" not in lowered
        assert "key" not in lowered
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    filtered = _store(
        conn,
        room_id="room-inbox-unstored",
        event_kinds=("inbox-collect-kind", "presence"),
    )
    _quiet(filtered)
    explicit = _store(
        conn,
        node_owns_backlog=False,
        force_full_read=False,
        high_volume_invalid=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    covered = _store(conn, limit=10, pending=3)
    _quiet(covered, 3, 0)
    same_cover = _store(conn, limit=3, pending=3)
    _quiet(same_cover, 3, 0)
    drained = _store(conn, limit=None, pending=3)
    _quiet(drained, 3, 0)
    full = _store(conn, limit=None, pending=10)
    _quiet(full, 10, 0)
    empty = _store(conn, limit=5, pending=0)
    _quiet(empty, 0, 0)
    empty_drain = _store(conn, limit=None, pending=0)
    _quiet(empty_drain, 0, 0)
    _refuse_all(conn)
    assert _rows(conn) == [
        ("inbox_collect", 0, 0, 0, 1),
        ("inbox_collect", 3, 0, 0, 1),
        ROW,
        ("inbox_collect", 10, 0, 0, 1),
    ]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_inbox_collect" in dumped
    assert "inbox_collect" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_limit", limit=0)
    _refuses(conn, "bad_pending", pending=-1)
    _refuses(conn, "bad_filter", room_id="")
    _refuses(conn, "node_backlog", node_owns_backlog=True)
    _refuses(conn, "force_full_read", limit=None, force_full_read=True)
    _refuses(conn, "high_volume_invalid", high_volume_invalid=True)
    _refuses(
        conn,
        "dishonest_claim",
        node_owns_backlog="inbox-collect-secret",
    )
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "private_key", includes_private_key=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_inbox_collect"
    ).fetchone()[0]
    assert count == 0
    assert "inbox-collect-secret" not in before
    assert "room-inbox-unstored" not in before


def test_a_result_that_is_not_an_inbox_collect_writes_nothing() -> None:
    original = live.check_inbox_collect
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "collect"
        return result

    live.check_inbox_collect = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_inbox_collect = original
    assert created["kind"] == "collect"
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_inbox_collect
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_inbox_collect = missing
    try:
        created = _store(conn)
    finally:
        live.check_inbox_collect = original
    assert "kind" not in created
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_inbox_collect

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_inbox_collect = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_inbox_collect = original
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


def test_a_missing_taken_count_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["taken"]

    _swap(conn, missing)


def test_a_taken_count_that_is_not_an_int_is_history_rewrite() -> None:
    for bad in ("3", None, 1.5):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["taken"] = value

        _swap(conn, noisy)


def test_a_bool_taken_count_is_history_rewrite() -> None:
    for bad in (True, False):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["taken"] = value

        _swap(conn, noisy)


def test_a_negative_taken_count_is_history_rewrite() -> None:
    conn = _private()

    def negative(result: dict[str, object]) -> None:
        result["taken"] = -1

    _swap(conn, negative)


def test_a_missing_remaining_count_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["pending_remaining"]

    _swap(conn, missing)


def test_a_remaining_count_that_is_not_an_int_is_history_rewrite() -> None:
    for bad in ("7", None, 1.5):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["pending_remaining"] = value

        _swap(conn, noisy)


def test_a_bool_remaining_count_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["pending_remaining"] = True

    _swap(conn, noisy)


def test_a_negative_remaining_count_is_history_rewrite() -> None:
    conn = _private()

    def negative(result: dict[str, object]) -> None:
        result["pending_remaining"] = -1
        result["pending_matching_remaining"] = -1

    _swap(conn, negative)


def test_a_missing_matching_count_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["pending_matching_remaining"]

    _swap(conn, missing)


def test_a_matching_count_that_differs_is_history_rewrite() -> None:
    conn = _private()

    def differs(result: dict[str, object]) -> None:
        result["pending_matching_remaining"] = 0

    _swap(conn, differs)


def test_a_matching_count_that_is_not_an_int_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["pending_matching_remaining"] = "7"

    _swap(conn, noisy)


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_inbox_collect
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_inbox_collect = noisy
    try:
        created = _store(conn)
    finally:
        live.check_inbox_collect = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_inbox_collect
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_inbox_collect = noisy
    try:
        created = _store(conn)
    finally:
        live.check_inbox_collect = original
    assert created["readable"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["holds_sol"] = True

    _swap(conn, funded)


def test_a_written_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def written(result: dict[str, object]) -> None:
        result["writes_balance"] = True

    _swap(conn, written)


def test_a_routed_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def routed(result: dict[str, object]) -> None:
        result["routes_sol"] = True

    _swap(conn, routed)


def test_a_named_fact_on_the_result_is_history_rewrite() -> None:
    leaked = (
        ("limit", 3),
        ("pending", 10),
        ("room_id", "room-inbox-unstored"),
        ("event_kinds", ("inbox-collect-kind",)),
        ("node_owns_backlog", True),
        ("force_full_read", True),
        ("high_volume_invalid", True),
        ("includes_private_key", True),
    )
    for name, value in leaked:
        conn = _private()

        def shown(
            result: dict[str, object],
            flag: str = name,
            bit: object = value,
        ) -> None:
            result[flag] = bit

        _swap(conn, shown)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["node_owns_backlog"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_inbox_collect (
            kind,
            taken,
            pending_remaining,
            pending_matching_remaining,
            readable
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, ROW)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    filtered = _store(
        conn,
        room_id="room-inbox-unstored",
        event_kinds=("inbox-collect-kind",),
    )
    _quiet(filtered)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    assert "room-inbox-unstored" not in before
    assert "inbox-collect-kind" not in before


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("inbox_collect", 3, 7, 7, 0)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_matching_count_is_history_rewrite() -> None:
    conn = _private()
    planted = ("inbox_collect", 3, 7, 0, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_count_is_another_row() -> None:
    conn = _private()
    planted = ("inbox_collect", 1, 99, 99, 1)
    _plant(conn, planted)
    created = _store(conn)
    _quiet(created)
    assert _rows(conn) == [planted, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "inbox_collect" in dumped


def test_a_returned_count_is_the_row() -> None:
    original = live.check_inbox_collect
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["taken"] = 4
        result["pending_remaining"] = 1
        result["pending_matching_remaining"] = 1
        return result

    live.check_inbox_collect = marked
    try:
        seen = _store(conn)
    finally:
        live.check_inbox_collect = original
    assert seen["taken"] == 4
    assert seen["pending_remaining"] == 1
    assert seen["pending_matching_remaining"] == 1
    assert seen["stored"] is False
    assert _rows(conn) == [("inbox_collect", 4, 1, 1, 1)]


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_inbox_collect
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "inbox-collect-secret"
        result["limit"] = False
        result["pending"] = False
        result["room_id"] = False
        result["event_kinds"] = False
        result["node_owns_backlog"] = False
        result["force_full_read"] = False
        result["high_volume_invalid"] = False
        result["holds_sol"] = False
        return result

    live.check_inbox_collect = leaked
    try:
        created = _store(conn)
    finally:
        live.check_inbox_collect = original
    assert created["kind"] == "inbox_collect"
    assert created["taken"] == 3
    assert created["pending_remaining"] == 7
    assert created["pending_matching_remaining"] == 7
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [ROW]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "inbox_collect" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_inbox_collect SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_inbox_collect")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_inbox_collect(  # type: ignore[misc]
            conn,
            3,
            10,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_inbox_collect(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
