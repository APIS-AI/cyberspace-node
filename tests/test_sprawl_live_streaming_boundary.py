"""A streaming-boundary claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_streaming_boundary as live  # noqa: E402
import sprawl_streaming_boundary as boundary_check  # noqa: E402


COLUMNS = [
    "kind",
    "relays_cross_node",
    "cadence",
    "readable",
]

ACCEPTED = ("streaming_boundary", 0, "runtime", 1)

_INPUT = {
    "local_stream": True,
    "cross_node_relay": False,
    "embedded_in_protocol": False,
    "node_owns_cadence": False,
    "multiplex_required": False,
    "pipes": 1,
    "auth_contexts": 1,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-streaming-boundary-")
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
    return live.store_streaming_boundary(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, relays_cross_node, cadence, readable
            FROM live_streaming_boundary
            ORDER BY kind
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except boundary_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result == {
        "kind": "streaming_boundary",
        "readable": True,
        "stored": False,
        "relays_cross_node": False,
        "cadence": "runtime",
    }
    assert "local_stream" not in result
    assert "cross_node_relay" not in result
    assert "embedded_in_protocol" not in result
    assert "node_owns_cadence" not in result
    assert "multiplex_required" not in result
    assert "pipes" not in result
    assert "auth_contexts" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "streaming-boundary-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "local_stream" not in dumped
    assert "cross_node_relay" not in dumped
    assert "embedded_in_protocol" not in dumped
    assert "node_owns_cadence" not in dumped
    assert "multiplex_required" not in dumped
    assert "pipes" not in dumped
    assert "auth_contexts" not in dumped
    assert "streaming-boundary-secret" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "live_client_context" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "dishonest_claim", local_stream=1)
    _refuses(conn, "dishonest_claim", local_stream=None)
    _refuses(conn, "dishonest_claim", local_stream="yes")
    _refuses(conn, "cross_node_relay", cross_node_relay=True)
    _refuses(conn, "embedded_stream", embedded_in_protocol=True)
    _refuses(conn, "node_cadence", node_owns_cadence=True)
    _refuses(conn, "multiplex_required", multiplex_required=True)
    _refuses(conn, "multiplex_required", pipes=2)
    _refuses(conn, "multiplex_required", pipes=0)
    _refuses(conn, "multiplex_required", pipes=True)
    _refuses(conn, "multiplex_required", pipes=1.0)
    _refuses(conn, "multiplex_required", pipes="1")
    _refuses(conn, "multiplex_required", auth_contexts=0)
    _refuses(conn, "multiplex_required", auth_contexts=2)
    _refuses(conn, "multiplex_required", auth_contexts=True)
    _refuses(conn, "multiplex_required", auth_contexts=1.0)
    _refuses(conn, "dishonest_claim", cross_node_relay="yes")
    _refuses(conn, "dishonest_claim", embedded_in_protocol=None)
    _refuses(conn, "dishonest_claim", node_owns_cadence=0)
    _refuses(conn, "dishonest_claim", multiplex_required="true")
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance="no")
    _refuses(conn, "dishonest_claim", routes_sol=None)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_streaming_boundary"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_streaming_boundary)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "local" not in lowered
        assert "pipe" not in lowered
        assert "auth" not in lowered
        assert "embed" not in lowered
        assert "protocol" not in lowered
        assert "multiplex" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert "sol" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    quiet_stream = _store(conn, local_stream=False)
    _quiet(quiet_stream)
    counted = _store(conn, pipes=1, auth_contexts=1)
    _quiet(counted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ACCEPTED]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_streaming_boundary" in dumped
    assert "streaming_boundary" in dumped
    assert "runtime" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "cross_node_relay", cross_node_relay=True)
    _refuses(conn, "embedded_stream", embedded_in_protocol=True)
    _refuses(conn, "node_cadence", node_owns_cadence=True)
    _refuses(conn, "multiplex_required", multiplex_required=True)
    _refuses(conn, "multiplex_required", pipes=2)
    _refuses(conn, "multiplex_required", auth_contexts=0)
    _refuses(conn, "dishonest_claim", local_stream=1)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_streaming_boundary"
    ).fetchone()[0]
    assert count == 0
    assert "runtime" not in before


def test_a_result_that_is_not_a_streaming_boundary_writes_nothing() -> None:
    original = live.check_streaming_boundary
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "boundary"
        return result

    live.check_streaming_boundary = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_streaming_boundary = original
    assert created["kind"] == "boundary"
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_streaming_boundary

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_streaming_boundary = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_streaming_boundary = original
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


def test_a_relays_bit_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()

    def relays(result: dict[str, object]) -> None:
        result["relays_cross_node"] = True

    _swap(conn, relays)


def test_a_missing_relays_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["relays_cross_node"]

    _swap(conn, missing)


def test_a_relays_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["relays_cross_node"] = 0

    _swap(conn, noisy)


def test_a_missing_cadence_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["cadence"]

    _swap(conn, missing)


def test_a_cadence_that_is_not_runtime_is_history_rewrite() -> None:
    for value in ("node", "", "Runtime"):
        conn = _private()

        def other(result: dict[str, object], shown: object = value) -> None:
            result["cadence"] = shown

        _swap(conn, other)


def test_a_cadence_that_is_not_a_string_is_history_rewrite() -> None:
    for value in (True, 1, None):
        conn = _private()

        def noisy(result: dict[str, object], shown: object = value) -> None:
            result["cadence"] = shown

        _swap(conn, noisy)


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_streaming_boundary
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_streaming_boundary = noisy
    try:
        created = _store(conn)
    finally:
        live.check_streaming_boundary = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_streaming_boundary
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_streaming_boundary = noisy
    try:
        created = _store(conn)
    finally:
        live.check_streaming_boundary = original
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
        ("local_stream", True),
        ("cross_node_relay", True),
        ("embedded_in_protocol", True),
        ("node_owns_cadence", True),
        ("multiplex_required", True),
        ("pipes", 1),
        ("pipes", 2),
        ("auth_contexts", 1),
        ("auth_contexts", 0),
    )
    for name, value in leaked:
        conn = _private()

        def shown(result: dict[str, object], flag: str = name, bit: object = value) -> None:
            result[flag] = bit

        _swap(conn, shown)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["local_stream"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_streaming_boundary (
            kind, relays_cross_node, cadence, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, ACCEPTED)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    quiet_stream = _store(conn, local_stream=False)
    _quiet(quiet_stream)
    counted = _store(conn, pipes=1, auth_contexts=1)
    _quiet(counted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ACCEPTED]


def test_a_different_relays_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("streaming_boundary", 1, "runtime", 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_cadence_is_history_rewrite() -> None:
    conn = _private()
    planted = ("streaming_boundary", 0, "node", 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("streaming_boundary", 0, "runtime", 0)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_streaming_boundary
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "streaming-boundary-secret"
        result["note"] = "local-stream-secret"
        result["local_stream"] = False
        result["cross_node_relay"] = False
        result["embedded_in_protocol"] = False
        result["node_owns_cadence"] = False
        result["multiplex_required"] = False
        result["pipes"] = False
        result["auth_contexts"] = False
        result["holds_sol"] = False
        return result

    live.check_streaming_boundary = leaked
    try:
        created = _store(conn)
        quiet_stream = _store(conn, local_stream=False)
    finally:
        live.check_streaming_boundary = original
    assert created["kind"] == "streaming_boundary"
    assert created["relays_cross_node"] is False
    assert created["cadence"] == "runtime"
    assert created["readable"] is True
    assert created["stored"] is False
    assert quiet_stream["kind"] == "streaming_boundary"
    assert quiet_stream["stored"] is False
    assert _rows(conn) == [ACCEPTED]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "streaming_boundary" in dumped
    assert "local-stream-secret" not in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_streaming_boundary SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_streaming_boundary")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ACCEPTED]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_streaming_boundary(  # type: ignore[misc]
            conn,
            True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_streaming_boundary(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
