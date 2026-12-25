"""A canonical-name claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_canonical_name as name_check  # noqa: E402
import sprawl_live_canonical_name as live  # noqa: E402


COLUMNS = [
    "kind",
    "canonical_name_key",
    "canonical_name_display",
    "name_is_proof",
    "readable",
]

MARK = ("canonical_name", "mark smith", "Mark Smith", 0, 1)
ALICE = ("canonical_name", "alice mercer", "Alice Mercer", 0, 1)
JOHN = ("canonical_name", "john carter", "John Carter", 0, 1)

_FIELDS = {
    "display": "Mark Smith",
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-canonical-name-")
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
    return live.store_canonical_name(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, canonical_name_key, canonical_name_display,
                name_is_proof, readable
            FROM live_canonical_name
            ORDER BY canonical_name_key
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


def _quiet(result: dict[str, object], display: str) -> None:
    assert result == {
        "kind": "canonical_name",
        "readable": True,
        "stored": False,
        "name_is_proof": False,
        "canonical_name_display": display,
        "canonical_name_key": display.lower(),
    }
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "canonical-name-secret" not in rendered
    assert "Alice2 Mercer" not in rendered
    assert "Alice_Mercer" not in rendered
    assert "Alice-Mercer" not in rendered


def _stays_off(dumped: str) -> None:
    assert "canonical-name-secret" not in dumped
    assert "Alice2 Mercer" not in dumped
    assert "Alice_Mercer" not in dumped
    assert "Alice-Mercer" not in dumped
    assert "Alice Beth Mercer" not in dumped
    assert "A1ice Mercer" not in dumped
    assert "Émile Durand" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "live_identity_registry" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_shape", display="Alice")
    _refuses(conn, "bad_shape", display="Alice Beth Mercer")
    _refuses(conn, "bad_shape", display="Alice-Mercer")
    _refuses(conn, "bad_shape", display="Alice  Mercer")
    _refuses(conn, "bad_shape", display="Alice2 Mercer")
    _refuses(conn, "bad_shape", display="A1ice Mercer")
    _refuses(conn, "bad_shape", display="Alice_Mercer")
    _refuses(conn, "bad_shape", display="Émile Durand")
    _refuses(conn, "bad_shape", display="")
    _refuses(conn, "bad_shape", display=" Alice Mercer")
    _refuses(conn, "bad_shape", display="Alice Mercer ")
    _refuses(conn, "bad_shape", display=None)
    _refuses(conn, "bad_shape", display=12)
    _refuses(conn, "bad_shape", display="canonical-name-secret")
    _refuses(conn, "dishonest_claim", holds_sol="yes")
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol=None)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_claim_records_the_name_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created, "Mark Smith")
    assert _tables(conn) == ["live_canonical_name"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_canonical_name)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert "sol" not in lowered
        assert "private" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, display="Mark Smith")
    _quiet(again, "Mark Smith")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "history_rewrite", display="mark smith")
    _refuses(conn, "history_rewrite", display="MaRk SmItH")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [MARK]
    alice = _store(conn, display="Alice Mercer")
    _quiet(alice, "Alice Mercer")
    john = _store(conn, display="John Carter")
    _quiet(john, "John Carter")
    before = _dump(conn)
    changes = conn.total_changes
    repeated = _store(conn, display="Alice Mercer")
    _quiet(repeated, "Alice Mercer")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ALICE, JOHN, MARK]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_canonical_name" in dumped
    assert "Mark Smith" in dumped
    assert "mark smith" in dumped
    assert "Alice Mercer" in dumped
    assert "John Carter" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_shape", display="canonical-name-secret")
    _refuses(conn, "bad_shape", display="Alice2 Mercer")
    _refuses(conn, "dishonest_claim", holds_sol="yes")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_canonical_name"
    ).fetchone()[0]
    assert count == 0
    assert "canonical-name-secret" not in before
    assert "Alice2 Mercer" not in before


def test_a_result_that_is_not_the_name_writes_nothing() -> None:
    original = live.check_canonical_name
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "name"
        return result

    live.check_canonical_name = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_canonical_name = original
    assert created["kind"] == "name"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_canonical_name
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_canonical_name = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_canonical_name = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_canonical_name
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_canonical_name = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_canonical_name = original
    assert _tables(conn) == []


def test_a_missing_display_is_history_rewrite() -> None:
    original = live.check_canonical_name
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["canonical_name_display"]
        return result

    live.check_canonical_name = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_canonical_name = original
    assert _tables(conn) == []


def test_a_display_that_is_not_a_string_is_history_rewrite() -> None:
    original = live.check_canonical_name
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["canonical_name_display"] = 1
        return result

    live.check_canonical_name = noisy
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_canonical_name = original
    assert _tables(conn) == []


def test_an_empty_display_is_history_rewrite() -> None:
    original = live.check_canonical_name
    conn = _private()

    def empty(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["canonical_name_display"] = ""
        result["canonical_name_key"] = ""
        return result

    live.check_canonical_name = empty
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_canonical_name = original
    assert _tables(conn) == []


def test_a_missing_key_is_history_rewrite() -> None:
    original = live.check_canonical_name
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["canonical_name_key"]
        return result

    live.check_canonical_name = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_canonical_name = original
    assert _tables(conn) == []


def test_a_key_that_is_not_a_string_is_history_rewrite() -> None:
    original = live.check_canonical_name
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["canonical_name_key"] = 1
        return result

    live.check_canonical_name = noisy
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_canonical_name = original
    assert _tables(conn) == []


def test_a_key_that_is_not_the_folded_display_is_history_rewrite() -> None:
    original = live.check_canonical_name
    conn = _private()

    def unfolded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["canonical_name_key"] = "other key"
        return result

    live.check_canonical_name = unfolded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_canonical_name = original
    assert _tables(conn) == []
    assert "other key" not in _dump(conn)


def test_a_missing_name_is_proof_bit_is_history_rewrite() -> None:
    original = live.check_canonical_name
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["name_is_proof"]
        return result

    live.check_canonical_name = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_canonical_name = original
    assert _tables(conn) == []


def test_a_name_is_proof_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    original = live.check_canonical_name
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["name_is_proof"] = 0
        return result

    live.check_canonical_name = noisy
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_canonical_name = original
    assert _tables(conn) == []


def test_a_name_used_as_proof_is_history_rewrite() -> None:
    original = live.check_canonical_name
    conn = _private()

    def proof(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["name_is_proof"] = True
        return result

    live.check_canonical_name = proof
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_canonical_name = original
    assert _tables(conn) == []


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_canonical_name
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_canonical_name = noisy
    try:
        created = _store(conn)
    finally:
        live.check_canonical_name = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_canonical_name
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_canonical_name = noisy
    try:
        created = _store(conn)
    finally:
        live.check_canonical_name = original
    assert created["readable"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_canonical_name
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_canonical_name = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_canonical_name = original
    assert _tables(conn) == []


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_canonical_name (
            kind, canonical_name_key, canonical_name_display,
            name_is_proof, readable
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_a_different_display_for_that_key_is_history_rewrite() -> None:
    conn = _private()
    planted = ("canonical_name", "mark smith", "mark smith", 0, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", display="Mark Smith")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_name_is_proof_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("canonical_name", "mark smith", "Mark Smith", 1, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("canonical_name", "mark smith", "Mark Smith", 0, 0)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_canonical_name
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "canonical-name-secret"
        return result

    live.check_canonical_name = leaked
    try:
        created = _store(conn)
    finally:
        live.check_canonical_name = original
    assert created["kind"] == "canonical_name"
    assert created["canonical_name_display"] == "Mark Smith"
    assert created["canonical_name_key"] == "mark smith"
    assert created["name_is_proof"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [MARK]
    dumped = _dump(conn)
    assert "canonical-name-secret" not in dumped
    assert "Mark Smith" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_canonical_name SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_canonical_name")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [MARK]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_canonical_name(  # type: ignore[misc]
            conn,
            "Mark Smith",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
