"""A display-label claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_display_label as label_check  # noqa: E402
import sprawl_live_display_label as live  # noqa: E402


COLUMNS = [
    "kind",
    "canonical_name_display",
    "name_is_proof",
    "readable",
    "local_only",
]

ALICE = (
    "display_label",
    "Alice Mercer",
    0,
    1,
    1,
)
FOLDED = (
    "display_label",
    "alice mercer",
    0,
    1,
    1,
)
ADA = (
    "display_label",
    "Ada Lovelace",
    0,
    1,
    1,
)

_FIELDS = {
    "canonical_display": "Alice Mercer",
    "display_label": "Alice",
    "presentation_name": "Support Two",
    "avatar_name": "Quartermaster Vex",
    "replaces_canonical": False,
    "avatar_hides_identity": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-display-label-")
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
    return live.store_display_label(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, canonical_name_display, name_is_proof, readable,
                local_only
            FROM live_display_label
            ORDER BY canonical_name_display
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except label_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], display: str) -> None:
    assert result["kind"] == "display_label"
    assert result["canonical_name_display"] == display
    assert result["local_only"] is True
    assert result["name_is_proof"] is False
    assert result["readable"] is True
    assert result["stored"] is False
    assert "display_label" not in result
    assert "presentation_name" not in result
    assert "avatar_name" not in result
    assert "replaces_canonical" not in result
    assert "avatar_hides_identity" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "canonical_name_key" not in result
    rendered = repr(result)
    assert "display-label-secret" not in rendered
    assert "label-secret" not in rendered
    assert "presentation-secret" not in rendered
    assert "avatar-secret" not in rendered
    assert "Support Two" not in rendered
    assert "Quartermaster Vex" not in rendered


def _stays_off(dumped: str) -> None:
    assert "display-label-secret" not in dumped
    assert "label-secret" not in dumped
    assert "presentation-secret" not in dumped
    assert "avatar-secret" not in dumped
    assert "Support Two" not in dumped
    assert "Quartermaster Vex" not in dumped
    assert "Alice2 Mercer" not in dumped
    assert "Alice Beth Mercer" not in dumped
    assert "J\u00f6hn Mercer" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "live_canonical_name" not in dumped
    assert "live_reserved_name" not in dumped
    assert "live_surname_overlay" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_canonical", canonical_display="Alice")
    _refuses(conn, "bad_canonical", canonical_display=None)
    _refuses(conn, "bad_canonical", canonical_display="")
    _refuses(conn, "bad_canonical", canonical_display="Alice2 Mercer")
    _refuses(conn, "bad_canonical", canonical_display="Alice Beth Mercer")
    _refuses(conn, "bad_canonical", canonical_display="J\u00f6hn Mercer")
    _refuses(conn, "bad_canonical", canonical_display="display-label-secret")
    _refuses(conn, "bad_label", display_label="")
    _refuses(conn, "bad_label", presentation_name="")
    _refuses(conn, "bad_label", avatar_name="")
    _refuses(conn, "replaces_canonical", replaces_canonical=True)
    _refuses(conn, "identity_hidden", avatar_hides_identity=True)
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance="yes")
    _refuses(conn, "dishonest_claim", routes_sol=None)
    _refuses(conn, "dishonest_claim", replaces_canonical=1)
    _refuses(conn, "dishonest_claim", avatar_hides_identity="no")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_claim_records_the_display_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created, "Alice Mercer")
    assert _tables(conn) == ["live_display_label"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_display_label)")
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
    _quiet(again, "Alice Mercer")
    other_label = _store(
        conn,
        display_label="label-secret",
        presentation_name="presentation-secret",
        avatar_name="avatar-secret",
    )
    _quiet(other_label, "Alice Mercer")
    omitted = live.store_display_label(
        conn,
        canonical_display="Alice Mercer",
        display_label="Alice",
        presentation_name="Support Two",
    )
    _quiet(omitted, "Alice Mercer")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    folded = _store(conn, canonical_display="alice mercer")
    _quiet(folded, "alice mercer")
    assert _rows(conn) == [ALICE, FOLDED]
    ada = _store(
        conn,
        canonical_display="Ada Lovelace",
        display_label="Ada",
        presentation_name="Countess",
        avatar_name="Analyst",
    )
    _quiet(ada, "Ada Lovelace")
    before = _dump(conn)
    changes = conn.total_changes
    repeated = _store(
        conn,
        canonical_display="Ada Lovelace",
        display_label="Countess",
        presentation_name="Ada",
        avatar_name=None,
    )
    _quiet(repeated, "Ada Lovelace")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ADA, ALICE, FOLDED]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_display_label" in dumped
    assert "Alice Mercer" in dumped
    assert "alice mercer" in dumped
    assert "Ada Lovelace" in dumped
    assert "Countess" not in dumped
    assert "Analyst" not in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_canonical", canonical_display="display-label-secret")
    _refuses(conn, "bad_label", display_label="")
    _refuses(conn, "replaces_canonical", replaces_canonical=True)
    _refuses(conn, "identity_hidden", avatar_hides_identity=True)
    _refuses(conn, "dishonest_claim", holds_sol="yes")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_display_label"
    ).fetchone()[0]
    assert count == 0
    assert "display-label-secret" not in before


def test_a_result_that_is_not_the_label_writes_nothing() -> None:
    original = live.check_display_label
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "label"
        return result

    live.check_display_label = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_display_label = original
    assert created["kind"] == "label"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_display_label
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_display_label = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_display_label = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_display_label
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_display_label = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_display_label = original
    assert _tables(conn) == []


def test_a_missing_display_is_history_rewrite() -> None:
    original = live.check_display_label
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["canonical_name_display"]
        return result

    live.check_display_label = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_display_label = original
    assert _tables(conn) == []


def test_a_display_that_is_not_a_string_is_history_rewrite() -> None:
    original = live.check_display_label
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["canonical_name_display"] = 1
        return result

    live.check_display_label = noisy
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_display_label = original
    assert _tables(conn) == []


def test_an_empty_display_is_history_rewrite() -> None:
    original = live.check_display_label
    conn = _private()

    def empty(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["canonical_name_display"] = ""
        return result

    live.check_display_label = empty
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_display_label = original
    assert _tables(conn) == []


def test_a_one_word_display_is_history_rewrite() -> None:
    original = live.check_display_label
    conn = _private()

    def short(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["canonical_name_display"] = "Alice"
        return result

    live.check_display_label = short
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_display_label = original
    assert _tables(conn) == []


def test_a_three_word_display_is_history_rewrite() -> None:
    original = live.check_display_label
    conn = _private()

    def wide(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["canonical_name_display"] = "Alice Beth Mercer"
        return result

    live.check_display_label = wide
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_display_label = original
    assert _tables(conn) == []
    assert "Alice Beth Mercer" not in _dump(conn)


def test_a_display_with_a_digit_is_history_rewrite() -> None:
    original = live.check_display_label
    conn = _private()

    def digit(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["canonical_name_display"] = "Alice2 Mercer"
        return result

    live.check_display_label = digit
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_display_label = original
    assert _tables(conn) == []
    assert "Alice2 Mercer" not in _dump(conn)


def test_a_display_with_a_blank_word_is_history_rewrite() -> None:
    original = live.check_display_label
    conn = _private()

    def blank(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["canonical_name_display"] = "Alice "
        return result

    live.check_display_label = blank
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_display_label = original
    assert _tables(conn) == []


def test_a_display_with_a_non_ascii_letter_is_history_rewrite() -> None:
    original = live.check_display_label
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["canonical_name_display"] = "J\u00f6hn Mercer"
        return result

    live.check_display_label = marked
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_display_label = original
    assert _tables(conn) == []
    assert "J\u00f6hn Mercer" not in _dump(conn)


def test_a_missing_local_only_bit_is_history_rewrite() -> None:
    original = live.check_display_label
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["local_only"]
        return result

    live.check_display_label = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_display_label = original
    assert _tables(conn) == []


def test_a_local_only_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    original = live.check_display_label
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["local_only"] = 1
        return result

    live.check_display_label = noisy
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_display_label = original
    assert _tables(conn) == []


def test_a_display_that_is_not_local_is_history_rewrite() -> None:
    original = live.check_display_label
    conn = _private()

    def published(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["local_only"] = False
        return result

    live.check_display_label = published
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_display_label = original
    assert _tables(conn) == []


def test_a_missing_name_is_proof_bit_is_history_rewrite() -> None:
    original = live.check_display_label
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["name_is_proof"]
        return result

    live.check_display_label = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_display_label = original
    assert _tables(conn) == []


def test_a_name_is_proof_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    original = live.check_display_label
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["name_is_proof"] = 0
        return result

    live.check_display_label = noisy
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_display_label = original
    assert _tables(conn) == []


def test_a_name_used_as_proof_is_history_rewrite() -> None:
    original = live.check_display_label
    conn = _private()

    def proof(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["name_is_proof"] = True
        return result

    live.check_display_label = proof
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_display_label = original
    assert _tables(conn) == []


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_display_label
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_display_label = noisy
    try:
        created = _store(conn)
    finally:
        live.check_display_label = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_display_label
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_display_label = noisy
    try:
        created = _store(conn)
    finally:
        live.check_display_label = original
    assert created["readable"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_display_label
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_display_label = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_display_label = original
    assert _tables(conn) == []


def test_a_result_that_replaces_the_canonical_name_is_history_rewrite() -> None:
    original = live.check_display_label
    conn = _private()

    def replaced(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["replaces_canonical"] = True
        return result

    live.check_display_label = replaced
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_display_label = original
    assert _tables(conn) == []


def test_a_result_that_hides_identity_is_history_rewrite() -> None:
    original = live.check_display_label
    conn = _private()

    def hidden(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["avatar_hides_identity"] = True
        return result

    live.check_display_label = hidden
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_display_label = original
    assert _tables(conn) == []


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_display_label (
            kind, canonical_name_display, name_is_proof, readable, local_only
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_a_different_local_only_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "display_label",
        "Alice Mercer",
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
        "display_label",
        "Alice Mercer",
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
        "display_label",
        "Alice Mercer",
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
    original = live.check_display_label
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "display-label-secret"
        result["display_label"] = "label-secret"
        result["presentation_name"] = "presentation-secret"
        result["avatar_name"] = "avatar-secret"
        return result

    live.check_display_label = leaked
    try:
        created = _store(conn)
    finally:
        live.check_display_label = original
    assert created["kind"] == "display_label"
    assert created["canonical_name_display"] == "Alice Mercer"
    assert created["local_only"] is True
    assert created["name_is_proof"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [ALICE]
    dumped = _dump(conn)
    assert "display-label-secret" not in dumped
    assert "label-secret" not in dumped
    assert "presentation-secret" not in dumped
    assert "avatar-secret" not in dumped
    assert "Alice Mercer" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_display_label SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_display_label")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ALICE]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_display_label(  # type: ignore[misc]
            conn,
            "Alice Mercer",
            "Alice",
            "Support Two",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
