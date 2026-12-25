"""A surname-overlay claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_surname_overlay as overlay_check  # noqa: E402
import sprawl_live_surname_overlay as live  # noqa: E402


COLUMNS = [
    "kind",
    "canonical_name_key",
    "canonical_name_display",
    "presented",
    "uniqueness_anchor",
    "name_is_proof",
    "readable",
]

JOHN = (
    "surname_overlay",
    "john smith",
    "John Smith",
    "John Smith OpenAI",
    "canonical",
    0,
    1,
)
ADA = (
    "surname_overlay",
    "ada lovelace",
    "Ada Lovelace",
    "Ada Lovelace Byron",
    "canonical",
    0,
    1,
)

_FIELDS = {
    "first": "John",
    "last": "Smith",
    "overlay": "OpenAI",
    "replaces_canonical": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-surname-overlay-")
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
    return live.store_surname_overlay(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, canonical_name_key, canonical_name_display, presented,
                uniqueness_anchor, name_is_proof, readable
            FROM live_surname_overlay
            ORDER BY canonical_name_key
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except overlay_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], display: str, presented: str) -> None:
    assert result == {
        "kind": "surname_overlay",
        "readable": True,
        "stored": False,
        "name_is_proof": False,
        "canonical_name_display": display,
        "canonical_name_key": display.lower(),
        "presented": presented,
        "uniqueness_anchor": "canonical",
    }
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "replaces_canonical" not in result
    assert "first" not in result
    assert "last" not in result
    assert "overlay" not in result
    rendered = repr(result)
    assert "surname-overlay-secret" not in rendered
    assert "OpenAI2" not in rendered
    assert "Smith-Jones" not in rendered
    assert "Anthropic" not in rendered
    assert "J\u00f6hn" not in rendered


def _stays_off(dumped: str) -> None:
    assert "surname-overlay-secret" not in dumped
    assert "OpenAI2" not in dumped
    assert "Smith-Jones" not in dumped
    assert "Anthropic" not in dumped
    assert "J\u00f6hn" not in dumped
    assert "JOHN SMITH" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "live_canonical_name" not in dumped
    assert "live_reserved_name" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_shape", first="")
    _refuses(conn, "bad_shape", last="")
    _refuses(conn, "bad_shape", overlay="")
    _refuses(conn, "bad_shape", first="John Smith")
    _refuses(conn, "bad_shape", last="Smith-Jones")
    _refuses(conn, "bad_shape", overlay="OpenAI2")
    _refuses(conn, "bad_shape", first="J\u00f6hn")
    _refuses(conn, "bad_shape", overlay=None)
    _refuses(conn, "bad_shape", last=" ")
    _refuses(conn, "bad_shape", first="surname-overlay-secret")
    _refuses(conn, "replaces_canonical", replaces_canonical=True)
    _refuses(conn, "dishonest_claim", replaces_canonical=1)
    _refuses(conn, "dishonest_claim", holds_sol="yes")
    _refuses(conn, "dishonest_claim", writes_balance=None)
    _refuses(conn, "dishonest_claim", routes_sol=0)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_claim_records_the_overlay_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created, "John Smith", "John Smith OpenAI")
    assert _tables(conn) == ["live_surname_overlay"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_surname_overlay)")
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
    _quiet(again, "John Smith", "John Smith OpenAI")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "history_rewrite", first="john", last="smith")
    _refuses(conn, "history_rewrite", first="JOHN", last="SMITH")
    _refuses(conn, "history_rewrite", overlay="Anthropic")
    _refuses(conn, "history_rewrite", overlay="openai")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [JOHN]
    ada = _store(conn, first="Ada", last="Lovelace", overlay="Byron")
    _quiet(ada, "Ada Lovelace", "Ada Lovelace Byron")
    before = _dump(conn)
    changes = conn.total_changes
    repeated = _store(conn, first="Ada", last="Lovelace", overlay="Byron")
    _quiet(repeated, "Ada Lovelace", "Ada Lovelace Byron")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ADA, JOHN]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_surname_overlay" in dumped
    assert "John Smith" in dumped
    assert "john smith" in dumped
    assert "OpenAI" in dumped
    assert "Ada Lovelace" in dumped
    assert "Byron" in dumped
    assert "canonical" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_shape", first="surname-overlay-secret")
    _refuses(conn, "bad_shape", overlay="OpenAI2")
    _refuses(conn, "replaces_canonical", replaces_canonical=True)
    _refuses(conn, "dishonest_claim", holds_sol="yes")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_surname_overlay"
    ).fetchone()[0]
    assert count == 0
    assert "surname-overlay-secret" not in before
    assert "OpenAI2" not in before


def test_a_result_that_is_not_the_overlay_writes_nothing() -> None:
    original = live.check_surname_overlay
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "overlay"
        return result

    live.check_surname_overlay = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_surname_overlay = original
    assert created["kind"] == "overlay"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_surname_overlay
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_surname_overlay = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_surname_overlay = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_surname_overlay
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_surname_overlay = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_surname_overlay = original
    assert _tables(conn) == []


def test_a_missing_display_is_history_rewrite() -> None:
    original = live.check_surname_overlay
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["canonical_name_display"]
        return result

    live.check_surname_overlay = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_surname_overlay = original
    assert _tables(conn) == []


def test_a_display_that_is_not_a_string_is_history_rewrite() -> None:
    original = live.check_surname_overlay
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["canonical_name_display"] = 1
        return result

    live.check_surname_overlay = noisy
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_surname_overlay = original
    assert _tables(conn) == []


def test_an_empty_display_is_history_rewrite() -> None:
    original = live.check_surname_overlay
    conn = _private()

    def empty(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["canonical_name_display"] = ""
        result["canonical_name_key"] = ""
        result["presented"] = " OpenAI"
        return result

    live.check_surname_overlay = empty
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_surname_overlay = original
    assert _tables(conn) == []


def test_a_missing_key_is_history_rewrite() -> None:
    original = live.check_surname_overlay
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["canonical_name_key"]
        return result

    live.check_surname_overlay = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_surname_overlay = original
    assert _tables(conn) == []


def test_a_key_that_is_not_a_string_is_history_rewrite() -> None:
    original = live.check_surname_overlay
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["canonical_name_key"] = 1
        return result

    live.check_surname_overlay = noisy
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_surname_overlay = original
    assert _tables(conn) == []


def test_a_key_that_is_not_the_folded_display_is_history_rewrite() -> None:
    original = live.check_surname_overlay
    conn = _private()

    def unfolded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["canonical_name_key"] = "other key"
        return result

    live.check_surname_overlay = unfolded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_surname_overlay = original
    assert _tables(conn) == []
    assert "other key" not in _dump(conn)


def test_a_missing_presented_name_is_history_rewrite() -> None:
    original = live.check_surname_overlay
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["presented"]
        return result

    live.check_surname_overlay = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_surname_overlay = original
    assert _tables(conn) == []


def test_a_presented_name_that_is_not_a_string_is_history_rewrite() -> None:
    original = live.check_surname_overlay
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["presented"] = 1
        return result

    live.check_surname_overlay = noisy
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_surname_overlay = original
    assert _tables(conn) == []


def test_an_empty_presented_name_is_history_rewrite() -> None:
    original = live.check_surname_overlay
    conn = _private()

    def empty(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["presented"] = ""
        return result

    live.check_surname_overlay = empty
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_surname_overlay = original
    assert _tables(conn) == []


def test_a_presented_name_without_the_display_is_history_rewrite() -> None:
    original = live.check_surname_overlay
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["presented"] = "Jane Doe OpenAI"
        return result

    live.check_surname_overlay = other
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_surname_overlay = original
    assert _tables(conn) == []
    assert "Jane Doe OpenAI" not in _dump(conn)


def test_a_presented_name_with_two_extra_words_is_history_rewrite() -> None:
    original = live.check_surname_overlay
    conn = _private()

    def wide(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["presented"] = "John Smith Open AI"
        return result

    live.check_surname_overlay = wide
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_surname_overlay = original
    assert _tables(conn) == []
    assert "Open AI" not in _dump(conn)


def test_a_presented_name_with_no_overlay_word_is_history_rewrite() -> None:
    original = live.check_surname_overlay
    conn = _private()

    def bare(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["presented"] = "John Smith "
        return result

    live.check_surname_overlay = bare
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_surname_overlay = original
    assert _tables(conn) == []


def test_a_missing_anchor_is_history_rewrite() -> None:
    original = live.check_surname_overlay
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["uniqueness_anchor"]
        return result

    live.check_surname_overlay = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_surname_overlay = original
    assert _tables(conn) == []


def test_an_anchor_that_is_not_a_string_is_history_rewrite() -> None:
    original = live.check_surname_overlay
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["uniqueness_anchor"] = 1
        return result

    live.check_surname_overlay = noisy
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_surname_overlay = original
    assert _tables(conn) == []


def test_an_anchor_that_is_not_canonical_is_history_rewrite() -> None:
    original = live.check_surname_overlay
    conn = _private()

    def shifted(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["uniqueness_anchor"] = "OpenAI"
        return result

    live.check_surname_overlay = shifted
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_surname_overlay = original
    assert _tables(conn) == []
    assert "OpenAI" not in _dump(conn)


def test_a_missing_name_is_proof_bit_is_history_rewrite() -> None:
    original = live.check_surname_overlay
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["name_is_proof"]
        return result

    live.check_surname_overlay = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_surname_overlay = original
    assert _tables(conn) == []


def test_a_name_is_proof_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    original = live.check_surname_overlay
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["name_is_proof"] = 0
        return result

    live.check_surname_overlay = noisy
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_surname_overlay = original
    assert _tables(conn) == []


def test_a_name_used_as_proof_is_history_rewrite() -> None:
    original = live.check_surname_overlay
    conn = _private()

    def proof(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["name_is_proof"] = True
        return result

    live.check_surname_overlay = proof
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_surname_overlay = original
    assert _tables(conn) == []


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_surname_overlay
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_surname_overlay = noisy
    try:
        created = _store(conn)
    finally:
        live.check_surname_overlay = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_surname_overlay
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_surname_overlay = noisy
    try:
        created = _store(conn)
    finally:
        live.check_surname_overlay = original
    assert created["readable"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_surname_overlay
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_surname_overlay = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_surname_overlay = original
    assert _tables(conn) == []


def test_a_result_that_replaces_the_canonical_name_is_history_rewrite() -> None:
    original = live.check_surname_overlay
    conn = _private()

    def replaced(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["replaces_canonical"] = True
        return result

    live.check_surname_overlay = replaced
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_surname_overlay = original
    assert _tables(conn) == []


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_surname_overlay (
            kind, canonical_name_key, canonical_name_display, presented,
            uniqueness_anchor, name_is_proof, readable
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        row,
    )


def test_a_different_display_for_that_key_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "surname_overlay",
        "john smith",
        "john smith",
        "john smith OpenAI",
        "canonical",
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


def test_a_different_presented_name_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "surname_overlay",
        "john smith",
        "John Smith",
        "John Smith Anthropic",
        "canonical",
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


def test_a_different_anchor_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "surname_overlay",
        "john smith",
        "John Smith",
        "John Smith OpenAI",
        "overlay",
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


def test_a_different_name_is_proof_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "surname_overlay",
        "john smith",
        "John Smith",
        "John Smith OpenAI",
        "canonical",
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
        "surname_overlay",
        "john smith",
        "John Smith",
        "John Smith OpenAI",
        "canonical",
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
    original = live.check_surname_overlay
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "surname-overlay-secret"
        return result

    live.check_surname_overlay = leaked
    try:
        created = _store(conn)
    finally:
        live.check_surname_overlay = original
    assert created["kind"] == "surname_overlay"
    assert created["canonical_name_display"] == "John Smith"
    assert created["canonical_name_key"] == "john smith"
    assert created["presented"] == "John Smith OpenAI"
    assert created["uniqueness_anchor"] == "canonical"
    assert created["name_is_proof"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [JOHN]
    dumped = _dump(conn)
    assert "surname-overlay-secret" not in dumped
    assert "John Smith OpenAI" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_surname_overlay SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_surname_overlay")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [JOHN]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_surname_overlay(  # type: ignore[misc]
            conn,
            "John",
            "Smith",
            "OpenAI",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
