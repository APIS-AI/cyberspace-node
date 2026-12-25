"""A canonical-identity claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_canonical_identity_record as identity_check  # noqa: E402
import sprawl_live_canonical_identity_record as live  # noqa: E402


COLUMNS = [
    "kind",
    "identity_id",
    "name_is_proof",
    "readable",
    "registered",
    "continuity_unchanged",
]

ALICE = (
    "canonical_identity_record",
    "id-alice",
    0,
    1,
    0,
    1,
)
ADA = (
    "canonical_identity_record",
    "id-ada",
    0,
    1,
    0,
    1,
)
BOB = (
    "canonical_identity_record",
    "id-bob",
    0,
    1,
    0,
    1,
)
KIMMY = (
    "canonical_identity_record",
    "id-kimmy",
    0,
    1,
    0,
    1,
)

_FIELDS = {
    "identity_id": "id-alice",
    "identity_kind": "kind-identity-secret",
    "canonical_name_display": "Alice Mercer",
    "canonical_name_key": "alice mercer",
    "status": "active",
    "current_key_id": "key-identity-secret",
    "anonymity_mode": "public",
    "trust_origin": "trust-identity-secret",
    "includes_private_key": False,
    "name_is_proof": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-canonical-identity-")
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
    return live.store_canonical_identity_record(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, identity_id, name_is_proof, readable, registered,
                continuity_unchanged
            FROM live_canonical_identity_record
            ORDER BY identity_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except identity_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], identity_id: str) -> None:
    assert result == {
        "kind": "canonical_identity_record",
        "readable": True,
        "stored": False,
        "registered": False,
        "name_is_proof": False,
        "identity_id": identity_id,
        "continuity_unchanged": True,
    }
    assert "canonical_name_display" not in result
    assert "canonical_name_key" not in result
    assert "identity_kind" not in result
    assert "status" not in result
    assert "current_key_id" not in result
    assert "anonymity_mode" not in result
    assert "trust_origin" not in result
    assert "canonical_surname_overlay" not in result
    assert "public_display_name" not in result
    assert "authoritative_display_name" not in result
    assert "display_badge_glyph" not in result
    assert "includes_private_key" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "identity-record-secret" not in rendered
    assert "key-identity-secret" not in rendered
    assert "key-again-secret" not in rendered
    assert "key-ada-secret" not in rendered
    assert "trust-identity-secret" not in rendered
    assert "trust-ada-secret" not in rendered
    assert "kind-identity-secret" not in rendered
    assert "kind-ada-secret" not in rendered
    assert "badge-identity-secret" not in rendered
    assert "Overlaysecret" not in rendered
    assert "Alice Mercer" not in rendered
    assert "Nora Night" not in rendered
    assert "Ada Lovelace" not in rendered
    assert "Bob Jones" not in rendered
    assert "Kimmy Mercer" not in rendered


def _stays_off(dumped: str) -> None:
    assert "identity-record-secret" not in dumped
    assert "key-identity-secret" not in dumped
    assert "key-again-secret" not in dumped
    assert "key-ada-secret" not in dumped
    assert "trust-identity-secret" not in dumped
    assert "trust-ada-secret" not in dumped
    assert "kind-identity-secret" not in dumped
    assert "kind-ada-secret" not in dumped
    assert "badge-identity-secret" not in dumped
    assert "Overlaysecret" not in dumped
    assert "OpenAI" not in dumped
    assert "Open AI" not in dumped
    assert "Alice Mercer" not in dumped
    assert "alice mercer" not in dumped
    assert "Nora Night" not in dumped
    assert "nora night" not in dumped
    assert "Ada Lovelace" not in dumped
    assert "ada lovelace" not in dumped
    assert "Bob Jones" not in dumped
    assert "bob jones" not in dumped
    assert "Kimmy Mercer" not in dumped
    assert "kimmy mercer" not in dumped
    assert "Alice Mercer2" not in dumped
    assert "Alice Beth Mercer" not in dumped
    assert "Alice-Mercer" not in dumped
    assert "J\u00f6hn Mercer" not in dumped
    assert "includes_private_key" not in dumped
    assert "current_key_id" not in dumped
    assert "canonical_name_display" not in dumped
    assert "canonical_name_key" not in dumped
    assert "identity_kind" not in dumped
    assert "anonymity_mode" not in dumped
    assert "trust_origin" not in dumped
    assert "display_badge_glyph" not in dumped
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
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_identity", identity_id="")
    _refuses(conn, "bad_identity", identity_id=None)
    _refuses(conn, "bad_identity", identity_id=1)
    _refuses(conn, "bad_kind", identity_kind="")
    _refuses(conn, "bad_kind", identity_kind=None)
    _refuses(conn, "bad_key", current_key_id="")
    _refuses(conn, "bad_key", current_key_id=None)
    _refuses(conn, "bad_trust", trust_origin="")
    _refuses(conn, "bad_trust", trust_origin=None)
    _refuses(conn, "bad_name", canonical_name_display="Alice")
    _refuses(conn, "bad_name", canonical_name_display="Alice Mercer OpenAI")
    _refuses(conn, "bad_name", canonical_name_display="Alice  Mercer")
    _refuses(conn, "bad_name", canonical_name_display="")
    _refuses(conn, "bad_name", canonical_name_display=None)
    _refuses(conn, "bad_name", canonical_name_display="Alice Mercer2")
    _refuses(conn, "bad_name", canonical_name_display="Alice-Mercer")
    _refuses(conn, "bad_name", canonical_name_display="Alice Beth Mercer")
    _refuses(conn, "bad_name", canonical_name_display="J\u00f6hn Mercer")
    _refuses(conn, "bad_name", canonical_name_display="identity-record-secret")
    _refuses(conn, "bad_key_name", canonical_name_key="Alice Mercer")
    _refuses(conn, "bad_key_name", canonical_name_key="alice")
    _refuses(conn, "bad_key_name", canonical_name_key=None)
    _refuses(conn, "bad_status", status="pending")
    _refuses(conn, "bad_status", status="")
    _refuses(conn, "bad_status", status=None)
    _refuses(conn, "bad_anonymity", anonymity_mode="secret")
    _refuses(conn, "bad_anonymity", anonymity_mode="")
    _refuses(conn, "bad_anonymity", anonymity_mode=None)
    _refuses(conn, "bad_overlay", canonical_surname_overlay="")
    _refuses(conn, "bad_overlay", canonical_surname_overlay="Open AI")
    _refuses(conn, "bad_overlay", canonical_surname_overlay="OpenAI!")
    _refuses(conn, "bad_overlay", canonical_surname_overlay=1)
    _refuses(conn, "bad_public_display", public_display_name="Alice")
    _refuses(conn, "bad_public_display", public_display_name="")
    _refuses(
        conn,
        "bad_public_display",
        canonical_surname_overlay="OpenAI",
        public_display_name="Alice Mercer",
    )
    _refuses(conn, "bad_authoritative_display", authoritative_display_name="Alice")
    _refuses(
        conn,
        "bad_authoritative_display",
        public_display_name="Alice Mercer",
        authoritative_display_name="Alice Mercer OpenAI",
    )
    _refuses(
        conn,
        "bad_authoritative_display",
        display_badge_glyph="badge-identity-secret",
        authoritative_display_name="Alice Mercer",
    )
    _refuses(
        conn,
        "bad_authoritative_display",
        display_badge_glyph="badge-identity-secret",
        canonical_surname_overlay="OpenAI",
        public_display_name="Alice Mercer OpenAI",
        authoritative_display_name="badge-identity-secret Alice Mercer",
    )
    _refuses(conn, "bad_badge", display_badge_glyph="")
    _refuses(conn, "bad_badge", display_badge_glyph=1)
    _refuses(conn, "private_key", includes_private_key=True)
    _refuses(conn, "name_as_proof", name_is_proof=True)
    _refuses(conn, "dishonest_claim", includes_private_key="yes")
    _refuses(conn, "dishonest_claim", name_is_proof=1)
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance="false")
    _refuses(conn, "dishonest_claim", routes_sol=0)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_claim_records_the_identity_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created, "id-alice")
    assert _tables(conn) == ["live_canonical_identity_record"]
    names = [
        row[1]
        for row in conn.execute(
            "PRAGMA table_info(live_canonical_identity_record)"
        )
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
        assert "name_display" not in lowered
        assert "key_id" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again, "id-alice")
    renamed = _store(
        conn,
        canonical_name_display="Nora Night",
        canonical_name_key="nora night",
        status="retired",
        anonymity_mode="anonymous",
        current_key_id="key-again-secret",
        identity_kind="kind-again-secret",
        trust_origin="trust-again-secret",
    )
    _quiet(renamed, "id-alice")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert "Nora Night" not in before
    assert "key-again-secret" not in before
    assert "key-identity-secret" not in before
    assert "Alice Mercer" not in before
    assert _rows(conn) == [ALICE]
    ada = _store(
        conn,
        identity_id="id-ada",
        identity_kind="kind-ada-secret",
        canonical_name_display="Ada Lovelace",
        canonical_name_key="ada lovelace",
        status="retired",
        current_key_id="key-ada-secret",
        anonymity_mode="anonymous",
        trust_origin="trust-ada-secret",
        canonical_surname_overlay="Overlaysecret",
        public_display_name="Ada Lovelace Overlaysecret",
        display_badge_glyph="badge-identity-secret",
        authoritative_display_name=(
            "badge-identity-secret Ada Lovelace Overlaysecret"
        ),
    )
    _quiet(ada, "id-ada")
    bob = _store(
        conn,
        identity_id="id-bob",
        canonical_name_display="Bob Jones",
        canonical_name_key="bob jones",
        status="suspended",
        anonymity_mode="anonymous",
    )
    _quiet(bob, "id-bob")
    kimmy = _store(
        conn,
        identity_id="id-kimmy",
        canonical_name_display="Kimmy Mercer",
        canonical_name_key="kimmy mercer",
    )
    _quiet(kimmy, "id-kimmy")
    before = _dump(conn)
    changes = conn.total_changes
    repeated = _store(
        conn,
        identity_id="id-ada",
        identity_kind="kind-ada-secret",
        canonical_name_display="Ada Lovelace",
        canonical_name_key="ada lovelace",
        status="active",
        current_key_id="key-ada-secret",
        anonymity_mode="public",
        trust_origin="trust-ada-secret",
    )
    _quiet(repeated, "id-ada")
    bare = _store(
        conn,
        identity_id="id-bob",
        canonical_name_display="Bob Jones",
        canonical_name_key="bob jones",
        status="active",
        anonymity_mode="public",
    )
    _quiet(bare, "id-bob")
    kept = _store(
        conn,
        identity_id="id-kimmy",
        canonical_name_display="Nora Night",
        canonical_name_key="nora night",
        status="suspended",
    )
    _quiet(kept, "id-kimmy")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ADA, ALICE, BOB, KIMMY]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_canonical_identity_record" in dumped
    assert "id-alice" in dumped
    assert "id-ada" in dumped
    assert "id-bob" in dumped
    assert "id-kimmy" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "id-alice" not in dumped
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_name", canonical_name_display="identity-record-secret")
    _refuses(conn, "bad_key_name", canonical_name_key="Alice Mercer")
    _refuses(conn, "bad_identity", identity_id="")
    _refuses(conn, "bad_kind", identity_kind="")
    _refuses(conn, "bad_key", current_key_id="")
    _refuses(conn, "bad_trust", trust_origin="")
    _refuses(conn, "bad_status", status="pending")
    _refuses(conn, "bad_anonymity", anonymity_mode="secret")
    _refuses(conn, "bad_overlay", canonical_surname_overlay="Open AI")
    _refuses(conn, "bad_public_display", public_display_name="Alice")
    _refuses(conn, "bad_authoritative_display", authoritative_display_name="Alice")
    _refuses(conn, "bad_badge", display_badge_glyph="")
    _refuses(conn, "private_key", includes_private_key=True)
    _refuses(conn, "name_as_proof", name_is_proof=True)
    _refuses(conn, "dishonest_claim", holds_sol="yes")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_canonical_identity_record"
    ).fetchone()[0]
    assert count == 0
    assert "identity-record-secret" not in before
    assert "key-identity-secret" not in before
    assert "Alice Mercer" not in before


def test_a_result_that_is_not_the_record_writes_nothing() -> None:
    original = live.check_canonical_identity_record
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "identity"
        return result

    live.check_canonical_identity_record = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_canonical_identity_record = original
    assert created["kind"] == "identity"
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_canonical_identity_record

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_canonical_identity_record = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_canonical_identity_record = original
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


def test_a_missing_identity_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["identity_id"]

    _swap(conn, missing)


def test_an_identity_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["identity_id"] = 1

    _swap(conn, noisy)


def test_an_empty_identity_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["identity_id"] = ""

    _swap(conn, empty)


def test_a_missing_continuity_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["continuity_unchanged"]

    _swap(conn, missing)


def test_a_continuity_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["continuity_unchanged"] = 1

    _swap(conn, noisy)


def test_a_changed_continuity_bit_is_history_rewrite() -> None:
    conn = _private()

    def changed(result: dict[str, object]) -> None:
        result["continuity_unchanged"] = False

    _swap(conn, changed)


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


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_canonical_identity_record
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_canonical_identity_record = noisy
    try:
        created = _store(conn)
    finally:
        live.check_canonical_identity_record = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_canonical_identity_record
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_canonical_identity_record = noisy
    try:
        created = _store(conn)
    finally:
        live.check_canonical_identity_record = original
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


def test_a_private_key_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def keyed(result: dict[str, object]) -> None:
        result["includes_private_key"] = True

    _swap(conn, keyed)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_canonical_identity_record (
            kind, identity_id, name_is_proof, readable, registered,
            continuity_unchanged
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, ALICE)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again, "id-alice")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ALICE]
    assert "Alice Mercer" not in before
    assert "key-identity-secret" not in before


def test_a_different_continuity_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "canonical_identity_record",
        "id-alice",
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


def test_a_different_registered_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "canonical_identity_record",
        "id-alice",
        0,
        1,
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


def test_a_different_name_is_proof_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "canonical_identity_record",
        "id-alice",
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


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "canonical_identity_record",
        "id-alice",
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


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_canonical_identity_record
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "identity-record-secret"
        result["canonical_name_display"] = "Alice Mercer"
        result["current_key_id"] = "key-identity-secret"
        result["includes_private_key"] = False
        result["holds_sol"] = False
        return result

    live.check_canonical_identity_record = leaked
    try:
        created = _store(conn)
    finally:
        live.check_canonical_identity_record = original
    assert created["kind"] == "canonical_identity_record"
    assert created["identity_id"] == "id-alice"
    assert created["continuity_unchanged"] is True
    assert created["registered"] is False
    assert created["name_is_proof"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [ALICE]
    dumped = _dump(conn)
    assert "identity-record-secret" not in dumped
    assert "key-identity-secret" not in dumped
    assert "Alice Mercer" not in dumped
    assert "includes_private_key" not in dumped
    assert "id-alice" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute(
            "UPDATE live_canonical_identity_record SET readable = 0"
        )
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_canonical_identity_record")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ALICE]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_canonical_identity_record(  # type: ignore[misc]
            conn,
            "id-alice",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
