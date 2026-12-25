"""A registry-boundary claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_registry_boundary as live  # noqa: E402
import sprawl_registry_boundary as boundary_check  # noqa: E402


COLUMNS = [
    "kind",
    "issues_login",
    "names_are_proof",
    "standalone",
    "readable",
]

ACCEPTED = ("registry_boundary", 0, 0, 1, 1)

_FIELDS = {
    "issues_session_token": False,
    "tracks_room_membership": False,
    "routes_messages": False,
    "runs_plugins": False,
    "tracks_world_location": False,
    "private_key_local": True,
    "names_are_proof": False,
    "requires_klaw": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-registry-boundary-")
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
    return live.store_registry_boundary(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, issues_login, names_are_proof, standalone, readable
            FROM live_registry_boundary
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
        "kind": "registry_boundary",
        "readable": True,
        "stored": False,
        "issues_login": False,
        "names_are_proof": False,
        "standalone": True,
    }
    assert "issues_session_token" not in result
    assert "tracks_room_membership" not in result
    assert "routes_messages" not in result
    assert "runs_plugins" not in result
    assert "tracks_world_location" not in result
    assert "private_key_local" not in result
    assert "requires_klaw" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "registry-boundary-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "issues_session_token" not in dumped
    assert "tracks_room_membership" not in dumped
    assert "routes_messages" not in dumped
    assert "runs_plugins" not in dumped
    assert "tracks_world_location" not in dumped
    assert "private_key_local" not in dumped
    assert "requires_klaw" not in dumped
    assert "registry-boundary-secret" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "live_surname_catalog_entry" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "session_token", issues_session_token=True)
    _refuses(conn, "room_membership", tracks_room_membership=True)
    _refuses(conn, "routes_messages", routes_messages=True)
    _refuses(conn, "runs_plugins", runs_plugins=True)
    _refuses(conn, "world_location", tracks_world_location=True)
    _refuses(conn, "private_key", private_key_local=False)
    _refuses(conn, "name_as_proof", names_are_proof=True)
    _refuses(conn, "requires_klaw", requires_klaw=True)
    _refuses(conn, "dishonest_claim", issues_session_token="yes")
    _refuses(conn, "dishonest_claim", tracks_room_membership=1)
    _refuses(conn, "dishonest_claim", routes_messages=None)
    _refuses(conn, "dishonest_claim", runs_plugins=0)
    _refuses(conn, "dishonest_claim", tracks_world_location="no")
    _refuses(conn, "dishonest_claim", private_key_local=None)
    _refuses(conn, "dishonest_claim", names_are_proof=1)
    _refuses(conn, "dishonest_claim", requires_klaw="yes")
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_claim_records_the_boundary_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_registry_boundary"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_registry_boundary)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "session" not in lowered
        assert "room" not in lowered
        assert "plugin" not in lowered
        assert "location" not in lowered
        assert "private" not in lowered
        assert "klaw" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert "sol" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    bare = live.store_registry_boundary(conn)
    _quiet(bare)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ACCEPTED]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_registry_boundary" in dumped
    assert "registry_boundary" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "session_token", issues_session_token=True)
    _refuses(conn, "room_membership", tracks_room_membership=True)
    _refuses(conn, "routes_messages", routes_messages=True)
    _refuses(conn, "runs_plugins", runs_plugins=True)
    _refuses(conn, "world_location", tracks_world_location=True)
    _refuses(conn, "private_key", private_key_local=False)
    _refuses(conn, "name_as_proof", names_are_proof=True)
    _refuses(conn, "requires_klaw", requires_klaw=True)
    _refuses(conn, "dishonest_claim", private_key_local=None)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_registry_boundary"
    ).fetchone()[0]
    assert count == 0


def test_a_result_that_is_not_the_boundary_writes_nothing() -> None:
    original = live.check_registry_boundary
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "boundary"
        return result

    live.check_registry_boundary = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_registry_boundary = original
    assert created["kind"] == "boundary"
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_registry_boundary

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_registry_boundary = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_registry_boundary = original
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


def test_a_login_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def login(result: dict[str, object]) -> None:
        result["issues_login"] = True

    _swap(conn, login)


def test_a_missing_login_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["issues_login"]

    _swap(conn, missing)


def test_a_login_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["issues_login"] = 0

    _swap(conn, noisy)


def test_a_name_used_as_proof_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def proof(result: dict[str, object]) -> None:
        result["names_are_proof"] = True

    _swap(conn, proof)


def test_a_missing_name_is_proof_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["names_are_proof"]

    _swap(conn, missing)


def test_a_name_is_proof_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["names_are_proof"] = 0

    _swap(conn, noisy)


def test_a_boundary_that_does_not_stand_alone_is_history_rewrite() -> None:
    conn = _private()

    def joined(result: dict[str, object]) -> None:
        result["standalone"] = False

    _swap(conn, joined)


def test_a_missing_standalone_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["standalone"]

    _swap(conn, missing)


def test_a_standalone_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["standalone"] = 1

    _swap(conn, noisy)


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_registry_boundary
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_registry_boundary = noisy
    try:
        created = _store(conn)
    finally:
        live.check_registry_boundary = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_registry_boundary
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_registry_boundary = noisy
    try:
        created = _store(conn)
    finally:
        live.check_registry_boundary = original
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


def test_a_session_token_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def issued(result: dict[str, object]) -> None:
        result["issues_session_token"] = True

    _swap(conn, issued)


def test_a_room_membership_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def tracked(result: dict[str, object]) -> None:
        result["tracks_room_membership"] = True

    _swap(conn, tracked)


def test_a_routed_message_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def routed(result: dict[str, object]) -> None:
        result["routes_messages"] = True

    _swap(conn, routed)


def test_a_plugin_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def running(result: dict[str, object]) -> None:
        result["runs_plugins"] = True

    _swap(conn, running)


def test_a_world_location_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def located(result: dict[str, object]) -> None:
        result["tracks_world_location"] = True

    _swap(conn, located)


def test_a_required_klaw_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def required(result: dict[str, object]) -> None:
        result["requires_klaw"] = True

    _swap(conn, required)


def test_a_private_key_that_is_not_local_is_history_rewrite() -> None:
    conn = _private()

    def remote(result: dict[str, object]) -> None:
        result["private_key_local"] = False

    _swap(conn, remote)


def test_a_private_key_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["private_key_local"] = 1

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_registry_boundary (
            kind, issues_login, names_are_proof, standalone, readable
        ) VALUES (?, ?, ?, ?, ?)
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
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ACCEPTED]


def test_a_different_login_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("registry_boundary", 1, 0, 1, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_name_is_proof_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("registry_boundary", 0, 1, 1, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_standalone_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("registry_boundary", 0, 0, 0, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("registry_boundary", 0, 0, 1, 0)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_registry_boundary
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "registry-boundary-secret"
        result["issues_session_token"] = False
        result["private_key_local"] = True
        result["requires_klaw"] = False
        result["holds_sol"] = False
        return result

    live.check_registry_boundary = leaked
    try:
        created = _store(conn)
    finally:
        live.check_registry_boundary = original
    assert created["kind"] == "registry_boundary"
    assert created["issues_login"] is False
    assert created["names_are_proof"] is False
    assert created["standalone"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [ACCEPTED]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "registry_boundary" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_registry_boundary SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_registry_boundary")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ACCEPTED]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_registry_boundary(  # type: ignore[misc]
            conn,
            False,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
