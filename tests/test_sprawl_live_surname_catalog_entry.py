"""A surname-catalog claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_surname_catalog_entry as catalog_check  # noqa: E402
import sprawl_live_surname_catalog_entry as live  # noqa: E402


COLUMNS = [
    "kind",
    "surname_id",
    "readable",
    "available_for_new",
    "is_balance",
    "existing_claim_stays",
]

PUBLIC = (
    "surname_catalog_entry",
    "surname-1",
    1,
    1,
    0,
    0,
)
RETIRED = (
    "surname_catalog_entry",
    "surname-2",
    1,
    0,
    0,
    1,
)
PREMIUM = (
    "surname_catalog_entry",
    "surname-3",
    1,
    0,
    0,
    0,
)

_FIELDS = {
    "surname_id": "surname-1",
    "surname_display": "Smith",
    "surname_key": "smith",
    "availability_mode": "public",
    "claims_new_registration": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-surname-catalog-")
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
    return live.store_surname_catalog_entry(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, surname_id, readable, available_for_new, is_balance,
                existing_claim_stays
            FROM live_surname_catalog_entry
            ORDER BY surname_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except catalog_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    surname_id: str,
    available: bool,
    existing: bool,
) -> None:
    assert result == {
        "kind": "surname_catalog_entry",
        "readable": True,
        "stored": False,
        "surname_id": surname_id,
        "available_for_new": available,
        "is_balance": False,
        "existing_claim_stays": existing,
    }
    assert "surname_display" not in result
    assert "surname_key" not in result
    assert "availability_mode" not in result
    assert "issued_to_identity_id" not in result
    assert "claims_new_registration" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "surname-catalog-secret" not in rendered
    assert "Smith" not in rendered
    assert "Jones" not in rendered
    assert "Mercer" not in rendered
    assert "issued-surname-secret" not in rendered
    assert "issued-other-secret" not in rendered
    assert "public" not in rendered
    assert "reserved" not in rendered
    assert "premium" not in rendered
    assert "retired" not in rendered


def _stays_off(dumped: str) -> None:
    assert "surname-catalog-secret" not in dumped
    assert "Smith" not in dumped
    assert "smith" not in dumped
    assert "Jones" not in dumped
    assert "jones" not in dumped
    assert "Mercer" not in dumped
    assert "Van Smith" not in dumped
    assert "Smith2" not in dumped
    assert "Smith-Jones" not in dumped
    assert "J\u00f6se" not in dumped
    assert "issued-surname-secret" not in dumped
    assert "issued-other-secret" not in dumped
    assert "identity-9" not in dumped
    assert "public" not in dumped
    assert "reserved" not in dumped
    assert "premium" not in dumped
    assert "retired" not in dumped
    assert "claims_new_registration" not in dumped
    assert "surname_display" not in dumped
    assert "surname_key" not in dumped
    assert "availability_mode" not in dumped
    assert "issued_to_identity_id" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "live_canonical_name" not in dumped
    assert "live_reserved_name" not in dumped
    assert "live_surname_overlay" not in dumped
    assert "live_display_label" not in dumped
    assert "live_badge_display" not in dumped
    assert "live_name_registration" not in dumped
    assert "live_canonical_identity_record" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_surname", surname_id="")
    _refuses(conn, "bad_surname", surname_id=None)
    _refuses(conn, "bad_surname", surname_id=1)
    _refuses(conn, "bad_display", surname_display="")
    _refuses(conn, "bad_display", surname_display=None)
    _refuses(conn, "bad_display", surname_display="Van Smith")
    _refuses(conn, "bad_display", surname_display="Smith2")
    _refuses(conn, "bad_display", surname_display="Smith-Jones")
    _refuses(conn, "bad_display", surname_display="J\u00f6se")
    _refuses(conn, "bad_display", surname_display="surname-catalog-secret")
    _refuses(conn, "bad_key", surname_key="Smith")
    _refuses(conn, "bad_key", surname_key="smyth")
    _refuses(conn, "bad_key", surname_key=None)
    _refuses(conn, "bad_availability", availability_mode="open")
    _refuses(conn, "bad_availability", availability_mode="")
    _refuses(conn, "bad_availability", availability_mode=None)
    _refuses(conn, "bad_issued", issued_to_identity_id="")
    _refuses(conn, "bad_issued", issued_to_identity_id=9)
    _refuses(
        conn,
        "not_public",
        availability_mode="reserved",
        claims_new_registration=True,
    )
    _refuses(
        conn,
        "not_public",
        availability_mode="premium",
        claims_new_registration=True,
    )
    _refuses(
        conn,
        "not_public",
        availability_mode="retired",
        claims_new_registration=True,
        issued_to_identity_id="identity-9",
    )
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance="no")
    _refuses(conn, "dishonest_claim", routes_sol=None)
    _refuses(conn, "dishonest_claim", claims_new_registration="yes")
    _refuses(conn, "holds_sol", availability_mode="premium", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_claim_records_the_surname_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created, "surname-1", True, False)
    assert _tables(conn) == ["live_surname_catalog_entry"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_surname_catalog_entry)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "sol" not in lowered
        assert "private" not in lowered
        assert "display" not in lowered
        assert "availability" not in lowered
        assert "issued" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again, "surname-1", True, False)
    claimed = _store(conn, claims_new_registration=True)
    _quiet(claimed, "surname-1", True, False)
    renamed = _store(
        conn,
        surname_display="Jones",
        surname_key="jones",
    )
    _quiet(renamed, "surname-1", True, False)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert "Smith" not in before
    assert "Jones" not in before
    _refuses(conn, "history_rewrite", availability_mode="reserved")
    _refuses(conn, "history_rewrite", availability_mode="premium")
    _refuses(conn, "history_rewrite", availability_mode="retired")
    _refuses(
        conn,
        "history_rewrite",
        issued_to_identity_id="issued-surname-secret",
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PUBLIC]
    retired = _store(
        conn,
        surname_id="surname-2",
        surname_display="Mercer",
        surname_key="mercer",
        availability_mode="retired",
        issued_to_identity_id="issued-surname-secret",
    )
    _quiet(retired, "surname-2", False, True)
    premium = _store(
        conn,
        surname_id="surname-3",
        surname_display="Jones",
        surname_key="jones",
        availability_mode="premium",
    )
    _quiet(premium, "surname-3", False, False)
    before = _dump(conn)
    changes = conn.total_changes
    kept_issued = _store(
        conn,
        surname_id="surname-2",
        surname_display="Mercer",
        surname_key="mercer",
        availability_mode="retired",
        issued_to_identity_id="issued-other-secret",
    )
    _quiet(kept_issued, "surname-2", False, True)
    kept_mode = _store(
        conn,
        surname_id="surname-3",
        surname_display="Jones",
        surname_key="jones",
        availability_mode="reserved",
    )
    _quiet(kept_mode, "surname-3", False, False)
    _refuses(
        conn,
        "history_rewrite",
        surname_id="surname-2",
        surname_display="Mercer",
        surname_key="mercer",
        availability_mode="retired",
    )
    _refuses(
        conn,
        "history_rewrite",
        surname_id="surname-3",
        surname_display="Jones",
        surname_key="jones",
        availability_mode="public",
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PUBLIC, RETIRED, PREMIUM]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_surname_catalog_entry" in dumped
    assert "surname-1" in dumped
    assert "surname-2" in dumped
    assert "surname-3" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "surname-1" not in dumped
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_display", surname_display="surname-catalog-secret")
    _refuses(conn, "bad_surname", surname_id="")
    _refuses(conn, "bad_key", surname_key="Smith")
    _refuses(conn, "bad_availability", availability_mode="open")
    _refuses(conn, "bad_issued", issued_to_identity_id="")
    _refuses(
        conn,
        "not_public",
        availability_mode="reserved",
        claims_new_registration=True,
    )
    _refuses(conn, "dishonest_claim", holds_sol="yes")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_surname_catalog_entry"
    ).fetchone()[0]
    assert count == 0
    assert "surname-catalog-secret" not in before
    assert "Smith" not in before


def test_a_result_that_is_not_the_catalog_writes_nothing() -> None:
    original = live.check_surname_catalog_entry
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "catalog"
        return result

    live.check_surname_catalog_entry = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_surname_catalog_entry = original
    assert created["kind"] == "catalog"
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_surname_catalog_entry

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_surname_catalog_entry = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_surname_catalog_entry = original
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


def test_a_missing_surname_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["surname_id"]

    _swap(conn, missing)


def test_a_surname_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["surname_id"] = 1

    _swap(conn, noisy)


def test_an_empty_surname_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["surname_id"] = ""

    _swap(conn, empty)


def test_a_missing_available_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["available_for_new"]

    _swap(conn, missing)


def test_an_available_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["available_for_new"] = 1

    _swap(conn, noisy)


def test_a_missing_existing_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["existing_claim_stays"]

    _swap(conn, missing)


def test_an_existing_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["existing_claim_stays"] = 0

    _swap(conn, noisy)


def test_a_missing_balance_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["is_balance"]

    _swap(conn, missing)


def test_a_balance_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["is_balance"] = 0

    _swap(conn, noisy)


def test_a_balance_bit_that_is_true_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["is_balance"] = True

    _swap(conn, funded)


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_surname_catalog_entry
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_surname_catalog_entry = noisy
    try:
        created = _store(conn)
    finally:
        live.check_surname_catalog_entry = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_surname_catalog_entry
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_surname_catalog_entry = noisy
    try:
        created = _store(conn)
    finally:
        live.check_surname_catalog_entry = original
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


def test_a_new_registration_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def claimed(result: dict[str, object]) -> None:
        result["claims_new_registration"] = True

    _swap(conn, claimed)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_surname_catalog_entry (
            kind, surname_id, readable, available_for_new, is_balance,
            existing_claim_stays
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PUBLIC)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again, "surname-1", True, False)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PUBLIC]
    assert "Smith" not in before


def test_a_different_available_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "surname_catalog_entry",
        "surname-1",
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


def test_a_different_existing_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "surname_catalog_entry",
        "surname-1",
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


def test_a_different_balance_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "surname_catalog_entry",
        "surname-1",
        1,
        1,
        1,
        0,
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
        "surname_catalog_entry",
        "surname-1",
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


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_surname_catalog_entry
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "surname-catalog-secret"
        result["surname_display"] = "Smith"
        result["surname_key"] = "smith"
        result["availability_mode"] = "public"
        result["issued_to_identity_id"] = "issued-surname-secret"
        result["claims_new_registration"] = False
        result["holds_sol"] = False
        return result

    live.check_surname_catalog_entry = leaked
    try:
        created = _store(conn)
    finally:
        live.check_surname_catalog_entry = original
    assert created["kind"] == "surname_catalog_entry"
    assert created["surname_id"] == "surname-1"
    assert created["available_for_new"] is True
    assert created["existing_claim_stays"] is False
    assert created["is_balance"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PUBLIC]
    dumped = _dump(conn)
    assert "surname-catalog-secret" not in dumped
    assert "Smith" not in dumped
    assert "smith" not in dumped
    assert "issued-surname-secret" not in dumped
    assert "public" not in dumped
    assert "claims_new_registration" not in dumped
    assert "surname-1" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_surname_catalog_entry SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_surname_catalog_entry")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PUBLIC]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_surname_catalog_entry(  # type: ignore[misc]
            conn,
            "surname-1",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
