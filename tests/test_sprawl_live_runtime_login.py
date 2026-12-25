"""A runtime login step is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_runtime_login as live  # noqa: E402
import sprawl_runtime_login as runtime_login  # noqa: E402


class _Text(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "step",
    "accepted",
    "readable",
]

STEPS = (
    "resolve",
    "challenge",
    "activate",
    "manifest",
)

RESOLVE = (
    "runtime_login",
    "resolve",
    1,
    1,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-runtime-login-")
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
        "step": "resolve",
        "identity_resolved": True,
        "replay_protected": True,
        "manifest_filtered": True,
        "delivers_room_events": False,
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_runtime_login(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, step, accepted, readable
            FROM live_runtime_login
            ORDER BY step
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except runtime_login.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(result: dict[str, object], step: str = "resolve") -> None:
    assert result == {
        "accepted": True,
        "step": step,
        "stored": False,
    }
    assert type(result["step"]) is str
    assert type(result["accepted"]) is bool
    assert result["accepted"] is True
    assert type(result["stored"]) is bool
    assert result["stored"] is False
    assert "kind" not in result
    assert "readable" not in result
    assert "identity_resolved" not in result
    assert "replay_protected" not in result
    assert "manifest_filtered" not in result
    assert "delivers_room_events" not in result
    assert "token" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "internal_economy" not in result
    assert "plugin_object_semantics" not in result
    assert "fee" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "login-secret" not in rendered
    assert "login-unstored" not in rendered
    assert "login-subclass-print" not in rendered


def _row(step: str) -> tuple[object, ...]:
    return (
        "runtime_login",
        step,
        1,
        1,
    )


def _stays_off(dumped: str) -> None:
    assert "login-secret" not in dumped
    assert "login-unstored" not in dumped
    assert "login-subclass-print" not in dumped
    assert "step_missing" not in dumped
    assert "dishonest_claim" not in dumped
    assert "step_unknown" not in dumped
    assert "login_not_delivery" not in dumped
    assert "identity_unresolved" not in dumped
    assert "replay_open" not in dumped
    assert "unfiltered_manifest" not in dumped
    assert "identity_resolved" not in dumped
    assert "replay_protected" not in dumped
    assert "manifest_filtered" not in dumped
    assert "delivers_room_events" not in dumped
    assert "token" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "fee" not in dumped
    assert "stored" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "step_missing", step="")
    _refuses(conn, "step_missing", step="", identity_resolved=None)
    _refuses(conn, "step_missing", step="", delivers_room_events=1)
    _refuses(conn, "step_missing", step=None)
    _refuses(conn, "step_missing", step=0)
    _refuses(conn, "step_missing", step=True)
    _refuses(conn, "step_missing", step=b"resolve")
    _refuses(conn, "step_missing", step=_Text("resolve"))
    _refuses(conn, "step_missing", step=_Text(""))
    _refuses(
        conn,
        "step_missing",
        step=_Text(""),
        identity_resolved=None,
        delivers_room_events=True,
    )
    _refuses(conn, "dishonest_claim", identity_resolved=None)
    _refuses(conn, "dishonest_claim", identity_resolved=1)
    _refuses(conn, "dishonest_claim", identity_resolved=0)
    _refuses(conn, "dishonest_claim", identity_resolved="true")
    _refuses(conn, "dishonest_claim", identity_resolved="True")
    _refuses(conn, "dishonest_claim", identity_resolved=b"1")
    _refuses(conn, "dishonest_claim", identity_resolved=_Text("True"))
    _refuses(
        conn,
        "dishonest_claim",
        step="cache",
        identity_resolved=1,
        delivers_room_events=True,
    )
    _refuses(conn, "dishonest_claim", replay_protected=None)
    _refuses(conn, "dishonest_claim", replay_protected=1)
    _refuses(conn, "dishonest_claim", replay_protected=0)
    _refuses(conn, "dishonest_claim", replay_protected="true")
    _refuses(conn, "dishonest_claim", manifest_filtered=None)
    _refuses(conn, "dishonest_claim", manifest_filtered=1)
    _refuses(conn, "dishonest_claim", delivers_room_events=None)
    _refuses(conn, "dishonest_claim", delivers_room_events=1)
    _refuses(conn, "dishonest_claim", delivers_room_events=0)
    _refuses(conn, "dishonest_claim", delivers_room_events="true")
    _refuses(conn, "step_unknown", step="cache")
    _refuses(conn, "step_unknown", step="Resolve")
    _refuses(conn, "step_unknown", step=" ")
    _refuses(conn, "step_unknown", step="resolve ")
    _refuses(
        conn,
        "step_unknown",
        step="cache",
        delivers_room_events=True,
    )
    _refuses(
        conn,
        "login_not_delivery",
        step="resolve",
        delivers_room_events=True,
        identity_resolved=False,
    )
    _refuses(
        conn,
        "login_not_delivery",
        step="activate",
        delivers_room_events=True,
        replay_protected=False,
    )
    _refuses(
        conn,
        "login_not_delivery",
        step="manifest",
        delivers_room_events=True,
        manifest_filtered=False,
    )
    _refuses(
        conn,
        "identity_unresolved",
        step="challenge",
        identity_resolved=False,
    )
    _refuses(
        conn,
        "identity_unresolved",
        step="activate",
        identity_resolved=False,
        replay_protected=False,
    )
    _refuses(conn, "replay_open", step="activate", replay_protected=False)
    _refuses(
        conn,
        "unfiltered_manifest",
        step="manifest",
        manifest_filtered=False,
    )
    _refuses(
        conn,
        "unfiltered_manifest",
        step="manifest",
        replay_protected=False,
        manifest_filtered=False,
    )


def test_a_step_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _rows(conn) == [RESOLVE]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [RESOLVE]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_runtime_login)")
    ]
    assert columns == COLUMNS
    assert "stored" not in columns
    _stays_off(before)
    assert _tables(conn) == ["live_runtime_login"]


def test_each_step_is_another_row() -> None:
    conn = _private()
    expected = []
    for step in STEPS:
        stored = _store(conn, step=step)
        _claim(stored, step)
        expected.append(_row(step))
    expected.sort(key=lambda row: row[1])
    assert _rows(conn) == expected
    assert len(expected) == 4
    before = _dump(conn)
    changes = conn.total_changes
    for step in STEPS:
        _store(conn, step=step)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == expected


def test_a_different_replay_bit_is_not_another_row() -> None:
    conn = _private()
    first = _store(conn, replay_protected=True, manifest_filtered=True)
    _claim(first)
    second = _store(conn, replay_protected=False, manifest_filtered=False)
    _claim(second)
    assert _rows(conn) == [RESOLVE]
    before = _dump(conn)
    changes = conn.total_changes
    _store(conn, step="challenge", replay_protected=False, manifest_filtered=False)
    again = _store(
        conn,
        step="challenge",
        replay_protected=True,
        manifest_filtered=True,
    )
    _claim(again, "challenge")
    assert _rows(conn) == [_row("challenge"), RESOLVE]
    _store(conn, step="activate", manifest_filtered=False)
    _store(conn, step="activate", manifest_filtered=True)
    _store(conn, step="manifest", replay_protected=False)
    _store(conn, step="manifest", replay_protected=True)
    assert _rows(conn) == [
        _row("activate"),
        _row("challenge"),
        _row("manifest"),
        RESOLVE,
    ]
    assert conn.total_changes == changes + 3
    later = _dump(conn)
    _store(conn, replay_protected=False, manifest_filtered=False)
    assert _dump(conn) == later
    _stays_off(before)


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    assert "dishonest_claim" not in _dump(conn)


def test_a_refusal_after_a_row_leaves_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    before = _dump(conn)
    changes = conn.total_changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [RESOLVE]


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_runtime_login
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_runtime_login = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_login = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_runtime_login_writes_nothing() -> None:
    original = live.check_runtime_login
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "runtime_duty"
        return result

    live.check_runtime_login = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_login = original
    assert created["kind"] == "runtime_duty"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(conn) == [RESOLVE]


def test_a_plain_kind_on_the_result_is_the_same_row() -> None:
    original = live.check_runtime_login
    conn = _private()

    def named(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "runtime_login"
        return result

    live.check_runtime_login = named
    try:
        created = _store(conn)
        again = _store(conn)
    finally:
        live.check_runtime_login = original
    assert created["kind"] == "runtime_login"
    assert created["step"] == "resolve"
    assert created["stored"] is False
    assert again["step"] == "resolve"
    assert _rows(conn) == [RESOLVE]


def test_a_kind_subclass_of_runtime_login_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _KindName("runtime_login")

    _swap(conn, named)


def test_a_kind_subclass_of_another_word_writes_nothing() -> None:
    original = live.check_runtime_login
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("runtime_duty")
        return result

    live.check_runtime_login = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_login = original
    assert created["kind"] == "runtime_duty"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_runtime_login
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_runtime_login = missing
    try:
        created = _store(conn)
    finally:
        live.check_runtime_login = original
    assert "stored" not in created
    assert created["step"] == "resolve"
    assert created["accepted"] is True
    assert _rows(conn) == [RESOLVE]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_runtime_login)")
    ]
    assert "stored" not in columns


def test_the_checks_own_stored_false_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    assert created["stored"] is False
    assert type(created["stored"]) is bool
    _claim(created)
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_runtime_login)")
    ]
    assert "stored" not in columns
    assert _rows(conn) == [RESOLVE]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    original = live.check_runtime_login
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("readable", None)
        return result

    live.check_runtime_login = missing
    try:
        created = _store(conn)
    finally:
        live.check_runtime_login = original
    assert "readable" not in created
    _claim(created)
    assert _rows(conn) == [RESOLVE]


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_runtime_login
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_runtime_login = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_login = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_runtime_login
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_runtime_login = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_login = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_runtime_login

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_runtime_login = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_runtime_login = original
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


def test_a_missing_step_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("step", None)

    _swap(conn, missing)


def test_an_empty_step_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["step"] = ""

    _swap(conn, empty)


def test_a_step_that_is_not_a_string_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["step"] = 1

    _swap(conn, other)


def test_a_returned_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["step"] = _Text("resolve")

    _swap(conn, named)


def test_a_returned_step_outside_the_four_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["step"] = "cache"

    _swap(conn, other)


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


def test_an_identity_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["identity_resolved"] = True

    _swap(conn, named)


def test_a_replay_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["replay_protected"] = True

    _swap(conn, named)


def test_a_filter_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["manifest_filtered"] = True

    _swap(conn, named)


def test_a_delivery_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["delivers_room_events"] = True

    _swap(conn, named)


def test_a_token_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["token"] = "login-secret"

    _swap(conn, named)


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["balance"] = "login-secret"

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
        result["fee"] = "login-secret"

    _swap(conn, named)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["holds_sol"] = 0

    _swap(conn, noisy)


def test_a_closed_flag_subclass_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["token"] = _Text("login-subclass-print")

    _swap(conn, named)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_runtime_login
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        for name in (
            "identity_resolved",
            "replay_protected",
            "manifest_filtered",
            "delivers_room_events",
            "token",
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

    live.check_runtime_login = marked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_login = original
    assert created["identity_resolved"] is False
    assert created["replay_protected"] is False
    assert created["token"] is False
    assert created["holds_sol"] is False
    assert created["step"] == "resolve"
    assert created["stored"] is False
    assert _rows(conn) == [RESOLVE]
    dumped = _dump(conn)
    assert "identity_resolved" not in dumped
    assert "replay_protected" not in dumped
    assert "manifest_filtered" not in dumped
    assert "delivers_room_events" not in dumped
    assert "token" not in dumped
    assert "holds_sol" not in dumped
    assert "fee" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_runtime_login (
            kind, step, accepted, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_step_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, RESOLVE)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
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
    _planted_differs(conn, ("runtime_login", "resolve", 0, 1))


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("runtime_login", "resolve", 1, 0))


def test_a_leaked_flag_stays_off_the_row() -> None:
    original = live.check_runtime_login
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "login-secret"
        result["note"] = "login-unstored"
        result["identity_resolved"] = False
        result["token"] = False
        result["balance"] = False
        result["holds_sol"] = False
        return result

    live.check_runtime_login = leaked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_login = original
    assert created["step"] == "resolve"
    assert created["stored"] is False
    assert _rows(conn) == [RESOLVE]
    dumped = _dump(conn)
    assert "login-secret" not in dumped
    assert "login-unstored" not in dumped
    assert "identity_resolved" not in dumped
    assert "token" not in dumped
    assert "resolve" in dumped


def test_a_rewritten_result_after_a_row_leaves_the_row() -> None:
    original = live.check_runtime_login
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes

    def denied(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepted"] = False
        result["token"] = "login-secret"
        return result

    live.check_runtime_login = denied
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_runtime_login = original
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [RESOLVE]
    _stays_off(before)


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_runtime_login SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_runtime_login")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [RESOLVE]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_runtime_login(  # type: ignore[call-arg]
            conn,
            **_fields(body="login-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_runtime_login(  # type: ignore[call-arg]
            conn,
            **_fields(holds_sol=True),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("holds_sol")
    try:
        live.store_runtime_login(  # type: ignore[call-arg]
            conn,
            **_fields(token="login-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("token")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_runtime_login(  # type: ignore[misc]
            conn,
            "resolve",
            True,
            True,
            True,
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
        live.store_runtime_login(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
