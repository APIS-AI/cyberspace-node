"""An outer relay envelope is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_relay_outer as live  # noqa: E402
import sprawl_relay_outer as outer  # noqa: E402


COLUMNS = [
    "relay_session_id",
    "destination_node_id",
    "forwarded",
    "inner_opaque",
    "readable",
]

SEEN = ("sess-outer-1", "node-outer-1", 0, 1, 1)
OTHER_DEST = ("sess-outer-1", "node-outer-2", 0, 1, 1)
OTHER_SESS = ("sess-outer-2", "node-outer-1", 0, 1, 1)

_FIELDS = {
    "relay_session_id": "sess-outer-1",
    "destination_node_id": "node-outer-1",
    "ttl": "ttl-outer-secret",
    "nonce": "nonce-outer-secret",
    "byte_count": 128,
    "expired": False,
    "replayed": False,
    "malformed": False,
    "decrypt_required": False,
    "identity_id": None,
    "room_id": None,
    "dm_target": None,
    "plaintext": None,
    "inner_opaque": True,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-relay-outer-")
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
    return live.store_relay_outer(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT relay_session_id, destination_node_id, forwarded,
                   inner_opaque, readable
            FROM live_relay_outer
            ORDER BY relay_session_id, destination_node_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except outer.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    session: str = "sess-outer-1",
    destination: str = "node-outer-1",
) -> None:
    assert result == {
        "kind": "relay_outer",
        "readable": True,
        "stored": False,
        "forwarded": False,
        "inner_opaque": True,
        "relay_session_id": session,
        "destination_node_id": destination,
    }
    rendered = repr(result)
    assert "ttl-outer-secret" not in rendered
    assert "ttl-outer-again" not in rendered
    assert "nonce-outer-secret" not in rendered
    assert "nonce-outer-again" not in rendered
    assert "plain-outer-secret" not in rendered
    assert "identity-outer-secret" not in rendered
    assert "room-outer-secret" not in rendered
    assert "dm-outer-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "ttl-outer-secret" not in dumped
    assert "ttl-outer-again" not in dumped
    assert "nonce-outer-secret" not in dumped
    assert "nonce-outer-again" not in dumped
    assert "plain-outer-secret" not in dumped
    assert "plain-outer-again" not in dumped
    assert "identity-outer-secret" not in dumped
    assert "room-outer-secret" not in dumped
    assert "dm-outer-secret" not in dumped
    assert "leaked-ttl" not in dumped
    assert "leaked-nonce" not in dumped
    assert "leaked-plain" not in dumped
    assert "leaked-identity" not in dumped
    assert "ttl" not in dumped
    assert "nonce" not in dumped
    assert "plaintext" not in dumped
    assert "identity_id" not in dumped
    assert "room_id" not in dumped
    assert "dm_target" not in dumped
    assert "byte_count" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_relay_receipt" not in dumped
    assert "participant_positions" not in dumped


def test_an_outer_envelope_records_the_route_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_relay_outer"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_relay_outer)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "ttl" not in lowered
        assert "nonce" not in lowered
        assert "byte" not in lowered
        assert "plain" not in lowered
        assert "identity" not in lowered
        assert "room" not in lowered
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "signature" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        ttl="ttl-outer-again",
        nonce="nonce-outer-again",
        byte_count=0,
        decrypt_required=True,
        identity_id="",
        room_id="",
        dm_target="",
        plaintext="",
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    capped = _store(conn, byte_count=65536, nonce="nonce-outer-again")
    _quiet(capped)
    assert _dump(conn) == before
    other_dest = _store(conn, destination_node_id="node-outer-2")
    _quiet(other_dest, destination="node-outer-2")
    before = _dump(conn)
    changes = conn.total_changes
    other_dest_again = _store(
        conn,
        destination_node_id="node-outer-2",
        ttl="ttl-outer-again",
        nonce="nonce-outer-again",
    )
    _quiet(other_dest_again, destination="node-outer-2")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    other_sess = _store(conn, relay_session_id="sess-outer-2")
    _quiet(other_sess, session="sess-outer-2")
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "field_missing", relay_session_id="")
    _refuses(conn, "field_missing", destination_node_id="")
    _refuses(conn, "field_missing", ttl="")
    _refuses(conn, "field_missing", nonce=None)
    _refuses(conn, "bad_count", byte_count=-1)
    _refuses(conn, "bad_count", byte_count=True)
    _refuses(conn, "bad_count", byte_count=None)
    _refuses(conn, "size_cap", byte_count=65537)
    _refuses(conn, "expired", expired=True)
    _refuses(conn, "replay", replayed=True)
    _refuses(conn, "malformed", malformed=True)
    _refuses(conn, "decrypt_before_reject", malformed=True, decrypt_required=True)
    _refuses(conn, "inner_visible", identity_id="identity-outer-secret")
    _refuses(conn, "inner_visible", room_id="room-outer-secret")
    _refuses(conn, "inner_visible", dm_target="dm-outer-secret")
    _refuses(conn, "inner_visible", plaintext="plain-outer-secret")
    _refuses(conn, "not_opaque", inner_opaque=False)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [SEEN, OTHER_DEST, OTHER_SESS]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "sess-outer-1" in dumped
    assert "sess-outer-2" in dumped
    assert "node-outer-1" in dumped
    assert "node-outer-2" in dumped
    assert "live_relay_outer" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("field_missing", {"relay_session_id": ""}),
        ("field_missing", {"relay_session_id": None}),
        ("field_missing", {"destination_node_id": ""}),
        ("field_missing", {"ttl": ""}),
        ("field_missing", {"nonce": ""}),
        ("field_missing", {"nonce": None}),
        ("bad_count", {"byte_count": -1}),
        ("bad_count", {"byte_count": False}),
        ("bad_count", {"byte_count": "12"}),
        ("size_cap", {"byte_count": 65537}),
        ("expired", {"expired": True}),
        ("replay", {"replayed": True}),
        ("malformed", {"malformed": True}),
        ("decrypt_before_reject", {"malformed": True, "decrypt_required": True}),
        ("inner_visible", {"plaintext": "plain-outer-secret"}),
        ("inner_visible", {"identity_id": "identity-outer-secret"}),
        ("not_opaque", {"inner_opaque": False}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "field_missing", ttl=None)
    _refuses(conn, "size_cap", byte_count=65537)
    _refuses(conn, "inner_visible", room_id="room-outer-secret")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_relay_outer").fetchone()[0]
    assert count == 0
    assert "nonce-outer-secret" not in before
    assert "plain-outer-secret" not in before


def test_a_result_that_is_not_an_outer_envelope_writes_nothing() -> None:
    original = live.check_relay_outer
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "outer"
        return result

    live.check_relay_outer = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_relay_outer = original
    assert created["kind"] == "outer"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_relay_outer
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_relay_outer = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_outer = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_relay_outer
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_relay_outer = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_outer = original
    assert _tables(conn) == []


def test_a_forwarded_result_is_history_rewrite() -> None:
    original = live.check_relay_outer
    conn = _private()

    def forwarded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["forwarded"] = True
        return result

    live.check_relay_outer = forwarded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_outer = original
    assert _tables(conn) == []


def test_a_visible_inner_result_is_history_rewrite() -> None:
    original = live.check_relay_outer
    conn = _private()

    def visible(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["inner_opaque"] = False
        return result

    live.check_relay_outer = visible
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_outer = original
    assert _tables(conn) == []


def test_a_missing_session_is_history_rewrite() -> None:
    original = live.check_relay_outer
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["relay_session_id"]
        return result

    live.check_relay_outer = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_outer = original
    assert _tables(conn) == []


def test_a_missing_destination_is_history_rewrite() -> None:
    original = live.check_relay_outer
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["destination_node_id"] = ""
        return result

    live.check_relay_outer = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_outer = original
    assert _tables(conn) == []


def test_a_result_that_is_not_quiet_writes_nothing() -> None:
    original = live.check_relay_outer
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["forwarded"] = "no"
        return result

    live.check_relay_outer = noisy
    try:
        created = _store(conn)
    finally:
        live.check_relay_outer = original
    assert created["forwarded"] == "no"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_relay_outer
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_relay_outer = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_outer = original
    assert _tables(conn) == []


def test_a_different_forwarded_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_relay_outer (
            relay_session_id, destination_node_id, forwarded,
            inner_opaque, readable
        ) VALUES ('sess-outer-1', 'node-outer-1', 1, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("sess-outer-1", "node-outer-1", 1, 1, 1)]


def test_a_different_opaque_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_relay_outer (
            relay_session_id, destination_node_id, forwarded,
            inner_opaque, readable
        ) VALUES ('sess-outer-1', 'node-outer-1', 0, 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("sess-outer-1", "node-outer-1", 0, 0, 1)]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_relay_outer (
            relay_session_id, destination_node_id, forwarded,
            inner_opaque, readable
        ) VALUES ('sess-outer-1', 'node-outer-1', 0, 1, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("sess-outer-1", "node-outer-1", 0, 1, 0)]


def test_a_leaked_record_stays_off_the_row() -> None:
    original = live.check_relay_outer
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["ttl"] = "leaked-ttl"
        result["nonce"] = "leaked-nonce"
        result["plaintext"] = "leaked-plain"
        result["identity_id"] = "leaked-identity"
        result["byte_count"] = 128
        return result

    live.check_relay_outer = leaked
    try:
        created = _store(conn)
    finally:
        live.check_relay_outer = original
    assert created["kind"] == "relay_outer"
    assert _rows(conn) == [SEEN]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_relay_outer SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_relay_outer")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [SEEN]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_relay_outer(conn, "sess-outer-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
