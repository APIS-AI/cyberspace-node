"""A plugin-envelope claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_envelope as live  # noqa: E402
import sprawl_plugin_envelope as envelope_check  # noqa: E402


COLUMNS = [
    "kind",
    "envelope_type",
    "async_safe",
    "ghosting",
    "body_stored",
    "readable",
]

_TYPES = ("request", "response", "event")

ROW = (
    "plugin_envelope",
    "request",
    1,
    0,
    0,
    1,
)
RESPONSE = (
    "plugin_envelope",
    "response",
    1,
    0,
    0,
    1,
)
EVENT = (
    "plugin_envelope",
    "event",
    1,
    0,
    0,
    1,
)
STORED = [EVENT, ROW, RESPONSE]


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "envelope_type": "request",
        "correlation": "envelope-correlation-secret",
        "opaque_body": True,
        "predicts_ghost": False,
        "dumps_body": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-envelope-")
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
    return live.store_plugin_envelope(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, envelope_type, async_safe, ghosting, body_stored,
                   readable
            FROM live_plugin_envelope
            ORDER BY envelope_type
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except envelope_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    envelope_type: str = "request",
) -> None:
    assert result == {
        "kind": "plugin_envelope",
        "readable": True,
        "stored": False,
        "async_safe": True,
        "ghosting": False,
        "body_stored": False,
        "envelope_type": envelope_type,
    }
    assert "correlation" not in result
    assert "request_id" not in result
    assert "event_id" not in result
    assert "opaque_body" not in result
    assert "predicts_ghost" not in result
    assert "dumps_body" not in result
    assert "body" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "session_id" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "envelope-correlation-secret" not in rendered
    assert "envelope-correlation-other" not in rendered
    assert "envelope-type-unstored" not in rendered
    assert "envelope-body-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "envelope-correlation-secret" not in dumped
    assert "envelope-correlation-other" not in dumped
    assert "envelope-type-unstored" not in dumped
    assert "envelope-body-secret" not in dumped
    assert "request_id" not in dumped
    assert "event_id" not in dumped
    assert "opaque_body" not in dumped
    assert "predicts_ghost" not in dumped
    assert "dumps_body" not in dumped
    assert "correlation" not in dumped
    assert "session_id" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_type", envelope_type="envelope-type-unstored")
    _refuses(conn, "bad_type", envelope_type="")
    _refuses(conn, "bad_type", envelope_type=None)
    _refuses(conn, "bad_type", envelope_type=1)
    _refuses(conn, "bad_type", envelope_type="Request")
    _refuses(conn, "bad_type", envelope_type="request ")
    _refuses(conn, "bad_type", envelope_type="nope", correlation="")
    _refuses(conn, "bad_correlation", correlation="")
    _refuses(conn, "bad_correlation", correlation=None)
    _refuses(conn, "bad_correlation", correlation=1)
    for envelope_type in _TYPES:
        _refuses(
            conn,
            "body_exposed",
            envelope_type=envelope_type,
            opaque_body=False,
        )
        _refuses(
            conn,
            "not_required",
            envelope_type=envelope_type,
            predicts_ghost=True,
        )
        _refuses(
            conn,
            "body_dump",
            envelope_type=envelope_type,
            dumps_body=True,
        )
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", opaque_body=1)
    _refuses(conn, "dishonest_claim", opaque_body="yes")
    _refuses(conn, "dishonest_claim", opaque_body=None)
    _refuses(conn, "dishonest_claim", predicts_ghost=0)
    _refuses(conn, "dishonest_claim", predicts_ghost="envelope-body-secret")
    _refuses(conn, "dishonest_claim", dumps_body=1)
    _refuses(conn, "dishonest_claim", dumps_body=None)
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol=None)
    _refuses(
        conn,
        "dishonest_claim",
        predicts_ghost=1,
        dumps_body=True,
        holds_sol=True,
    )
    _refuses(conn, "body_exposed", opaque_body=False, predicts_ghost=True)
    _refuses(conn, "not_required", predicts_ghost=True, dumps_body=True)
    _refuses(conn, "body_dump", dumps_body=True, holds_sol=True)


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_plugin_envelope"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_plugin_envelope)")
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
        assert "correlation" not in lowered
        assert "request_id" not in lowered
        assert "event_id" not in lowered
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        opaque_body=True,
        predicts_ghost=False,
        dumps_body=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    blank = _store(conn, correlation=" ")
    _quiet(blank)
    other_correlation = _store(
        conn,
        correlation="envelope-correlation-other",
    )
    _quiet(other_correlation)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    response = _store(conn, envelope_type="response")
    _quiet(response, "response")
    response_again = _store(
        conn,
        envelope_type="response",
        correlation="envelope-correlation-other",
    )
    _quiet(response_again, "response")
    event = _store(conn, envelope_type="event", correlation=" ")
    _quiet(event, "event")
    event_again = _store(
        conn,
        envelope_type="event",
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(event_again, "event")
    _refuse_all(conn)
    assert _rows(conn) == STORED
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_plugin_envelope" in dumped
    assert "plugin_envelope" in dumped
    assert "request" in dumped
    assert "response" in dumped
    assert "event" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_type", envelope_type="envelope-type-unstored")
    _refuses(conn, "bad_correlation", correlation="")
    _refuses(conn, "body_exposed", opaque_body=False)
    _refuses(conn, "not_required", predicts_ghost=True)
    _refuses(conn, "body_dump", dumps_body=True)
    _refuses(conn, "dishonest_claim", opaque_body="envelope-body-secret")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_plugin_envelope"
    ).fetchone()[0]
    assert count == 0
    assert "envelope-correlation-secret" not in before
    assert "envelope-type-unstored" not in before
    assert "envelope-body-secret" not in before


def test_a_result_that_is_not_an_envelope_writes_nothing() -> None:
    original = live.check_plugin_envelope
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "envelope"
        return result

    live.check_plugin_envelope = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_plugin_envelope = original
    assert created["kind"] == "envelope"
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_plugin_envelope
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_plugin_envelope = missing
    try:
        created = _store(conn)
    finally:
        live.check_plugin_envelope = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_plugin_envelope
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_plugin_envelope = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_envelope = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_plugin_envelope

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_plugin_envelope = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_plugin_envelope = original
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


def test_a_missing_envelope_type_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["envelope_type"]

    _swap(conn, missing)


def test_an_envelope_type_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("request",)):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["envelope_type"] = value

        _swap(conn, noisy)


def test_an_empty_envelope_type_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["envelope_type"] = ""

    _swap(conn, empty)


def test_an_uncataloged_envelope_type_is_history_rewrite() -> None:
    conn = _private()

    def renamed(result: dict[str, object]) -> None:
        result["envelope_type"] = "envelope-type-unstored"

    _swap(conn, renamed)


def test_a_missing_async_safe_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["async_safe"]

    _swap(conn, missing)


def test_a_false_async_safe_bit_is_history_rewrite() -> None:
    conn = _private()

    def unsafe(result: dict[str, object]) -> None:
        result["async_safe"] = False

    _swap(conn, unsafe)


def test_an_async_safe_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["async_safe"] = value

        _swap(conn, noisy)


def test_a_missing_ghosting_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["ghosting"]

    _swap(conn, missing)


def test_a_true_ghosting_bit_is_history_rewrite() -> None:
    conn = _private()

    def required(result: dict[str, object]) -> None:
        result["ghosting"] = True

    _swap(conn, required)


def test_a_ghosting_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["ghosting"] = value

        _swap(conn, noisy)


def test_a_missing_body_stored_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["body_stored"]

    _swap(conn, missing)


def test_a_true_body_stored_bit_is_history_rewrite() -> None:
    conn = _private()

    def kept(result: dict[str, object]) -> None:
        result["body_stored"] = True

    _swap(conn, kept)


def test_a_body_stored_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["body_stored"] = value

        _swap(conn, noisy)


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_plugin_envelope
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 1
        return result

    live.check_plugin_envelope = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_envelope = original
    assert created["stored"] == 1
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_plugin_envelope
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_plugin_envelope = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_envelope = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def test_a_correlation_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def leaked(result: dict[str, object]) -> None:
        result["correlation"] = "envelope-correlation-secret"

    _swap(conn, leaked)


def test_a_request_id_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def leaked(result: dict[str, object]) -> None:
        result["request_id"] = "envelope-correlation-secret"

    _swap(conn, leaked)


def test_an_event_id_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def leaked(result: dict[str, object]) -> None:
        result["event_id"] = "envelope-correlation-other"

    _swap(conn, leaked)


def test_an_opaque_body_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def leaked(result: dict[str, object]) -> None:
        result["opaque_body"] = True

    _swap(conn, leaked)


def test_predictive_ghosting_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def leaked(result: dict[str, object]) -> None:
        result["predicts_ghost"] = True

    _swap(conn, leaked)


def test_a_body_dump_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def leaked(result: dict[str, object]) -> None:
        result["dumps_body"] = True

    _swap(conn, leaked)


def test_a_body_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def leaked(result: dict[str, object]) -> None:
        result["body"] = "envelope-body-secret"

    _swap(conn, leaked)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["correlation"] = 0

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
        INSERT INTO live_plugin_envelope (
            kind, envelope_type, async_safe, ghosting, body_stored, readable
        ) VALUES (?, ?, ?, ?, ?, ?)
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
    explicit = _store(
        conn,
        correlation=" ",
        predicts_ghost=False,
        dumps_body=False,
    )
    _quiet(explicit)
    other = _store(conn, correlation="envelope-correlation-other")
    _quiet(other)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    assert "envelope-correlation-secret" not in before
    assert "envelope-correlation-other" not in before


def test_a_different_async_safe_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "plugin_envelope",
        "request",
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


def test_a_different_ghosting_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "plugin_envelope",
        "request",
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


def test_a_different_body_stored_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "plugin_envelope",
        "request",
        1,
        0,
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


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "plugin_envelope",
        "request",
        1,
        0,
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


def test_a_different_envelope_type_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    other = _store(conn, envelope_type="response")
    _quiet(other, "response")
    event = _store(conn, envelope_type="event")
    _quiet(event, "event")
    assert _rows(conn) == STORED
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_envelope_type_is_the_row() -> None:
    original = live.check_plugin_envelope
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["envelope_type"] = "event"
        return result

    live.check_plugin_envelope = marked
    try:
        seen = _store(conn)
        _quiet(seen, "event")
    finally:
        live.check_plugin_envelope = original
    assert _rows(conn) == [EVENT]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_plugin_envelope
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "envelope-correlation-secret"
        result["note"] = "envelope-body-secret"
        result["correlation"] = False
        result["request_id"] = False
        result["event_id"] = False
        result["opaque_body"] = False
        result["predicts_ghost"] = False
        result["dumps_body"] = False
        result["body"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_plugin_envelope = leaked
    try:
        created = _store(conn)
        other = _store(conn, envelope_type="response")
    finally:
        live.check_plugin_envelope = original
    assert created["kind"] == "plugin_envelope"
    assert created["envelope_type"] == "request"
    assert created["async_safe"] is True
    assert created["ghosting"] is False
    assert created["body_stored"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["envelope_type"] == "response"
    assert other["stored"] is False
    assert _rows(conn) == [ROW, RESPONSE]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "plugin_envelope" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_envelope SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_envelope")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_a_body_is_not_a_parameter() -> None:
    conn = _private()
    try:
        live.store_plugin_envelope(  # type: ignore[call-arg]
            conn,
            envelope_type="request",
            correlation="envelope-correlation-secret",
            body="envelope-body-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_correlation_is_type_error() -> None:
    conn = _private()
    try:
        live.store_plugin_envelope(  # type: ignore[call-arg]
            conn,
            envelope_type="request",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("correlation")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_plugin_envelope(  # type: ignore[misc]
            conn,
            "request",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_plugin_envelope(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
