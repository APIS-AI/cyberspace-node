"""A name-registration claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_name_registration as registration_check  # noqa: E402
import sprawl_live_name_registration as live  # noqa: E402


COLUMNS = [
    "kind",
    "canonical_name_key",
    "canonical_name_display",
    "name_is_proof",
    "readable",
    "registered",
    "is_rename",
]

ALICE = (
    "name_registration",
    "alice mercer",
    "Alice Mercer",
    0,
    1,
    0,
    0,
)
ADA = (
    "name_registration",
    "ada lovelace",
    "Ada Lovelace",
    0,
    1,
    0,
    1,
)
KIMMY = (
    "name_registration",
    "kimmy mercer",
    "Kimmy Mercer",
    0,
    1,
    0,
    0,
)

_FIELDS = {
    "display": "Alice Mercer",
    "authority": False,
    "surname_in_catalog": True,
    "already_taken": False,
    "is_rename": False,
    "filter_enforced": False,
    "client_filter_authoritative": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-name-registration-")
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
    return live.store_name_registration(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, canonical_name_key, canonical_name_display,
                name_is_proof, readable, registered, is_rename
            FROM live_name_registration
            ORDER BY canonical_name_key
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except registration_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], display: str, rename: bool) -> None:
    assert result == {
        "kind": "name_registration",
        "readable": True,
        "stored": False,
        "registered": False,
        "name_is_proof": False,
        "canonical_name_display": display,
        "canonical_name_key": display.lower(),
        "is_rename": rename,
    }
    assert "authority" not in result
    assert "surname_in_catalog" not in result
    assert "already_taken" not in result
    assert "filter_enforced" not in result
    assert "client_filter_authoritative" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "name-registration-secret" not in rendered
    assert "Chad Stone" not in rendered
    assert "Alice APIS" not in rendered
    assert "Alice Steward" not in rendered
    assert "Mark Smith" not in rendered


def _stays_off(dumped: str) -> None:
    assert "name-registration-secret" not in dumped
    assert "Alice Beth Mercer" not in dumped
    assert "Alice-Mercer" not in dumped
    assert "Alice2 Mercer" not in dumped
    assert "J\u00f6hn Mercer" not in dumped
    assert "Chad Stone" not in dumped
    assert "CHAD Stone" not in dumped
    assert "Alice APIS" not in dumped
    assert "Alice apis" not in dumped
    assert "Alice Steward" not in dumped
    assert "Alice STEWARD" not in dumped
    assert "Mark Smith" not in dumped
    assert "mark smith" not in dumped
    assert "authority" not in dumped
    assert "surname_in_catalog" not in dumped
    assert "already_taken" not in dumped
    assert "filter_enforced" not in dumped
    assert "client_filter_authoritative" not in dumped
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
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_shape", display="Alice")
    _refuses(conn, "bad_shape", display="Alice Beth Mercer")
    _refuses(conn, "bad_shape", display="Alice-Mercer")
    _refuses(conn, "bad_shape", display=" Alice Mercer")
    _refuses(conn, "bad_shape", display="Alice Mercer ")
    _refuses(conn, "bad_shape", display="Alice  Mercer")
    _refuses(conn, "bad_shape", display="Alice2 Mercer")
    _refuses(conn, "bad_shape", display="J\u00f6hn Mercer")
    _refuses(conn, "bad_shape", display="")
    _refuses(conn, "bad_shape", display=None)
    _refuses(conn, "bad_shape", display="name-registration-secret")
    _refuses(conn, "reserved", display="Kimmy Mercer")
    _refuses(conn, "reserved", display="kimmy mercer")
    _refuses(conn, "reserved", display="Chad Stone")
    _refuses(conn, "reserved", display="CHAD Stone")
    _refuses(conn, "reserved", display="Alice APIS")
    _refuses(conn, "reserved", display="Alice apis")
    _refuses(conn, "reserved", display="Alice Steward")
    _refuses(conn, "reserved", display="Alice STEWARD")
    _refuses(conn, "surname_missing", surname_in_catalog=False)
    _refuses(conn, "duplicate", display="Mark Smith", already_taken=True)
    _refuses(conn, "duplicate", display="mark smith", already_taken=True)
    _refuses(conn, "reserved", display="Chad Stone", is_rename=True)
    _refuses(
        conn,
        "duplicate",
        display="Mark Smith",
        already_taken=True,
        is_rename=True,
    )
    _refuses(conn, "deferred_filter", filter_enforced=True)
    _refuses(conn, "client_not_authority", client_filter_authoritative=True)
    _refuses(conn, "dishonest_claim", authority=1)
    _refuses(conn, "dishonest_claim", surname_in_catalog="yes")
    _refuses(conn, "dishonest_claim", already_taken=0)
    _refuses(conn, "dishonest_claim", is_rename=None)
    _refuses(conn, "dishonest_claim", filter_enforced="true")
    _refuses(conn, "dishonest_claim", client_filter_authoritative=1)
    _refuses(conn, "dishonest_claim", holds_sol="yes")
    _refuses(conn, "dishonest_claim", writes_balance="no")
    _refuses(conn, "dishonest_claim", routes_sol=None)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_claim_records_the_name_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created, "Alice Mercer", False)
    assert _tables(conn) == ["live_name_registration"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_name_registration)")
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
    again = _store(conn)
    _quiet(again, "Alice Mercer", False)
    with_authority = _store(conn, authority=True)
    _quiet(with_authority, "Alice Mercer", False)
    explicit = _store(
        conn,
        surname_in_catalog=True,
        already_taken=False,
        filter_enforced=False,
        client_filter_authoritative=False,
    )
    _quiet(explicit, "Alice Mercer", False)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "history_rewrite", display="alice mercer")
    _refuses(conn, "history_rewrite", display="ALICE MERCER")
    _refuses(conn, "history_rewrite", is_rename=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ALICE]
    ada = _store(conn, display="Ada Lovelace", is_rename=True)
    _quiet(ada, "Ada Lovelace", True)
    kimmy = _store(conn, display="Kimmy Mercer", authority=True)
    _quiet(kimmy, "Kimmy Mercer", False)
    before = _dump(conn)
    changes = conn.total_changes
    repeated = _store(conn, display="Ada Lovelace", is_rename=True)
    _quiet(repeated, "Ada Lovelace", True)
    kept = _store(conn, display="Kimmy Mercer", authority=True)
    _quiet(kept, "Kimmy Mercer", False)
    _refuses(conn, "history_rewrite", display="ada lovelace", is_rename=True)
    _refuses(conn, "history_rewrite", display="Ada Lovelace", is_rename=False)
    _refuses(conn, "history_rewrite", display="kimmy mercer", authority=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ADA, ALICE, KIMMY]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_name_registration" in dumped
    assert "Alice Mercer" in dumped
    assert "alice mercer" in dumped
    assert "Ada Lovelace" in dumped
    assert "ada lovelace" in dumped
    assert "Kimmy Mercer" in dumped
    assert "kimmy mercer" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "Kimmy Mercer" not in dumped
    assert "Alice Mercer" not in dumped
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_shape", display="name-registration-secret")
    _refuses(conn, "reserved", display="Chad Stone")
    _refuses(conn, "reserved", display="Alice APIS")
    _refuses(conn, "surname_missing", surname_in_catalog=False)
    _refuses(conn, "duplicate", display="Mark Smith", already_taken=True)
    _refuses(conn, "deferred_filter", filter_enforced=True)
    _refuses(conn, "client_not_authority", client_filter_authoritative=True)
    _refuses(conn, "dishonest_claim", holds_sol="yes")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_name_registration"
    ).fetchone()[0]
    assert count == 0
    assert "name-registration-secret" not in before
    assert "Chad Stone" not in before
    assert "Mark Smith" not in before


def test_a_result_that_is_not_the_registration_writes_nothing() -> None:
    original = live.check_name_registration
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "registration"
        return result

    live.check_name_registration = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_name_registration = original
    assert created["kind"] == "registration"
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_name_registration

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_name_registration = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_name_registration = original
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


def test_a_registered_result_is_history_rewrite() -> None:
    conn = _private()

    def registered(result: dict[str, object]) -> None:
        result["registered"] = True

    _swap(conn, registered)


def test_a_missing_display_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["canonical_name_display"]

    _swap(conn, missing)


def test_a_display_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["canonical_name_display"] = 1

    _swap(conn, noisy)


def test_an_empty_display_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["canonical_name_display"] = ""

    _swap(conn, empty)


def test_a_one_word_display_is_history_rewrite() -> None:
    conn = _private()

    def short(result: dict[str, object]) -> None:
        result["canonical_name_display"] = "Alice"
        result["canonical_name_key"] = "alice"

    _swap(conn, short)


def test_a_three_word_display_is_history_rewrite() -> None:
    conn = _private()

    def wide(result: dict[str, object]) -> None:
        result["canonical_name_display"] = "Alice Beth Mercer"
        result["canonical_name_key"] = "alice beth mercer"

    _swap(conn, wide)
    assert "Alice Beth Mercer" not in _dump(conn)


def test_a_display_with_a_digit_is_history_rewrite() -> None:
    conn = _private()

    def digit(result: dict[str, object]) -> None:
        result["canonical_name_display"] = "Alice2 Mercer"
        result["canonical_name_key"] = "alice2 mercer"

    _swap(conn, digit)
    assert "Alice2 Mercer" not in _dump(conn)


def test_a_display_with_a_hyphen_is_history_rewrite() -> None:
    conn = _private()

    def hyphen(result: dict[str, object]) -> None:
        result["canonical_name_display"] = "Alice-Mercer"
        result["canonical_name_key"] = "alice-mercer"

    _swap(conn, hyphen)
    assert "Alice-Mercer" not in _dump(conn)


def test_a_display_with_a_leading_space_is_history_rewrite() -> None:
    conn = _private()

    def spaced(result: dict[str, object]) -> None:
        result["canonical_name_display"] = " Alice Mercer"
        result["canonical_name_key"] = " alice mercer"

    _swap(conn, spaced)


def test_a_display_with_a_trailing_space_is_history_rewrite() -> None:
    conn = _private()

    def spaced(result: dict[str, object]) -> None:
        result["canonical_name_display"] = "Alice Mercer "
        result["canonical_name_key"] = "alice mercer "

    _swap(conn, spaced)


def test_a_display_with_a_blank_word_is_history_rewrite() -> None:
    conn = _private()

    def blank(result: dict[str, object]) -> None:
        result["canonical_name_display"] = "Alice  Mercer"
        result["canonical_name_key"] = "alice  mercer"

    _swap(conn, blank)


def test_a_display_with_a_non_ascii_letter_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["canonical_name_display"] = "J\u00f6hn Mercer"
        result["canonical_name_key"] = "j\u00f6hn mercer"

    _swap(conn, marked)
    assert "J\u00f6hn Mercer" not in _dump(conn)


def test_a_missing_key_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["canonical_name_key"]

    _swap(conn, missing)


def test_a_key_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["canonical_name_key"] = 1

    _swap(conn, noisy)


def test_an_empty_key_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["canonical_name_key"] = ""

    _swap(conn, empty)


def test_a_key_that_is_not_the_folded_display_is_history_rewrite() -> None:
    conn = _private()

    def unfolded(result: dict[str, object]) -> None:
        result["canonical_name_key"] = "ALICE MERCER"

    _swap(conn, unfolded)


def test_a_missing_name_is_proof_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["name_is_proof"]

    _swap(conn, missing)


def test_a_name_is_proof_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["name_is_proof"] = 0

    _swap(conn, noisy)


def test_a_name_used_as_proof_is_history_rewrite() -> None:
    conn = _private()

    def proof(result: dict[str, object]) -> None:
        result["name_is_proof"] = True

    _swap(conn, proof)


def test_a_missing_registered_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["registered"]

    _swap(conn, missing)


def test_a_registered_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["registered"] = 0

    _swap(conn, noisy)


def test_a_missing_rename_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["is_rename"]

    _swap(conn, missing)


def test_a_rename_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["is_rename"] = 1

    _swap(conn, noisy)


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_name_registration
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_name_registration = noisy
    try:
        created = _store(conn)
    finally:
        live.check_name_registration = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_name_registration
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_name_registration = noisy
    try:
        created = _store(conn)
    finally:
        live.check_name_registration = original
    assert created["readable"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["holds_sol"] = True

    _swap(conn, funded)


def test_authority_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def claimed(result: dict[str, object]) -> None:
        result["authority"] = True

    _swap(conn, claimed)


def test_a_catalog_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def catalog(result: dict[str, object]) -> None:
        result["surname_in_catalog"] = True

    _swap(conn, catalog)


def test_an_already_taken_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def taken(result: dict[str, object]) -> None:
        result["already_taken"] = True

    _swap(conn, taken)


def test_a_filter_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def enforced(result: dict[str, object]) -> None:
        result["filter_enforced"] = True

    _swap(conn, enforced)


def test_a_client_authority_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def client(result: dict[str, object]) -> None:
        result["client_filter_authoritative"] = True

    _swap(conn, client)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_name_registration (
            kind, canonical_name_key, canonical_name_display,
            name_is_proof, readable, registered, is_rename
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, ALICE)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again, "Alice Mercer", False)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ALICE]


def test_a_different_display_for_that_key_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "name_registration",
        "alice mercer",
        "alice mercer",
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


def test_a_different_rename_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "name_registration",
        "alice mercer",
        "Alice Mercer",
        0,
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


def test_a_different_registered_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "name_registration",
        "alice mercer",
        "Alice Mercer",
        0,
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


def test_a_different_name_is_proof_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "name_registration",
        "alice mercer",
        "Alice Mercer",
        1,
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


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "name_registration",
        "alice mercer",
        "Alice Mercer",
        0,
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


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_name_registration
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "name-registration-secret"
        result["authority"] = False
        result["surname_in_catalog"] = False
        result["already_taken"] = False
        result["filter_enforced"] = False
        result["client_filter_authoritative"] = False
        return result

    live.check_name_registration = leaked
    try:
        created = _store(conn)
    finally:
        live.check_name_registration = original
    _quiet(created, "Alice Mercer", False)
    assert _rows(conn) == [ALICE]
    dumped = _dump(conn)
    assert "name-registration-secret" not in dumped
    assert "authority" not in dumped
    assert "surname_in_catalog" not in dumped
    assert "already_taken" not in dumped
    assert "filter_enforced" not in dumped
    assert "client_filter_authoritative" not in dumped
    assert "Alice Mercer" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_name_registration SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_name_registration")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ALICE]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_name_registration(  # type: ignore[misc]
            conn,
            "Alice Mercer",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
