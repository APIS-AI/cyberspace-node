"""A presence-gate claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_presence_gate as live  # noqa: E402
import sprawl_presence_gate as gate_check  # noqa: E402


COLUMNS = [
    "kind",
    "delivers",
    "readable",
]

ACCEPTED = ("presence_gate", 1, 1)

_FIELDS = {
    "presence_confirmed": True,
    "visibility_confirmed": True,
    "join_state": "confirmed",
    "event_kind": "room_message",
    "confirmation_state": "live",
    "participant_room": "room-a",
    "event_room": "room-a",
    "broader_visibility": False,
    "moderation_authority": False,
    "anonymous_observation": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-presence-gate-")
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
    fields = dict(_FIELDS)
    fields.update(overrides)
    return live.store_presence_gate(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, delivers, readable
            FROM live_presence_gate
            ORDER BY kind
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except gate_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result == {
        "kind": "presence_gate",
        "readable": True,
        "stored": False,
        "delivers": True,
    }
    assert "presence_confirmed" not in result
    assert "visibility_confirmed" not in result
    assert "join_state" not in result
    assert "event_kind" not in result
    assert "confirmation_state" not in result
    assert "participant_room" not in result
    assert "event_room" not in result
    assert "broader_visibility" not in result
    assert "moderation_authority" not in result
    assert "anonymous_observation" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "room-a" not in rendered
    assert "room-b" not in rendered
    assert "presence-gate-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "presence_confirmed" not in dumped
    assert "visibility_confirmed" not in dumped
    assert "join_state" not in dumped
    assert "event_kind" not in dumped
    assert "confirmation_state" not in dumped
    assert "participant_room" not in dumped
    assert "event_room" not in dumped
    assert "broader_visibility" not in dumped
    assert "moderation_authority" not in dumped
    assert "anonymous_observation" not in dumped
    assert "room-a" not in dumped
    assert "room-b" not in dumped
    assert "room_message" not in dumped
    assert "room_presence" not in dumped
    assert "room_object" not in dumped
    assert "room_movement" not in dumped
    assert "presence-gate-secret" not in dumped
    assert "pending" not in dumped
    assert "expired" not in dumped
    assert "revoked" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "live_client_role" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "presence_unconfirmed", presence_confirmed=False)
    _refuses(conn, "visibility_unconfirmed", visibility_confirmed=False)
    _refuses(conn, "pending_join", join_state="pending")
    _refuses(conn, "confirmation_stopped", confirmation_state="expired")
    _refuses(conn, "confirmation_stopped", confirmation_state="revoked")
    _refuses(conn, "other_room", event_room="room-b")
    _refuses(conn, "anonymous_moderation", anonymous_observation=True)
    _refuses(
        conn,
        "anonymous_moderation",
        anonymous_observation=True,
        moderation_authority=True,
        broader_visibility=True,
        event_room="room-b",
    )
    _refuses(conn, "bad_join", join_state="")
    _refuses(conn, "bad_join", join_state=None)
    _refuses(conn, "bad_join", join_state="joined")
    _refuses(conn, "bad_confirmation", confirmation_state="")
    _refuses(conn, "bad_confirmation", confirmation_state=None)
    _refuses(conn, "bad_confirmation", confirmation_state="open")
    _refuses(conn, "bad_event", event_kind="login")
    _refuses(conn, "bad_event", event_kind="")
    _refuses(conn, "bad_event", event_kind=None)
    _refuses(conn, "dishonest_claim", presence_confirmed=1)
    _refuses(conn, "dishonest_claim", visibility_confirmed="yes")
    _refuses(conn, "dishonest_claim", broader_visibility=None)
    _refuses(conn, "dishonest_claim", moderation_authority=0)
    _refuses(conn, "dishonest_claim", anonymous_observation="no")
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_presence_gate"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_presence_gate)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "room" not in lowered
        assert "event" not in lowered
        assert "join" not in lowered
        assert "participant" not in lowered
        assert "visibility" not in lowered
        assert "moderation" not in lowered
        assert "anonymous" not in lowered
        assert "confirmation" not in lowered
        assert "login" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert "sol" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    for event_kind in (
        "room_message",
        "room_presence",
        "room_object",
        "room_movement",
    ):
        seen = _store(conn, event_kind=event_kind)
        _quiet(seen)
    broader = _store(conn, event_room="room-b", broader_visibility=True)
    _quiet(broader)
    moderated = _store(
        conn,
        event_room="room-b",
        moderation_authority=True,
    )
    _quiet(moderated)
    both = _store(
        conn,
        event_room="room-b",
        broader_visibility=True,
        moderation_authority=True,
    )
    _quiet(both)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ACCEPTED]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_presence_gate" in dumped
    assert "presence_gate" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "presence_unconfirmed", presence_confirmed=False)
    _refuses(conn, "visibility_unconfirmed", visibility_confirmed=False)
    _refuses(conn, "pending_join", join_state="pending")
    _refuses(conn, "confirmation_stopped", confirmation_state="expired")
    _refuses(conn, "other_room", event_room="room-b")
    _refuses(conn, "anonymous_moderation", anonymous_observation=True)
    _refuses(conn, "bad_join", join_state="")
    _refuses(conn, "bad_confirmation", confirmation_state="")
    _refuses(conn, "bad_event", event_kind="login")
    _refuses(conn, "dishonest_claim", presence_confirmed=1)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_presence_gate").fetchone()[0]
    assert count == 0
    assert "room-a" not in before
    assert "presence-gate-secret" not in before


def test_a_result_that_is_not_a_presence_gate_writes_nothing() -> None:
    original = live.check_presence_gate
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "gate"
        return result

    live.check_presence_gate = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_presence_gate = original
    assert created["kind"] == "gate"
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_presence_gate

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_presence_gate = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_presence_gate = original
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


def test_a_delivers_bit_that_is_not_true_is_history_rewrite() -> None:
    conn = _private()

    def closed(result: dict[str, object]) -> None:
        result["delivers"] = False

    _swap(conn, closed)


def test_a_missing_delivers_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["delivers"]

    _swap(conn, missing)


def test_a_delivers_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["delivers"] = 1

    _swap(conn, noisy)


def test_a_room_list_on_the_delivers_bit_is_history_rewrite() -> None:
    conn = _private()

    def listed(result: dict[str, object]) -> None:
        result["delivers"] = ("room_message",)

    _swap(conn, listed)


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_presence_gate
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_presence_gate = noisy
    try:
        created = _store(conn)
    finally:
        live.check_presence_gate = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_presence_gate
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_presence_gate = noisy
    try:
        created = _store(conn)
    finally:
        live.check_presence_gate = original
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
        ("presence_confirmed", True),
        ("visibility_confirmed", True),
        ("join_state", "confirmed"),
        ("event_kind", "room_message"),
        ("confirmation_state", "live"),
        ("participant_room", "room-a"),
        ("event_room", "room-b"),
        ("broader_visibility", True),
        ("moderation_authority", True),
        ("anonymous_observation", True),
    )
    for name, value in leaked:
        conn = _private()

        def shown(result: dict[str, object], flag: str = name, bit: object = value) -> None:
            result[flag] = bit

        _swap(conn, shown)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["broader_visibility"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_presence_gate (
            kind, delivers, readable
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
    for event_kind in (
        "room_presence",
        "room_object",
        "room_movement",
    ):
        seen = _store(conn, event_kind=event_kind)
        _quiet(seen)
    broader = _store(conn, event_room="room-b", broader_visibility=True)
    _quiet(broader)
    moderated = _store(conn, event_room="room-b", moderation_authority=True)
    _quiet(moderated)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ACCEPTED]


def test_a_different_delivers_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("presence_gate", 0, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("presence_gate", 1, 0)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_presence_gate
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "presence-gate-secret"
        result["presence_confirmed"] = False
        result["visibility_confirmed"] = False
        result["join_state"] = False
        result["event_kind"] = False
        result["confirmation_state"] = False
        result["participant_room"] = False
        result["event_room"] = False
        result["broader_visibility"] = False
        result["moderation_authority"] = False
        result["anonymous_observation"] = False
        result["holds_sol"] = False
        return result

    live.check_presence_gate = leaked
    try:
        created = _store(conn)
        broader = _store(conn, event_room="room-b", broader_visibility=True)
    finally:
        live.check_presence_gate = original
    assert created["kind"] == "presence_gate"
    assert created["delivers"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert broader["kind"] == "presence_gate"
    assert broader["stored"] is False
    assert _rows(conn) == [ACCEPTED]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "presence_gate" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_presence_gate SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_presence_gate")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ACCEPTED]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_presence_gate(  # type: ignore[misc]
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
        live.store_presence_gate(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
