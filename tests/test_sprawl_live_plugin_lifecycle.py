"""A plugin-lifecycle claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_lifecycle as live  # noqa: E402
import sprawl_plugin_lifecycle as lifecycle_check  # noqa: E402


COLUMNS = [
    "kind",
    "event_kind",
    "acting",
    "stopped",
    "reduced",
    "readable",
]

_EVENTS = (
    "plugin.on_disable",
    "plugin.on_permission_revoked",
    "plugin.on_subscription_terminated",
    "plugin.on_sandbox_warning",
)

ROW = (
    "plugin_lifecycle",
    "plugin.on_disable",
    0,
    1,
    0,
    1,
)
REVOKED = (
    "plugin_lifecycle",
    "plugin.on_permission_revoked",
    0,
    1,
    0,
    1,
)
WARNING = (
    "plugin_lifecycle",
    "plugin.on_sandbox_warning",
    0,
    0,
    1,
    1,
)
ENDED = (
    "plugin_lifecycle",
    "plugin.on_subscription_terminated",
    0,
    1,
    0,
    1,
)
STORED = [ROW, REVOKED, WARNING, ENDED]


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "event_kind": "plugin.on_disable",
        "keeps_acting": False,
        "resubscribes_without_permission": False,
        "runs_unsandboxed": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-lifecycle-")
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
    return live.store_plugin_lifecycle(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, event_kind, acting, stopped, reduced, readable
            FROM live_plugin_lifecycle
            ORDER BY event_kind
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except lifecycle_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    event_kind: str = "plugin.on_disable",
) -> None:
    warning = event_kind == "plugin.on_sandbox_warning"
    assert result == {
        "kind": "plugin_lifecycle",
        "readable": True,
        "stored": False,
        "event_kind": event_kind,
        "acting": False,
        "stopped": not warning,
        "reduced": warning,
    }
    assert "keeps_acting" not in result
    assert "resubscribes_without_permission" not in result
    assert "runs_unsandboxed" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "session_id" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "lifecycle-event-unstored" not in rendered
    assert "lifecycle-acting-secret" not in rendered
    assert "signal.event" not in rendered


def _stays_off(dumped: str) -> None:
    assert "lifecycle-event-unstored" not in dumped
    assert "lifecycle-acting-secret" not in dumped
    assert "signal.event" not in dumped
    assert "keeps_acting" not in dumped
    assert "resubscribes_without_permission" not in dumped
    assert "runs_unsandboxed" not in dumped
    assert "session_id" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_event", event_kind="lifecycle-event-unstored")
    _refuses(conn, "bad_event", event_kind="signal.event")
    _refuses(conn, "bad_event", event_kind="")
    _refuses(conn, "bad_event", event_kind=None)
    _refuses(conn, "bad_event", event_kind=1)
    _refuses(conn, "bad_event", event_kind="plugin.on_disable ")
    _refuses(conn, "bad_event", event_kind="", keeps_acting=True)
    for event_kind in _EVENTS:
        _refuses(
            conn,
            "still_acting",
            event_kind=event_kind,
            keeps_acting=True,
        )
        _refuses(
            conn,
            "resubscribe",
            event_kind=event_kind,
            resubscribes_without_permission=True,
        )
        _refuses(
            conn,
            "unsandboxed",
            event_kind=event_kind,
            runs_unsandboxed=True,
        )
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", keeps_acting=1)
    _refuses(conn, "dishonest_claim", keeps_acting="lifecycle-acting-secret")
    _refuses(conn, "dishonest_claim", resubscribes_without_permission="yes")
    _refuses(conn, "dishonest_claim", resubscribes_without_permission=None)
    _refuses(conn, "dishonest_claim", runs_unsandboxed=0)
    _refuses(conn, "dishonest_claim", runs_unsandboxed=None)
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol=None)
    _refuses(conn, "dishonest_claim", keeps_acting=1, holds_sol=True)


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_plugin_lifecycle"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_plugin_lifecycle)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert "sol" not in lowered
        assert "key" not in lowered
        assert "version" not in lowered
        assert "sandbox" not in lowered
        assert "session" not in lowered
        assert "path" not in lowered
        assert "dir" not in lowered
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        keeps_acting=False,
        resubscribes_without_permission=False,
        runs_unsandboxed=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    warning = _store(conn, event_kind="plugin.on_sandbox_warning")
    _quiet(warning, "plugin.on_sandbox_warning")
    warning_again = _store(
        conn,
        event_kind="plugin.on_sandbox_warning",
        keeps_acting=False,
        resubscribes_without_permission=False,
        runs_unsandboxed=False,
    )
    _quiet(warning_again, "plugin.on_sandbox_warning")
    revoked = _store(conn, event_kind="plugin.on_permission_revoked")
    _quiet(revoked, "plugin.on_permission_revoked")
    ended = _store(conn, event_kind="plugin.on_subscription_terminated")
    _quiet(ended, "plugin.on_subscription_terminated")
    ended_again = _store(
        conn,
        event_kind="plugin.on_subscription_terminated",
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(ended_again, "plugin.on_subscription_terminated")
    _refuse_all(conn)
    assert _rows(conn) == STORED
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_plugin_lifecycle" in dumped
    assert "plugin_lifecycle" in dumped
    assert "plugin.on_disable" in dumped
    assert "plugin.on_permission_revoked" in dumped
    assert "plugin.on_sandbox_warning" in dumped
    assert "plugin.on_subscription_terminated" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_event", event_kind="lifecycle-event-unstored")
    _refuses(conn, "still_acting", keeps_acting=True)
    _refuses(
        conn,
        "resubscribe",
        event_kind="plugin.on_sandbox_warning",
        resubscribes_without_permission=True,
    )
    _refuses(conn, "unsandboxed", runs_unsandboxed=True)
    _refuses(conn, "dishonest_claim", keeps_acting="lifecycle-acting-secret")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_plugin_lifecycle"
    ).fetchone()[0]
    assert count == 0
    assert "lifecycle-event-unstored" not in before
    assert "lifecycle-acting-secret" not in before


def test_a_result_that_is_not_lifecycle_writes_nothing() -> None:
    original = live.check_plugin_lifecycle
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "lifecycle"
        return result

    live.check_plugin_lifecycle = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_plugin_lifecycle = original
    assert created["kind"] == "lifecycle"
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_plugin_lifecycle
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_plugin_lifecycle = missing
    try:
        created = _store(conn)
    finally:
        live.check_plugin_lifecycle = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_plugin_lifecycle
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_plugin_lifecycle = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_lifecycle = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def _swap(
    conn: sqlite3.Connection,
    mutate,
    **overrides: object,
) -> None:
    original = live.check_plugin_lifecycle

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_plugin_lifecycle = wrapped
    try:
        _refuses(conn, "history_rewrite", **overrides)
    finally:
        live.check_plugin_lifecycle = original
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


def test_a_missing_event_kind_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["event_kind"]

    _swap(conn, missing)


def test_an_event_kind_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("plugin.on_disable",)):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["event_kind"] = value

        _swap(conn, noisy)


def test_an_empty_event_kind_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["event_kind"] = ""

    _swap(conn, empty)


def test_an_uncataloged_event_kind_is_history_rewrite() -> None:
    conn = _private()

    def renamed(result: dict[str, object]) -> None:
        result["event_kind"] = "lifecycle-event-unstored"

    _swap(conn, renamed)


def test_a_missing_acting_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["acting"]

    _swap(conn, missing)


def test_a_true_acting_bit_is_history_rewrite() -> None:
    conn = _private()

    def acting(result: dict[str, object]) -> None:
        result["acting"] = True

    _swap(conn, acting)


def test_an_acting_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["acting"] = value

        _swap(conn, noisy)


def test_a_missing_stopped_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["stopped"]

    _swap(conn, missing)


def test_a_stop_that_is_not_stopped_is_history_rewrite() -> None:
    conn = _private()

    def open_event(result: dict[str, object]) -> None:
        result["stopped"] = False

    _swap(conn, open_event)


def test_a_warning_that_is_stopped_is_history_rewrite() -> None:
    conn = _private()

    def stopped(result: dict[str, object]) -> None:
        result["stopped"] = True

    _swap(conn, stopped, event_kind="plugin.on_sandbox_warning")


def test_a_stopped_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["stopped"] = value

        _swap(conn, noisy)


def test_a_missing_reduced_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["reduced"]

    _swap(conn, missing)


def test_a_stop_that_is_reduced_is_history_rewrite() -> None:
    conn = _private()

    def reduced(result: dict[str, object]) -> None:
        result["reduced"] = True

    _swap(conn, reduced)


def test_a_warning_that_is_not_reduced_is_history_rewrite() -> None:
    conn = _private()

    def full_stop(result: dict[str, object]) -> None:
        result["reduced"] = False

    _swap(conn, full_stop, event_kind="plugin.on_sandbox_warning")


def test_a_warning_bit_pair_on_a_stop_is_history_rewrite() -> None:
    conn = _private()

    def swapped(result: dict[str, object]) -> None:
        result["stopped"] = False
        result["reduced"] = True

    _swap(conn, swapped)


def test_a_stop_bit_pair_on_a_warning_is_history_rewrite() -> None:
    conn = _private()

    def swapped(result: dict[str, object]) -> None:
        result["stopped"] = True
        result["reduced"] = False

    _swap(conn, swapped, event_kind="plugin.on_sandbox_warning")


def test_a_reduced_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["reduced"] = value

        _swap(conn, noisy)


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_plugin_lifecycle
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 1
        return result

    live.check_plugin_lifecycle = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_lifecycle = original
    assert created["stored"] == 1
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_plugin_lifecycle
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_plugin_lifecycle = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_lifecycle = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def test_a_closed_flag_on_the_result_is_history_rewrite() -> None:
    leaked = (
        ("keeps_acting", True),
        ("resubscribes_without_permission", True),
        ("runs_unsandboxed", True),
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
        result["keeps_acting"] = 0

    _swap(conn, noisy)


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


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_plugin_lifecycle (
            kind, event_kind, acting, stopped, reduced, readable
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, ROW)
    _plant(conn, WARNING)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        keeps_acting=False,
        resubscribes_without_permission=False,
        runs_unsandboxed=False,
    )
    _quiet(explicit)
    warning = _store(
        conn,
        event_kind="plugin.on_sandbox_warning",
        keeps_acting=False,
        runs_unsandboxed=False,
    )
    _quiet(warning, "plugin.on_sandbox_warning")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW, WARNING]
    assert "lifecycle-acting-secret" not in before


def test_a_different_acting_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "plugin_lifecycle",
        "plugin.on_disable",
        1,
        1,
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


def test_a_different_stopped_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "plugin_lifecycle",
        "plugin.on_disable",
        0,
        0,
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


def test_a_different_reduced_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "plugin_lifecycle",
        "plugin.on_disable",
        0,
        1,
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


def test_a_different_warning_stopped_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "plugin_lifecycle",
        "plugin.on_sandbox_warning",
        0,
        1,
        1,
        1,
    )
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(
        conn,
        "history_rewrite",
        event_kind="plugin.on_sandbox_warning",
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "plugin_lifecycle",
        "plugin.on_disable",
        0,
        1,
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


def test_a_different_event_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    warning = _store(conn, event_kind="plugin.on_sandbox_warning")
    _quiet(warning, "plugin.on_sandbox_warning")
    revoked = _store(conn, event_kind="plugin.on_permission_revoked")
    _quiet(revoked, "plugin.on_permission_revoked")
    assert _rows(conn) == [ROW, REVOKED, WARNING]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_event_is_the_row() -> None:
    original = live.check_plugin_lifecycle
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["event_kind"] = "plugin.on_permission_revoked"
        return result

    live.check_plugin_lifecycle = marked
    try:
        seen = _store(conn)
        _quiet(seen, "plugin.on_permission_revoked")
    finally:
        live.check_plugin_lifecycle = original
    assert _rows(conn) == [REVOKED]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_plugin_lifecycle
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "lifecycle-acting-secret"
        result["note"] = "lifecycle-event-unstored"
        result["keeps_acting"] = False
        result["resubscribes_without_permission"] = False
        result["runs_unsandboxed"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_plugin_lifecycle = leaked
    try:
        created = _store(conn)
        warning = _store(conn, event_kind="plugin.on_sandbox_warning")
    finally:
        live.check_plugin_lifecycle = original
    assert created["kind"] == "plugin_lifecycle"
    assert created["event_kind"] == "plugin.on_disable"
    assert created["acting"] is False
    assert created["stopped"] is True
    assert created["reduced"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert warning["event_kind"] == "plugin.on_sandbox_warning"
    assert warning["stopped"] is False
    assert warning["reduced"] is True
    assert warning["stored"] is False
    assert _rows(conn) == [ROW, WARNING]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "plugin_lifecycle" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_lifecycle SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_lifecycle")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_plugin_lifecycle(  # type: ignore[misc]
            conn,
            "plugin.on_disable",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_plugin_lifecycle(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
