"""A client-context claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_client_context as context_check  # noqa: E402
import sprawl_live_client_context as live  # noqa: E402


COLUMNS = [
    "kind",
    "canonical",
    "readable",
]

ACCEPTED = ("client_context", 0, 1)

_FIELDS = (
    "session_id",
    "pty_id",
    "participant_binding",
    "cached_room",
    "plugin_state",
)

_INPUT = {
    "client_context_ref": "ctx-local-1",
    "local_fields": _FIELDS,
    "leaks_klaw_session": False,
    "treats_local_as_canonical": False,
    "klaw_is_protocol": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
    "includes_private_key": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-client-context-")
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
    return live.store_client_context(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, canonical, readable
            FROM live_client_context
            ORDER BY kind
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except context_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result == {
        "kind": "client_context",
        "readable": True,
        "stored": False,
        "canonical": False,
    }
    assert "client_context_ref" not in result
    assert "local_fields" not in result
    assert "leaks_klaw_session" not in result
    assert "treats_local_as_canonical" not in result
    assert "klaw_is_protocol" not in result
    assert "includes_private_key" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "ctx-local-1" not in rendered
    assert "client-context-secret" not in rendered
    assert "session_id" not in rendered
    assert "pty_id" not in rendered
    assert "participant_binding" not in rendered
    assert "cached_room" not in rendered
    assert "plugin_state" not in rendered


def _stays_off(dumped: str) -> None:
    assert "client_context_ref" not in dumped
    assert "local_fields" not in dumped
    assert "leaks_klaw_session" not in dumped
    assert "treats_local_as_canonical" not in dumped
    assert "klaw_is_protocol" not in dumped
    assert "includes_private_key" not in dumped
    assert "ctx-local-1" not in dumped
    assert "client-context-secret" not in dumped
    assert "session_id" not in dumped
    assert "pty_id" not in dumped
    assert "participant_binding" not in dumped
    assert "cached_room" not in dumped
    assert "plugin_state" not in dumped
    assert "identity_id" not in dumped
    assert "klaw_session" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "live_feature_manifest" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_ref", client_context_ref="")
    _refuses(conn, "bad_ref", client_context_ref=None)
    _refuses(conn, "bad_ref", client_context_ref=1)
    _refuses(conn, "bad_field", local_fields=("session_id", "klaw_session"))
    _refuses(conn, "bad_field", local_fields=("identity_id",))
    _refuses(conn, "bad_field", local_fields=("pty",))
    _refuses(conn, "bad_field", local_fields=["session_id"])
    _refuses(conn, "bad_field", local_fields="session_id")
    _refuses(conn, "bad_field", local_fields=None)
    _refuses(conn, "klaw_session", leaks_klaw_session=True)
    _refuses(conn, "canonical_leak", treats_local_as_canonical=True)
    _refuses(conn, "protocol_fork", klaw_is_protocol=True)
    _refuses(conn, "private_key", includes_private_key=True)
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance=None)
    _refuses(conn, "dishonest_claim", routes_sol="yes")
    _refuses(conn, "dishonest_claim", includes_private_key=0)
    _refuses(conn, "dishonest_claim", leaks_klaw_session=1)
    _refuses(conn, "dishonest_claim", treats_local_as_canonical=None)
    _refuses(conn, "dishonest_claim", klaw_is_protocol="yes")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_client_context"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_client_context)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "ref" not in lowered
        assert "field" not in lowered
        assert "session" not in lowered
        assert "pty" not in lowered
        assert "plugin" not in lowered
        assert "room" not in lowered
        assert "private" not in lowered
        assert "key" not in lowered
        assert "klaw" not in lowered
        assert "protocol" not in lowered
        assert "leak" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert "sol" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    other_ref = _store(conn, client_context_ref="client-context-secret")
    _quiet(other_ref)
    empty = _store(conn, local_fields=())
    _quiet(empty)
    for field in _FIELDS:
        seen = _store(conn, local_fields=(field,))
        _quiet(seen)
    repeated = _store(conn, local_fields=("session_id", "session_id"))
    _quiet(repeated)
    reordered = _store(
        conn,
        local_fields=(
            "plugin_state",
            "cached_room",
            "participant_binding",
            "pty_id",
            "session_id",
        ),
    )
    _quiet(reordered)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ACCEPTED]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_client_context" in dumped
    assert "client_context" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_ref", client_context_ref="")
    _refuses(conn, "bad_field", local_fields=("identity_id",))
    _refuses(conn, "klaw_session", leaks_klaw_session=True)
    _refuses(conn, "canonical_leak", treats_local_as_canonical=True)
    _refuses(conn, "protocol_fork", klaw_is_protocol=True)
    _refuses(conn, "private_key", includes_private_key=True)
    _refuses(conn, "dishonest_claim", leaks_klaw_session=1)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_client_context").fetchone()[0]
    assert count == 0
    assert "ctx-local-1" not in before
    assert "client-context-secret" not in before
    assert "session_id" not in before


def test_a_result_that_is_not_a_client_context_writes_nothing() -> None:
    original = live.check_client_context
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "context"
        return result

    live.check_client_context = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_client_context = original
    assert created["kind"] == "context"
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_client_context

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_client_context = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_client_context = original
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


def test_a_canonical_bit_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()

    def canonical(result: dict[str, object]) -> None:
        result["canonical"] = True

    _swap(conn, canonical)


def test_a_missing_canonical_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["canonical"]

    _swap(conn, missing)


def test_a_canonical_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["canonical"] = 0

    _swap(conn, noisy)


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_client_context
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_client_context = noisy
    try:
        created = _store(conn)
    finally:
        live.check_client_context = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_client_context
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_client_context = noisy
    try:
        created = _store(conn)
    finally:
        live.check_client_context = original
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
        ("client_context_ref", "client-context-secret"),
        ("local_fields", _FIELDS),
        ("local_fields", ()),
        ("leaks_klaw_session", True),
        ("treats_local_as_canonical", True),
        ("klaw_is_protocol", True),
        ("includes_private_key", True),
    )
    for name, value in leaked:
        conn = _private()

        def shown(result: dict[str, object], flag: str = name, bit: object = value) -> None:
            result[flag] = bit

        _swap(conn, shown)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["leaks_klaw_session"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_client_context (
            kind, canonical, readable
        ) VALUES (?, ?, ?)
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
    other_ref = _store(conn, client_context_ref="client-context-secret")
    _quiet(other_ref)
    empty = _store(conn, local_fields=())
    _quiet(empty)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ACCEPTED]


def test_a_different_canonical_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("client_context", 1, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("client_context", 0, 0)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_client_context
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "client-context-secret"
        result["note"] = "ctx-local-1"
        result["client_context_ref"] = False
        result["local_fields"] = False
        result["leaks_klaw_session"] = False
        result["treats_local_as_canonical"] = False
        result["klaw_is_protocol"] = False
        result["includes_private_key"] = False
        result["holds_sol"] = False
        return result

    live.check_client_context = leaked
    try:
        created = _store(conn)
        other_ref = _store(conn, client_context_ref="client-context-secret")
    finally:
        live.check_client_context = original
    assert created["kind"] == "client_context"
    assert created["canonical"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other_ref["kind"] == "client_context"
    assert other_ref["stored"] is False
    assert _rows(conn) == [ACCEPTED]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "client_context" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_client_context SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_client_context")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ACCEPTED]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_client_context(  # type: ignore[misc]
            conn,
            "ctx-local-1",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_client_context(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
