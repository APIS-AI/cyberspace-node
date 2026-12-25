"""A vault migration is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_vault_migration as live  # noqa: E402
import sprawl_vault_migration as migration_check  # noqa: E402


COLUMNS = [
    "kind",
    "subject_id",
    "blocked",
    "legible",
    "hostage",
    "readable",
]

ROW = (
    "vault_migration",
    "subject-1",
    0,
    1,
    0,
    1,
)
BLANK_SUBJECT = (
    "vault_migration",
    " ",
    0,
    1,
    0,
    1,
)
BLOCKED = (
    "vault_migration",
    "subject-1",
    1,
    1,
    0,
    1,
)
OTHER_SUBJECT = (
    "vault_migration",
    "subject-2",
    0,
    1,
    0,
    1,
)
FAR = (
    "vault_migration",
    "subject-3",
    1,
    1,
    0,
    1,
)
STORED = [
    BLANK_SUBJECT,
    ROW,
    BLOCKED,
    OTHER_SUBJECT,
    FAR,
]


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "subject_id": "subject-1",
        "records_exportable": True,
        "payload_refs_exportable": True,
        "rewrites_history": False,
        "blocked": False,
        "reason": "",
        "hostage": False,
        "seamless_required": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-vault-migration-")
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
    fields = _input(**overrides)
    return live.store_vault_migration(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, subject_id, blocked, legible, hostage, readable
            FROM live_vault_migration
            ORDER BY subject_id, blocked
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except migration_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    subject_id: str = "subject-1",
    blocked: bool = False,
) -> None:
    assert result == {
        "kind": "vault_migration",
        "readable": True,
        "stored": False,
        "legible": True,
        "hostage": False,
        "subject_id": subject_id,
        "blocked": blocked,
    }
    assert "reason" not in result
    assert "records_exportable" not in result
    assert "payload_refs_exportable" not in result
    assert "rewrites_history" not in result
    assert "seamless_required" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "session_id" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "migration-secret" not in rendered
    assert "migration-unstored" not in rendered
    assert "migration-reason" not in rendered


def _stays_off(dumped: str) -> None:
    assert "migration-secret" not in dumped
    assert "migration-unstored" not in dumped
    assert "migration-reason" not in dumped
    assert "records_exportable" not in dumped
    assert "payload_refs_exportable" not in dumped
    assert "rewrites_history" not in dumped
    assert "seamless_required" not in dumped
    assert "silent_block" not in dumped
    assert "not_exportable" not in dumped
    assert "refs_not_exportable" not in dumped
    assert "rewrite_history" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "session_id" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(
        conn,
        "bad_subject",
        subject_id="",
        records_exportable=1,
    )
    _refuses(conn, "bad_subject", subject_id=None)
    _refuses(conn, "bad_subject", subject_id=1)
    _refuses(conn, "bad_subject", subject_id=b"subject-1")
    _refuses(conn, "not_exportable", records_exportable=False)
    _refuses(conn, "refs_not_exportable", payload_refs_exportable=False)
    _refuses(conn, "rewrite_history", rewrites_history=True)
    _refuses(conn, "silent_block", blocked=True, reason="")
    _refuses(conn, "hostage", hostage=True)
    _refuses(conn, "seamless_required", seamless_required=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", records_exportable=1)
    _refuses(conn, "dishonest_claim", records_exportable="migration-secret")
    _refuses(conn, "dishonest_claim", payload_refs_exportable="migration-unstored")
    _refuses(conn, "dishonest_claim", rewrites_history=1)
    _refuses(conn, "dishonest_claim", blocked="migration-secret")
    _refuses(conn, "dishonest_claim", blocked=1)
    _refuses(conn, "dishonest_claim", blocked=None)
    _refuses(conn, "dishonest_claim", reason=1)
    _refuses(conn, "dishonest_claim", reason=None)
    _refuses(conn, "dishonest_claim", hostage=1)
    _refuses(conn, "dishonest_claim", seamless_required=0)
    _refuses(conn, "dishonest_claim", holds_sol="yes")
    _refuses(conn, "dishonest_claim", writes_balance=None)
    _refuses(conn, "dishonest_claim", routes_sol=0)
    _refuses(
        conn,
        "not_exportable",
        records_exportable=False,
        rewrites_history=True,
    )
    _refuses(conn, "rewrite_history", rewrites_history=True, hostage=True)
    _refuses(conn, "hostage", hostage=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(
        conn,
        "silent_block",
        blocked=True,
        reason="",
        seamless_required=True,
    )


def _record_each(conn: sqlite3.Connection) -> None:
    blank = _store(conn, subject_id=" ")
    _quiet(blank, " ")
    blocked = _store(
        conn,
        blocked=True,
        reason="migration-reason",
    )
    _quiet(blocked, blocked=True)
    other = _store(conn, subject_id="subject-2", reason="migration-reason")
    _quiet(other, "subject-2")
    far = _store(
        conn,
        subject_id="subject-3",
        blocked=True,
        reason="migration-reason",
    )
    _quiet(far, "subject-3", True)


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_vault_migration"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_vault_migration)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "key" not in lowered
        assert "balance" not in lowered
        assert "solana" not in lowered
        assert "session" not in lowered
        assert "sale" not in lowered
        assert "reason" not in lowered
        assert "export" not in lowered
        assert "rewrite" not in lowered
        assert "history" not in lowered
        assert "seamless" not in lowered
        assert "payload" not in lowered
        assert "byte" not in lowered
        assert "merchant" not in lowered
        assert "forever" not in lowered
        assert "destination" not in lowered
        assert "home" not in lowered
        assert "owner" not in lowered
        assert "vault" not in lowered
        assert "ref" not in lowered
        assert "sol" not in lowered
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        records_exportable=True,
        payload_refs_exportable=True,
        rewrites_history=False,
        hostage=False,
        seamless_required=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    noted = _store(conn, reason="migration-reason")
    _quiet(noted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _record_each(conn)
    repeat = _store(
        conn,
        subject_id="subject-3",
        blocked=True,
        reason="migration-unstored",
        holds_sol=False,
        routes_sol=False,
    )
    _quiet(repeat, "subject-3", True)
    blank_again = _store(conn, subject_id=" ", rewrites_history=False)
    _quiet(blank_again, " ")
    blocked_again = _store(
        conn,
        blocked=True,
        reason=" ",
        records_exportable=True,
        payload_refs_exportable=True,
    )
    _quiet(blocked_again, blocked=True)
    _refuse_all(conn)
    assert _rows(conn) == STORED
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_vault_migration" in dumped
    assert "vault_migration" in dumped
    assert "subject-1" in dumped
    assert "subject-2" in dumped
    assert "subject-3" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_subject", subject_id="")
    _refuses(conn, "not_exportable", records_exportable=False)
    _refuses(conn, "refs_not_exportable", payload_refs_exportable=False)
    _refuses(conn, "rewrite_history", rewrites_history=True)
    _refuses(conn, "silent_block", blocked=True, reason="")
    _refuses(conn, "hostage", hostage=True)
    _refuses(conn, "seamless_required", seamless_required=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", records_exportable="migration-secret")
    _refuses(conn, "dishonest_claim", reason=1)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_vault_migration").fetchone()[0]
    assert count == 0
    assert "migration-secret" not in before
    assert "migration-unstored" not in before


def test_a_result_that_is_not_a_migration_writes_nothing() -> None:
    original = live.check_vault_migration
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "migration"
        return result

    live.check_vault_migration = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_vault_migration = original
    assert created["kind"] == "migration"
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_vault_migration
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_vault_migration = missing
    try:
        created = _store(conn)
    finally:
        live.check_vault_migration = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_vault_migration
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_vault_migration = noisy
    try:
        created = _store(conn)
    finally:
        live.check_vault_migration = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_vault_migration
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_vault_migration = missing
    try:
        created = _store(conn)
    finally:
        live.check_vault_migration = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_vault_migration
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_vault_migration = noisy
    try:
        created = _store(conn)
    finally:
        live.check_vault_migration = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_vault_migration
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_vault_migration = missing
    try:
        created = _store(conn)
    finally:
        live.check_vault_migration = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_vault_migration
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_vault_migration = noisy
    try:
        created = _store(conn)
    finally:
        live.check_vault_migration = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_vault_migration

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_vault_migration = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_vault_migration = original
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


def test_a_missing_subject_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["subject_id"]

    _swap(conn, missing)


def test_an_empty_subject_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["subject_id"] = ""

    _swap(conn, empty)


def test_a_subject_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("subject-1",), b"subject-1"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["subject_id"] = value

        _swap(conn, noisy)


def test_a_missing_blocked_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["blocked"]

    _swap(conn, missing)


def test_a_blocked_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["blocked"] = value

        _swap(conn, noisy)


def test_a_missing_legible_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["legible"]

    _swap(conn, missing)


def test_a_false_legible_bit_is_history_rewrite() -> None:
    conn = _private()

    def unreadable(result: dict[str, object]) -> None:
        result["legible"] = False

    _swap(conn, unreadable)


def test_a_legible_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["legible"] = value

        _swap(conn, noisy)


def test_a_missing_hostage_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["hostage"]

    _swap(conn, missing)


def test_a_true_hostage_bit_is_history_rewrite() -> None:
    conn = _private()

    def held(result: dict[str, object]) -> None:
        result["hostage"] = True

    _swap(conn, held)


def test_a_hostage_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["hostage"] = value

        _swap(conn, noisy)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "records_exportable",
        "payload_refs_exportable",
        "rewrites_history",
        "seamless_required",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    )
    for name in names:
        conn = _private()

        def named(result: dict[str, object], flag: str = name) -> None:
            result[flag] = True

        _swap(conn, named)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["records_exportable"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_vault_migration (
            kind, subject_id, blocked, legible, hostage, readable
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, ROW)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    noted = _store(conn, reason="migration-reason")
    _quiet(noted)
    explicit = _store(
        conn,
        records_exportable=True,
        payload_refs_exportable=True,
        rewrites_history=False,
        seamless_required=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    assert "migration-secret" not in before
    assert "migration-reason" not in before


def test_a_different_legible_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "vault_migration",
        "subject-1",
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


def test_a_different_hostage_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "vault_migration",
        "subject-1",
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


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "vault_migration",
        "subject-1",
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


def test_a_whitespace_subject_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, subject_id=" ")
    _quiet(created, " ")
    again = _store(conn, subject_id=" ", holds_sol=False)
    _quiet(again, " ")
    assert _rows(conn) == [BLANK_SUBJECT, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_blocked_bit_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, blocked=True, reason="migration-reason")
    _quiet(created, blocked=True)
    again = _store(
        conn,
        blocked=True,
        reason="migration-unstored",
        records_exportable=True,
        holds_sol=False,
    )
    _quiet(again, blocked=True)
    assert _rows(conn) == [ROW, BLOCKED]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_subject_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, subject_id="subject-2", reason="migration-reason")
    _quiet(created, "subject-2")
    again = _store(conn, subject_id="subject-2", seamless_required=False)
    _quiet(again, "subject-2")
    assert _rows(conn) == [ROW, OTHER_SUBJECT]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_subject_is_the_row() -> None:
    original = live.check_vault_migration
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["subject_id"] = "subject-2"
        return result

    live.check_vault_migration = marked
    try:
        seen = _store(conn)
        _quiet(seen, "subject-2")
    finally:
        live.check_vault_migration = original
    assert _rows(conn) == [OTHER_SUBJECT]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_blocked_bit_is_the_row() -> None:
    original = live.check_vault_migration
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["blocked"] = True
        return result

    live.check_vault_migration = marked
    try:
        seen = _store(conn)
        _quiet(seen, blocked=True)
    finally:
        live.check_vault_migration = original
    assert _rows(conn) == [BLOCKED]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_vault_migration
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "migration-secret"
        result["note"] = "migration-unstored"
        result["reason"] = "migration-reason"
        result["records_exportable"] = False
        result["payload_refs_exportable"] = False
        result["rewrites_history"] = False
        result["seamless_required"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_vault_migration = leaked
    try:
        created = _store(conn)
        other = _store(
            conn,
            subject_id="subject-3",
            blocked=True,
            reason="migration-reason",
        )
    finally:
        live.check_vault_migration = original
    assert created["kind"] == "vault_migration"
    assert created["subject_id"] == "subject-1"
    assert created["blocked"] is False
    assert created["legible"] is True
    assert created["hostage"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["subject_id"] == "subject-3"
    assert other["blocked"] is True
    assert other["legible"] is True
    assert other["hostage"] is False
    assert other["stored"] is False
    assert _rows(conn) == [ROW, FAR]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "vault_migration" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_vault_migration SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_vault_migration")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_a_body_is_not_a_parameter() -> None:
    conn = _private()
    try:
        live.store_vault_migration(  # type: ignore[call-arg]
            conn,
            subject_id="subject-1",
            body="migration-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_subject_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_migration(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("subject")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_migration(  # type: ignore[misc]
            conn,
            "subject-1",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_vault_migration(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
