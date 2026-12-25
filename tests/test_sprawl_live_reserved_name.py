"""A reserved-name claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_reserved_name as name_check  # noqa: E402
import sprawl_live_reserved_name as live  # noqa: E402


COLUMNS = [
    "kind",
    "reserved",
    "authority_assigned",
    "name_is_proof",
    "readable",
]

ORDINARY = ("reserved_name", 0, 0, 0, 1)
ASSIGNED = ("reserved_name", 1, 1, 0, 1)

_FIELDS = {
    "first": "Alice",
    "last": "Mercer",
    "authority": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-reserved-name-")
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
    return live.store_reserved_name(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, reserved, authority_assigned, name_is_proof, readable
            FROM live_reserved_name
            ORDER BY reserved, authority_assigned
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except name_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    *,
    reserved: bool,
    authority_assigned: bool,
) -> None:
    assert result == {
        "kind": "reserved_name",
        "readable": True,
        "stored": False,
        "name_is_proof": False,
        "reserved": reserved,
        "authority_assigned": authority_assigned,
    }
    assert "first" not in result
    assert "last" not in result
    assert "authority" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "Kimmy" not in rendered
    assert "APIS" not in rendered
    assert "Chad" not in rendered
    assert "Steward" not in rendered
    assert "Alice" not in rendered
    assert "Mercer" not in rendered
    assert "reserved-name-secret" not in rendered
    assert "Reservednamesecret" not in rendered
    assert "Ordinarylast" not in rendered


def _stays_off(dumped: str) -> None:
    assert "Kimmy" not in dumped
    assert "APIS" not in dumped
    assert "Apis" not in dumped
    assert "Chad" not in dumped
    assert "Steward" not in dumped
    assert "STEWARD" not in dumped
    assert "Alice" not in dumped
    assert "Mercer" not in dumped
    assert "John" not in dumped
    assert "Carter" not in dumped
    assert "reserved-name-secret" not in dumped
    assert "Reservednamesecret" not in dumped
    assert "Ordinarylast" not in dumped
    assert "Alice1" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "live_canonical_name" not in dumped
    assert "live_identity_registry" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "reserved", first="Kimmy", last="Mercer")
    _refuses(conn, "reserved", first="Chad", last="Mercer")
    _refuses(conn, "reserved", first="Alice", last="APIS")
    _refuses(conn, "reserved", first="Alice", last="Steward")
    _refuses(conn, "reserved", first="kimmy", last="Mercer")
    _refuses(conn, "reserved", first="KIMMY", last="Mercer")
    _refuses(conn, "reserved", first="cHaD", last="Mercer")
    _refuses(conn, "reserved", first="Alice", last="apis")
    _refuses(conn, "reserved", first="Alice", last="Apis")
    _refuses(conn, "reserved", first="Alice", last="steward")
    _refuses(conn, "reserved", first="Alice", last="STEWARD")
    _refuses(conn, "reserved", first="Kimmy", last="Reservednamesecret")
    _refuses(conn, "bad_shape", first="", last="Mercer")
    _refuses(conn, "bad_shape", first="Alice", last="")
    _refuses(conn, "bad_shape", first="", last="")
    _refuses(conn, "bad_shape", first="Alice1", last="Mercer")
    _refuses(conn, "bad_shape", first="Alice", last="Mercer2")
    _refuses(conn, "bad_shape", first="Ali ce", last="Mercer")
    _refuses(conn, "bad_shape", first="Alice", last="Mer-cer")
    _refuses(conn, "bad_shape", first=None, last="Mercer")
    _refuses(conn, "bad_shape", first="Alice", last=None)
    _refuses(conn, "bad_shape", first=1, last="Mercer")
    _refuses(conn, "bad_shape", first="reserved-name-secret", last="Mercer")
    _refuses(conn, "dishonest_claim", authority="yes")
    _refuses(conn, "dishonest_claim", authority=1)
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", holds_sol="true")
    _refuses(conn, "dishonest_claim", writes_balance=None)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "dishonest_claim", routes_sol=1)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_claim_records_the_reservation_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created, reserved=False, authority_assigned=False)
    assert _tables(conn) == ["live_reserved_name"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_reserved_name)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "first" not in lowered
        assert "last" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert "sol" not in lowered
        assert "private" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, first="John", last="Carter")
    _quiet(again, reserved=False, authority_assigned=False)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    flagged = _store(conn, authority=True)
    _quiet(flagged, reserved=False, authority_assigned=False)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    folded = _store(conn, first="alice", last="mercer")
    _quiet(folded, reserved=False, authority_assigned=False)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ORDINARY]
    assigned = _store(conn, first="Kimmy", last="APIS", authority=True)
    _quiet(assigned, reserved=True, authority_assigned=True)
    before = _dump(conn)
    changes = conn.total_changes
    other = _store(conn, first="Chad", last="Steward", authority=True)
    _quiet(other, reserved=True, authority_assigned=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    varied = _store(conn, first="KIMMY", last="steward", authority=True)
    _quiet(varied, reserved=True, authority_assigned=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ORDINARY, ASSIGNED]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_reserved_name" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "reserved", first="Kimmy", last="Reservednamesecret")
    _refuses(conn, "bad_shape", first="reserved-name-secret", last="Mercer")
    _refuses(conn, "bad_shape", first="Alice1", last="Mercer")
    _refuses(conn, "dishonest_claim", authority="yes")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_reserved_name"
    ).fetchone()[0]
    assert count == 0
    assert "Reservednamesecret" not in before
    assert "reserved-name-secret" not in before
    assert "Kimmy" not in before
    assert "Alice1" not in before


def test_a_result_that_is_not_the_reservation_writes_nothing() -> None:
    original = live.check_reserved_name
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "name"
        return result

    live.check_reserved_name = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_reserved_name = original
    assert created["kind"] == "name"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_reserved_name
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_reserved_name = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_reserved_name = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_reserved_name
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_reserved_name = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_reserved_name = original
    assert _tables(conn) == []


def test_a_missing_reserved_bit_is_history_rewrite() -> None:
    original = live.check_reserved_name
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["reserved"]
        return result

    live.check_reserved_name = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_reserved_name = original
    assert _tables(conn) == []


def test_a_reserved_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    original = live.check_reserved_name
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["reserved"] = 0
        return result

    live.check_reserved_name = noisy
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_reserved_name = original
    assert _tables(conn) == []


def test_a_missing_authority_assigned_bit_is_history_rewrite() -> None:
    original = live.check_reserved_name
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["authority_assigned"]
        return result

    live.check_reserved_name = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_reserved_name = original
    assert _tables(conn) == []


def test_an_authority_assigned_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    original = live.check_reserved_name
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["authority_assigned"] = 1
        return result

    live.check_reserved_name = noisy
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_reserved_name = original
    assert _tables(conn) == []


def test_authority_assigned_without_the_reserved_bit_is_history_rewrite() -> None:
    original = live.check_reserved_name
    conn = _private()

    def assigned(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["reserved"] = False
        result["authority_assigned"] = True
        return result

    live.check_reserved_name = assigned
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_reserved_name = original
    assert _tables(conn) == []


def test_a_reserved_bit_without_authority_assigned_is_history_rewrite() -> None:
    original = live.check_reserved_name
    conn = _private()

    def open_reserved(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["reserved"] = True
        result["authority_assigned"] = False
        return result

    live.check_reserved_name = open_reserved
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_reserved_name = original
    assert _tables(conn) == []


def test_a_missing_name_is_proof_bit_is_history_rewrite() -> None:
    original = live.check_reserved_name
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["name_is_proof"]
        return result

    live.check_reserved_name = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_reserved_name = original
    assert _tables(conn) == []


def test_a_name_is_proof_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    original = live.check_reserved_name
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["name_is_proof"] = 0
        return result

    live.check_reserved_name = noisy
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_reserved_name = original
    assert _tables(conn) == []


def test_a_name_used_as_proof_is_history_rewrite() -> None:
    original = live.check_reserved_name
    conn = _private()

    def proof(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["name_is_proof"] = True
        return result

    live.check_reserved_name = proof
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_reserved_name = original
    assert _tables(conn) == []


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_reserved_name
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_reserved_name = noisy
    try:
        created = _store(conn)
    finally:
        live.check_reserved_name = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_reserved_name
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_reserved_name = noisy
    try:
        created = _store(conn)
    finally:
        live.check_reserved_name = original
    assert created["readable"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_reserved_name
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_reserved_name = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_reserved_name = original
    assert _tables(conn) == []


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_reserved_name (
            kind, reserved, authority_assigned, name_is_proof, readable
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_a_different_name_is_proof_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("reserved_name", 0, 0, 1, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("reserved_name", 1, 1, 0, 0)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(
        conn,
        "history_rewrite",
        first="Kimmy",
        last="APIS",
        authority=True,
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]
    assert "Kimmy" not in before
    assert "APIS" not in before


def test_a_leaked_name_stays_off_the_row() -> None:
    original = live.check_reserved_name
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["first"] = "reserved-name-secret"
        result["last"] = "Ordinarylast"
        result["authority"] = True
        return result

    live.check_reserved_name = leaked
    try:
        created = _store(conn, first="Ordinarylast", last="Reservednamesecret")
    finally:
        live.check_reserved_name = original
    assert created["kind"] == "reserved_name"
    assert created["reserved"] is False
    assert created["authority_assigned"] is False
    assert created["name_is_proof"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [ORDINARY]
    dumped = _dump(conn)
    assert "reserved-name-secret" not in dumped
    assert "Ordinarylast" not in dumped
    assert "Reservednamesecret" not in dumped
    assert "authority" not in [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_reserved_name)")
        if row[1] != "authority_assigned"
    ]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_reserved_name SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_reserved_name")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ORDINARY]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_reserved_name(  # type: ignore[misc]
            conn,
            "Alice",
            "Mercer",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
