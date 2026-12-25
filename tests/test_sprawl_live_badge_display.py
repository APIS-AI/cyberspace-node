"""A badge-display claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_badge_display as badge_check  # noqa: E402
import sprawl_live_badge_display as live  # noqa: E402


CROWN = "\U0001f451"

COLUMNS = [
    "kind",
    "canonical_name_key",
    "canonical_name_display",
    "authoritative_display_name",
    "name_is_proof",
    "readable",
    "continuity_unchanged",
]

ALICE = (
    "badge_display",
    "alice mercer",
    "Alice Mercer",
    CROWN + " Alice Mercer OpenAI",
    0,
    1,
    1,
)
ADA = (
    "badge_display",
    "ada lovelace",
    "Ada Lovelace",
    "Ada Lovelace Byron",
    0,
    1,
    1,
)
BOB = (
    "badge_display",
    "bob jones",
    "Bob Jones",
    "Bob Jones",
    0,
    1,
    1,
)
GRACE = (
    "badge_display",
    "grace hopper",
    "Grace Hopper",
    CROWN + " Grace Hopper",
    0,
    1,
    1,
)

_FIELDS = {
    "canonical_display": "Alice Mercer",
    "overlay": "OpenAI",
    "badge": CROWN,
    "login_uses_badge": False,
    "rewrites_display": False,
    "refreshed": True,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-badge-display-")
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
    return live.store_badge_display(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, canonical_name_key, canonical_name_display,
                authoritative_display_name, name_is_proof, readable,
                continuity_unchanged
            FROM live_badge_display
            ORDER BY canonical_name_key
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except badge_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], display: str, shown: str) -> None:
    assert result == {
        "kind": "badge_display",
        "readable": True,
        "stored": False,
        "name_is_proof": False,
        "canonical_name_display": display,
        "canonical_name_key": display.lower(),
        "authoritative_display_name": shown,
        "continuity_unchanged": True,
    }
    assert "badge" not in result
    assert "overlay" not in result
    assert "login_uses_badge" not in result
    assert "rewrites_display" not in result
    assert "refreshed" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "badge-display-secret" not in rendered
    assert "badge-again-secret" not in rendered
    assert "OpenAI2" not in rendered
    assert "Open AI" not in rendered
    assert "Overlaysecret" not in rendered
    assert "Anthropic" not in rendered


def _stays_off(dumped: str) -> None:
    assert "badge-display-secret" not in dumped
    assert "badge-again-secret" not in dumped
    assert "OpenAI2" not in dumped
    assert "Open AI" not in dumped
    assert "Overlaysecret" not in dumped
    assert "Anthropic" not in dumped
    assert "Alice Mercer3" not in dumped
    assert "Alice-Mercer" not in dumped
    assert "Alice Beth Mercer" not in dumped
    assert "J\u00f6hn Mercer" not in dumped
    assert "login_uses_badge" not in dumped
    assert "rewrites_display" not in dumped
    assert "refreshed" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "live_canonical_name" not in dumped
    assert "live_reserved_name" not in dumped
    assert "live_surname_overlay" not in dumped
    assert "live_display_label" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_canonical", canonical_display="Alice")
    _refuses(conn, "bad_canonical", canonical_display="Alice Mercer Extra")
    _refuses(conn, "bad_canonical", canonical_display="Alice  Mercer")
    _refuses(conn, "bad_canonical", canonical_display="Alice Mercer3")
    _refuses(conn, "bad_canonical", canonical_display="Alice-Mercer")
    _refuses(conn, "bad_canonical", canonical_display="")
    _refuses(conn, "bad_canonical", canonical_display=None)
    _refuses(conn, "bad_canonical", canonical_display="badge-display-secret")
    _refuses(conn, "bad_canonical", canonical_display="Alice Beth Mercer")
    _refuses(conn, "bad_canonical", canonical_display="J\u00f6hn Mercer")
    _refuses(conn, "bad_overlay", overlay="")
    _refuses(conn, "bad_overlay", overlay="Open AI")
    _refuses(conn, "bad_overlay", overlay="OpenAI2")
    _refuses(conn, "bad_overlay", overlay=1)
    _refuses(conn, "bad_badge", badge="")
    _refuses(conn, "bad_badge", badge=1)
    _refuses(conn, "login_badge", login_uses_badge=True)
    _refuses(conn, "rewrites_display", rewrites_display=True)
    _refuses(conn, "stale_display", refreshed=False)
    _refuses(conn, "dishonest_claim", login_uses_badge=1)
    _refuses(conn, "dishonest_claim", rewrites_display="no")
    _refuses(conn, "dishonest_claim", refreshed=None)
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance="yes")
    _refuses(conn, "dishonest_claim", routes_sol=None)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_claim_records_the_authoritative_name_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created, "Alice Mercer", CROWN + " Alice Mercer OpenAI")
    assert _tables(conn) == ["live_badge_display"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_badge_display)")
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
    _quiet(again, "Alice Mercer", CROWN + " Alice Mercer OpenAI")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "history_rewrite", canonical_display="alice mercer")
    _refuses(conn, "history_rewrite", canonical_display="ALICE MERCER")
    _refuses(conn, "history_rewrite", overlay="Anthropic")
    _refuses(conn, "history_rewrite", overlay="openai")
    _refuses(conn, "history_rewrite", badge="badge-again-secret")
    _refuses(conn, "history_rewrite", badge=None, overlay=None)
    _refuses(conn, "history_rewrite", overlay=None)
    _refuses(conn, "history_rewrite", badge=None)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ALICE]
    ada = _store(
        conn,
        canonical_display="Ada Lovelace",
        overlay="Byron",
        badge=None,
    )
    _quiet(ada, "Ada Lovelace", "Ada Lovelace Byron")
    bob = _store(
        conn,
        canonical_display="Bob Jones",
        overlay=None,
        badge=None,
    )
    _quiet(bob, "Bob Jones", "Bob Jones")
    grace = _store(
        conn,
        canonical_display="Grace Hopper",
        overlay=None,
        badge=CROWN,
    )
    _quiet(grace, "Grace Hopper", CROWN + " Grace Hopper")
    before = _dump(conn)
    changes = conn.total_changes
    repeated = _store(
        conn,
        canonical_display="Ada Lovelace",
        overlay="Byron",
        badge=None,
    )
    _quiet(repeated, "Ada Lovelace", "Ada Lovelace Byron")
    bare = _store(
        conn,
        canonical_display="Bob Jones",
        overlay=None,
        badge=None,
    )
    _quiet(bare, "Bob Jones", "Bob Jones")
    marked = _store(
        conn,
        canonical_display="Grace Hopper",
        overlay=None,
        badge=CROWN,
    )
    _quiet(marked, "Grace Hopper", CROWN + " Grace Hopper")
    _refuses(
        conn,
        "history_rewrite",
        canonical_display="Bob Jones",
        overlay=None,
        badge=CROWN,
    )
    _refuses(
        conn,
        "history_rewrite",
        canonical_display="Grace Hopper",
        overlay="Overlaysecret",
        badge=CROWN,
    )
    _refuses(
        conn,
        "history_rewrite",
        canonical_display="Ada Lovelace",
        overlay=None,
        badge=None,
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ADA, ALICE, BOB, GRACE]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_badge_display" in dumped
    assert "Alice Mercer" in dumped
    assert "alice mercer" in dumped
    assert "OpenAI" in dumped
    assert CROWN in dumped
    assert "Ada Lovelace" in dumped
    assert "Byron" in dumped
    assert "Bob Jones" in dumped
    assert "Grace Hopper" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_canonical", canonical_display="badge-display-secret")
    _refuses(conn, "bad_overlay", overlay="OpenAI2")
    _refuses(conn, "bad_badge", badge="")
    _refuses(conn, "login_badge", login_uses_badge=True)
    _refuses(conn, "rewrites_display", rewrites_display=True)
    _refuses(conn, "stale_display", refreshed=False)
    _refuses(conn, "dishonest_claim", holds_sol="yes")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_badge_display"
    ).fetchone()[0]
    assert count == 0
    assert "badge-display-secret" not in before
    assert "OpenAI2" not in before


def test_a_result_that_is_not_the_badge_writes_nothing() -> None:
    original = live.check_badge_display
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "badge"
        return result

    live.check_badge_display = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_badge_display = original
    assert created["kind"] == "badge"
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_badge_display

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_badge_display = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_badge_display = original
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
        result["canonical_name_key"] = ""

    _swap(conn, empty)


def test_a_one_word_display_is_history_rewrite() -> None:
    conn = _private()

    def short(result: dict[str, object]) -> None:
        result["canonical_name_display"] = "Alice"
        result["canonical_name_key"] = "alice"
        result["authoritative_display_name"] = "Alice"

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
        result["canonical_name_display"] = "Alice Mercer3"
        result["canonical_name_key"] = "alice mercer3"

    _swap(conn, digit)


def test_a_display_with_a_blank_word_is_history_rewrite() -> None:
    conn = _private()

    def blank(result: dict[str, object]) -> None:
        result["canonical_name_display"] = "Alice "
        result["canonical_name_key"] = "alice "

    _swap(conn, blank)


def test_a_display_with_a_non_ascii_letter_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["canonical_name_display"] = "J\u00f6hn Mercer"
        result["canonical_name_key"] = "j\u00f6hn mercer"

    _swap(conn, marked)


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


def test_a_key_that_is_not_the_folded_display_is_history_rewrite() -> None:
    conn = _private()

    def unfolded(result: dict[str, object]) -> None:
        result["canonical_name_key"] = "other key"

    _swap(conn, unfolded)


def test_a_missing_authoritative_name_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["authoritative_display_name"]

    _swap(conn, missing)


def test_an_authoritative_name_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["authoritative_display_name"] = 1

    _swap(conn, noisy)


def test_an_empty_authoritative_name_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["authoritative_display_name"] = ""

    _swap(conn, empty)


def test_an_authoritative_name_for_someone_else_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["authoritative_display_name"] = "Jane Doe"

    _swap(conn, other)


def test_an_authoritative_name_with_two_extra_words_is_history_rewrite() -> None:
    conn = _private()

    def wide(result: dict[str, object]) -> None:
        result["authoritative_display_name"] = "Alice Mercer Open AI"

    _swap(conn, wide)


def test_a_badge_after_the_name_is_history_rewrite() -> None:
    conn = _private()

    def trailing(result: dict[str, object]) -> None:
        result["authoritative_display_name"] = "Alice Mercer " + CROWN

    _swap(conn, trailing)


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


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_badge_display
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_badge_display = noisy
    try:
        created = _store(conn)
    finally:
        live.check_badge_display = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_badge_display
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_badge_display = noisy
    try:
        created = _store(conn)
    finally:
        live.check_badge_display = original
    assert created["readable"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["holds_sol"] = True

    _swap(conn, funded)


def test_a_login_badge_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def login(result: dict[str, object]) -> None:
        result["login_uses_badge"] = True

    _swap(conn, login)


def test_a_rewritten_display_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def rewritten(result: dict[str, object]) -> None:
        result["rewrites_display"] = True

    _swap(conn, rewritten)


def test_a_stale_result_is_history_rewrite() -> None:
    conn = _private()

    def stale(result: dict[str, object]) -> None:
        result["refreshed"] = False

    _swap(conn, stale)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_badge_display (
            kind, canonical_name_key, canonical_name_display,
            authoritative_display_name, name_is_proof, readable,
            continuity_unchanged
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        row,
    )


def test_a_different_display_for_that_key_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "badge_display",
        "alice mercer",
        "alice mercer",
        CROWN + " alice mercer OpenAI",
        0,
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


def test_a_different_authoritative_name_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "badge_display",
        "alice mercer",
        "Alice Mercer",
        "Alice Mercer",
        0,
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


def test_a_different_continuity_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "badge_display",
        "alice mercer",
        "Alice Mercer",
        CROWN + " Alice Mercer OpenAI",
        0,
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
        "badge_display",
        "alice mercer",
        "Alice Mercer",
        CROWN + " Alice Mercer OpenAI",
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


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "badge_display",
        "alice mercer",
        "Alice Mercer",
        CROWN + " Alice Mercer OpenAI",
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
    original = live.check_badge_display
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "badge-display-secret"
        result["badge"] = "badge-again-secret"
        result["overlay"] = "OpenAI2"
        return result

    live.check_badge_display = leaked
    try:
        created = _store(conn)
    finally:
        live.check_badge_display = original
    assert created["kind"] == "badge_display"
    assert created["canonical_name_display"] == "Alice Mercer"
    assert created["canonical_name_key"] == "alice mercer"
    assert created["authoritative_display_name"] == CROWN + " Alice Mercer OpenAI"
    assert created["continuity_unchanged"] is True
    assert created["name_is_proof"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [ALICE]
    dumped = _dump(conn)
    assert "badge-display-secret" not in dumped
    assert "badge-again-secret" not in dumped
    assert "OpenAI2" not in dumped
    assert CROWN + " Alice Mercer OpenAI" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_badge_display SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_badge_display")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ALICE]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_badge_display(  # type: ignore[misc]
            conn,
            "Alice Mercer",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
