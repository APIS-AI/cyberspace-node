"""A retention-log claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_retention_log as live  # noqa: E402
import sprawl_retention_log as log_check  # noqa: E402


COLUMNS = [
    "kind",
    "purpose",
    "minimized",
    "readable",
]

HEALTH = ("retention_log", "health", 1, 1)
ABUSE = ("retention_log", "abuse", 1, 1)
APPLICATION = ("retention_log", "application", 1, 1)

_HEALTH = {
    "purpose": "health",
    "plaintext_dm": False,
    "blind_identity_correlation": False,
    "raw_ciphertext_dump": False,
    "stable_ip_identity_pair": False,
    "debug_explicit": False,
    "debug_time_bounded": False,
    "abuse_narrow": False,
    "abuse_time_bounded": False,
    "indefinite": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}

_ABUSE = {
    "purpose": "abuse",
    "plaintext_dm": False,
    "blind_identity_correlation": False,
    "raw_ciphertext_dump": False,
    "stable_ip_identity_pair": False,
    "debug_explicit": False,
    "debug_time_bounded": False,
    "abuse_narrow": True,
    "abuse_time_bounded": True,
    "indefinite": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}

_APPLICATION = {
    "purpose": "application",
    "plaintext_dm": False,
    "blind_identity_correlation": False,
    "raw_ciphertext_dump": False,
    "stable_ip_identity_pair": False,
    "debug_explicit": False,
    "debug_time_bounded": False,
    "abuse_narrow": False,
    "abuse_time_bounded": False,
    "indefinite": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-retention-log-")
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
    fields = dict(_HEALTH)
    fields.update(overrides)
    return live.store_retention_log(conn, **fields)  # type: ignore[arg-type]


def _store_abuse(
    conn: sqlite3.Connection, **overrides: object
) -> dict[str, object]:
    fields = dict(_ABUSE)
    fields.update(overrides)
    return live.store_retention_log(conn, **fields)  # type: ignore[arg-type]


def _store_application(
    conn: sqlite3.Connection, **overrides: object
) -> dict[str, object]:
    fields = dict(_APPLICATION)
    fields.update(overrides)
    return live.store_retention_log(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, purpose, minimized, readable
            FROM live_retention_log
            ORDER BY purpose
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except log_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _refuses_abuse(
    conn: sqlite3.Connection, code: str, **overrides: object
) -> None:
    try:
        _store_abuse(conn, **overrides)
    except log_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], purpose: str) -> None:
    assert result == {
        "kind": "retention_log",
        "readable": True,
        "stored": False,
        "purpose": purpose,
        "minimized": True,
    }
    assert "plaintext_dm" not in result
    assert "blind_identity_correlation" not in result
    assert "raw_ciphertext_dump" not in result
    assert "stable_ip_identity_pair" not in result
    assert "debug_explicit" not in result
    assert "debug_time_bounded" not in result
    assert "abuse_narrow" not in result
    assert "abuse_time_bounded" not in result
    assert "indefinite" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "retention-log-secret" not in rendered
    assert "plaintext-dm-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "plaintext_dm" not in dumped
    assert "blind_identity_correlation" not in dumped
    assert "raw_ciphertext_dump" not in dumped
    assert "stable_ip_identity_pair" not in dumped
    assert "debug_explicit" not in dumped
    assert "debug_time_bounded" not in dumped
    assert "abuse_narrow" not in dumped
    assert "abuse_time_bounded" not in dumped
    assert "indefinite" not in dumped
    assert "retention-log-secret" not in dumped
    assert "plaintext-dm-secret" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "live_ip_retention" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "plaintext_dm", plaintext_dm=True)
    _refuses(conn, "blind_identity", blind_identity_correlation=True)
    _refuses(conn, "ciphertext_dump", raw_ciphertext_dump=True)
    _refuses(conn, "ip_identity_pair", stable_ip_identity_pair=True)
    _refuses(conn, "indefinite", indefinite=True)
    _refuses(conn, "bad_purpose", purpose="forever")
    _refuses(conn, "bad_purpose", purpose="")
    _refuses(conn, "bad_purpose", purpose=None)
    _refuses(conn, "bad_purpose", purpose=1)
    _refuses(conn, "unbounded_debug", debug_explicit=True)
    _refuses(conn, "dishonest_claim", debug_time_bounded=True)
    _refuses(conn, "unbounded_abuse", purpose="abuse")
    _refuses(conn, "unbounded_abuse", purpose="abuse", abuse_narrow=True)
    _refuses(conn, "unbounded_abuse", purpose="abuse", abuse_time_bounded=True)
    _refuses(conn, "dishonest_claim", plaintext_dm=1)
    _refuses(conn, "dishonest_claim", blind_identity_correlation="yes")
    _refuses(conn, "dishonest_claim", raw_ciphertext_dump=None)
    _refuses(conn, "dishonest_claim", stable_ip_identity_pair=0)
    _refuses(conn, "dishonest_claim", indefinite="no")
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance="yes")
    _refuses(conn, "dishonest_claim", routes_sol=None)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses_abuse(conn, "indefinite", indefinite=True)
    _refuses_abuse(conn, "plaintext_dm", plaintext_dm=True)
    _refuses_abuse(conn, "unbounded_debug", debug_explicit=True)
    _refuses_abuse(conn, "holds_sol", holds_sol=True)
    _refuses_abuse(
        conn,
        "ciphertext_dump",
        purpose="application",
        abuse_narrow=False,
        abuse_time_bounded=False,
        raw_ciphertext_dump=True,
    )


def test_a_claim_records_the_purpose_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created, "health")
    assert _tables(conn) == ["live_retention_log"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_retention_log)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "plaintext" not in lowered
        assert "ciphertext" not in lowered
        assert "identity" not in lowered
        assert "debug" not in lowered
        assert "narrow" not in lowered
        assert "indefinite" not in lowered
        assert "pair" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert "sol" not in lowered
    applied = _store_application(conn)
    _quiet(applied, "application")
    abused = _store_abuse(conn)
    _quiet(abused, "abuse")
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again, "health")
    debugged = _store(conn, debug_explicit=True, debug_time_bounded=True)
    _quiet(debugged, "health")
    again_abuse = _store_abuse(
        conn, debug_explicit=True, debug_time_bounded=True
    )
    _quiet(again_abuse, "abuse")
    again_application = _store_application(
        conn, debug_explicit=True, debug_time_bounded=True
    )
    _quiet(again_application, "application")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ABUSE, APPLICATION, HEALTH]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_retention_log" in dumped
    assert "retention_log" in dumped
    assert "health" in dumped
    assert "abuse" in dumped
    assert "application" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "plaintext_dm", plaintext_dm=True)
    _refuses(conn, "blind_identity", blind_identity_correlation=True)
    _refuses(conn, "ciphertext_dump", raw_ciphertext_dump=True)
    _refuses(conn, "ip_identity_pair", stable_ip_identity_pair=True)
    _refuses(conn, "indefinite", indefinite=True)
    _refuses(conn, "bad_purpose", purpose="forever")
    _refuses(conn, "unbounded_debug", debug_explicit=True)
    _refuses(conn, "unbounded_abuse", purpose="abuse")
    _refuses(conn, "dishonest_claim", plaintext_dm=None)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_retention_log").fetchone()[0]
    assert count == 0
    assert "plaintext_dm" not in before
    assert "retention-log-secret" not in before
    assert "plaintext-dm-secret" not in before


def test_a_result_that_is_not_a_retention_log_writes_nothing() -> None:
    original = live.check_retention_log
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "log"
        return result

    live.check_retention_log = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_retention_log = original
    assert created["kind"] == "log"
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_retention_log

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_retention_log = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_retention_log = original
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


def test_a_minimized_bit_that_is_not_true_is_history_rewrite() -> None:
    conn = _private()

    def open_log(result: dict[str, object]) -> None:
        result["minimized"] = False

    _swap(conn, open_log)


def test_a_missing_minimized_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["minimized"]

    _swap(conn, missing)


def test_a_minimized_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["minimized"] = 1

    _swap(conn, noisy)


def test_a_missing_purpose_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["purpose"]

    _swap(conn, missing)


def test_an_empty_purpose_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["purpose"] = ""

    _swap(conn, empty)


def test_a_purpose_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["purpose"] = 1

    _swap(conn, noisy)


def test_a_bad_purpose_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def forever(result: dict[str, object]) -> None:
        result["purpose"] = "forever"

    _swap(conn, forever)


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_retention_log
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_retention_log = noisy
    try:
        created = _store(conn)
    finally:
        live.check_retention_log = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_retention_log
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_retention_log = noisy
    try:
        created = _store(conn)
    finally:
        live.check_retention_log = original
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


def test_a_closed_flag_on_the_result_is_history_rewrite() -> None:
    names = (
        "plaintext_dm",
        "blind_identity_correlation",
        "raw_ciphertext_dump",
        "stable_ip_identity_pair",
        "debug_explicit",
        "debug_time_bounded",
        "abuse_narrow",
        "abuse_time_bounded",
        "indefinite",
    )
    for name in names:
        conn = _private()

        def leaked(result: dict[str, object], flag: str = name) -> None:
            result[flag] = True

        _swap(conn, leaked)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["plaintext_dm"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_retention_log (
            kind, purpose, minimized, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, HEALTH)
    _plant(conn, ABUSE)
    _plant(conn, APPLICATION)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, debug_explicit=True, debug_time_bounded=True)
    _quiet(again, "health")
    abused = _store_abuse(conn)
    _quiet(abused, "abuse")
    applied = _store_application(conn)
    _quiet(applied, "application")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ABUSE, APPLICATION, HEALTH]


def test_a_different_minimized_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("retention_log", "health", 0, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("retention_log", "abuse", 1, 0)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses_abuse(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_the_other_purpose_still_writes_when_one_row_is_wrong() -> None:
    conn = _private()
    planted = ("retention_log", "health", 0, 1)
    _plant(conn, planted)
    applied = _store_application(conn)
    _quiet(applied, "application")
    abused = _store_abuse(conn)
    _quiet(abused, "abuse")
    assert _rows(conn) == [ABUSE, APPLICATION, planted]
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_retention_log
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "retention-log-secret"
        result["body"] = "plaintext-dm-secret"
        result["plaintext_dm"] = False
        result["blind_identity_correlation"] = False
        result["raw_ciphertext_dump"] = False
        result["stable_ip_identity_pair"] = False
        result["debug_explicit"] = False
        result["debug_time_bounded"] = False
        result["abuse_narrow"] = False
        result["abuse_time_bounded"] = False
        result["indefinite"] = False
        result["holds_sol"] = False
        return result

    live.check_retention_log = leaked
    try:
        created = _store(conn)
        abused = _store_abuse(conn)
        applied = _store_application(conn)
    finally:
        live.check_retention_log = original
    assert created["kind"] == "retention_log"
    assert created["purpose"] == "health"
    assert created["minimized"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert abused["purpose"] == "abuse"
    assert applied["purpose"] == "application"
    assert _rows(conn) == [ABUSE, APPLICATION, HEALTH]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "retention_log" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_retention_log SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_retention_log")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [HEALTH]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_retention_log(  # type: ignore[misc]
            conn,
            "health",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_retention_log(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
