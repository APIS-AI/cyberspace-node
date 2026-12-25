"""An authority bootstrap is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_authority_bootstrap as bootstrap_check  # noqa: E402
import sprawl_live_authority_bootstrap as live  # noqa: E402


COLUMNS = [
    "authority_identity",
    "surname",
    "stricter_than_participant",
    "readable",
]

KIMMY = ("Kimmy", "APIS", 1, 1)
CHAD = ("Chad", "APIS", 1, 1)

_FIELDS = {
    "authority_identity": "Kimmy",
    "surname": "APIS",
    "ordinary_participant": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-authority-bootstrap-")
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
    return live.store_authority_bootstrap(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT authority_identity, surname, stricter_than_participant,
                   readable
            FROM live_authority_bootstrap
            ORDER BY authority_identity
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except bootstrap_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], authority_identity: str) -> None:
    assert result == {
        "kind": "authority_bootstrap",
        "readable": True,
        "stored": False,
        "stricter_than_participant": True,
        "authority_identity": authority_identity,
        "surname": "APIS",
    }
    assert "ordinary_participant" not in result
    rendered = repr(result)
    assert "identity-bootstrap-secret" not in rendered
    assert "surname-bootstrap-secret" not in rendered
    assert "kimmy" not in rendered
    assert "Claude" not in rendered


def _stays_off(dumped: str) -> None:
    assert "identity-bootstrap-secret" not in dumped
    assert "surname-bootstrap-secret" not in dumped
    assert "kimmy" not in dumped
    assert "chad" not in dumped
    assert "Claude" not in dumped
    assert "Kimmy APIS" not in dumped
    assert "Kimmy " not in dumped
    assert "APIS " not in dumped
    assert "apis" not in dumped
    assert "Apis" not in dumped
    assert "ordinary_participant" not in dumped
    assert "lamport" not in dumped
    assert "balance" not in dumped
    assert "live_local_key_storage" not in dumped
    assert "participant_positions" not in dumped


def test_an_identity_records_the_claim_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created, "Kimmy")
    assert _tables(conn) == ["live_authority_bootstrap"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_authority_bootstrap)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "ordinary" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert "private" not in lowered
        assert "grant" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, ordinary_participant=False)
    _quiet(again, "Kimmy")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    other = _store(conn, authority_identity="Chad")
    _quiet(other, "Chad")
    again_other = _store(conn, authority_identity="Chad", surname="APIS")
    _quiet(again_other, "Chad")
    again_first = _store(conn)
    _quiet(again_first, "Kimmy")
    assert conn.total_changes == changes + 1
    _refuses(conn, "not_authority", authority_identity="identity-bootstrap-secret")
    _refuses(conn, "not_authority", authority_identity="kimmy")
    _refuses(conn, "not_authority", authority_identity="chad")
    _refuses(conn, "not_authority", authority_identity="Claude")
    _refuses(conn, "not_authority", authority_identity="APIS")
    _refuses(conn, "not_authority", authority_identity="")
    _refuses(conn, "not_authority", authority_identity=None)
    _refuses(conn, "not_authority", authority_identity="Kimmy APIS")
    _refuses(conn, "not_authority", authority_identity="Kimmy ")
    _refuses(conn, "not_authority", authority_identity=1)
    _refuses(conn, "bad_surname", surname="surname-bootstrap-secret")
    _refuses(conn, "bad_surname", surname="apis")
    _refuses(conn, "bad_surname", surname="Apis")
    _refuses(conn, "bad_surname", surname="API")
    _refuses(conn, "bad_surname", surname="")
    _refuses(conn, "bad_surname", surname=None)
    _refuses(conn, "bad_surname", surname="APIS ")
    _refuses(conn, "bad_surname", surname="Kimmy")
    _refuses(conn, "ordinary_key", ordinary_participant=True)
    _refuses(
        conn,
        "ordinary_key",
        authority_identity="Chad",
        ordinary_participant=True,
    )
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=1)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "dishonest_claim", holds_sol=0)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert conn.total_changes == changes + 1
    assert _rows(conn) == [CHAD, KIMMY]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_authority_bootstrap" in dumped


def test_a_default_surname_records_apis() -> None:
    conn = _private()
    created = live.store_authority_bootstrap(conn, authority_identity="Chad")
    _quiet(created, "Chad")
    assert _rows(conn) == [CHAD]


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("not_authority", {"authority_identity": "identity-bootstrap-secret"}),
        ("not_authority", {"authority_identity": "kimmy"}),
        ("not_authority", {"authority_identity": "chad"}),
        ("not_authority", {"authority_identity": "Claude"}),
        ("not_authority", {"authority_identity": "APIS"}),
        ("not_authority", {"authority_identity": ""}),
        ("not_authority", {"authority_identity": None}),
        ("not_authority", {"authority_identity": "Kimmy APIS"}),
        ("not_authority", {"authority_identity": "Kimmy "}),
        ("not_authority", {"authority_identity": 1}),
        ("bad_surname", {"surname": "surname-bootstrap-secret"}),
        ("bad_surname", {"surname": "apis"}),
        ("bad_surname", {"surname": "Apis"}),
        ("bad_surname", {"surname": "API"}),
        ("bad_surname", {"surname": ""}),
        ("bad_surname", {"surname": None}),
        ("bad_surname", {"surname": "APIS "}),
        ("bad_surname", {"surname": "Kimmy"}),
        ("ordinary_key", {"ordinary_participant": True}),
        (
            "ordinary_key",
            {"authority_identity": "Chad", "ordinary_participant": True},
        ),
        ("dishonest_claim", {"holds_sol": None}),
        ("dishonest_claim", {"writes_balance": 1}),
        ("dishonest_claim", {"routes_sol": "no"}),
        ("dishonest_claim", {"holds_sol": 0}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "Kimmy" not in dumped
    assert "Chad" not in dumped
    assert "APIS" not in dumped
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "not_authority", authority_identity="identity-bootstrap-secret")
    _refuses(conn, "bad_surname", surname="surname-bootstrap-secret")
    _refuses(conn, "ordinary_key", ordinary_participant=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_authority_bootstrap"
    ).fetchone()[0]
    assert count == 0
    assert "identity-bootstrap-secret" not in before
    assert "Kimmy" not in before


def test_a_result_that_is_not_a_bootstrap_writes_nothing() -> None:
    original = live.check_authority_bootstrap
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "bootstrap"
        return result

    live.check_authority_bootstrap = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_authority_bootstrap = original
    assert created["kind"] == "bootstrap"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_authority_bootstrap
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_authority_bootstrap = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_authority_bootstrap = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_authority_bootstrap
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_authority_bootstrap = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_authority_bootstrap = original
    assert _tables(conn) == []


def test_a_missing_identity_is_history_rewrite() -> None:
    original = live.check_authority_bootstrap
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["authority_identity"]
        return result

    live.check_authority_bootstrap = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_authority_bootstrap = original
    assert _tables(conn) == []


def test_an_empty_identity_is_history_rewrite() -> None:
    original = live.check_authority_bootstrap
    conn = _private()

    def empty(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["authority_identity"] = ""
        return result

    live.check_authority_bootstrap = empty
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_authority_bootstrap = original
    assert _tables(conn) == []


def test_an_identity_that_is_not_a_string_is_history_rewrite() -> None:
    original = live.check_authority_bootstrap
    conn = _private()

    def boolean(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["authority_identity"] = True
        return result

    def number(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["authority_identity"] = 1
        return result

    live.check_authority_bootstrap = boolean
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_authority_bootstrap = original
    live.check_authority_bootstrap = number
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_authority_bootstrap = original
    assert _tables(conn) == []


def test_a_missing_surname_is_history_rewrite() -> None:
    original = live.check_authority_bootstrap
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["surname"]
        return result

    live.check_authority_bootstrap = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_authority_bootstrap = original
    assert _tables(conn) == []


def test_a_surname_that_is_not_apis_is_history_rewrite() -> None:
    original = live.check_authority_bootstrap
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["surname"] = "surname-bootstrap-secret"
        return result

    live.check_authority_bootstrap = other
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_authority_bootstrap = original
    assert _tables(conn) == []
    assert "surname-bootstrap-secret" not in _dump(conn)


def test_a_surname_that_is_not_a_string_is_history_rewrite() -> None:
    original = live.check_authority_bootstrap
    conn = _private()

    def number(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["surname"] = 1
        return result

    live.check_authority_bootstrap = number
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_authority_bootstrap = original
    assert _tables(conn) == []


def test_a_stricter_bit_that_is_not_true_is_history_rewrite() -> None:
    original = live.check_authority_bootstrap
    conn = _private()

    def plain(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stricter_than_participant"] = False
        return result

    live.check_authority_bootstrap = plain
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_authority_bootstrap = original
    assert _tables(conn) == []


def test_a_missing_stricter_bit_writes_nothing() -> None:
    original = live.check_authority_bootstrap
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stricter_than_participant"]
        return result

    live.check_authority_bootstrap = missing
    try:
        created = _store(conn)
    finally:
        live.check_authority_bootstrap = original
    assert "stricter_than_participant" not in created
    assert _tables(conn) == []


def test_a_stricter_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_authority_bootstrap
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stricter_than_participant"] = "yes"
        return result

    live.check_authority_bootstrap = noisy
    try:
        created = _store(conn)
    finally:
        live.check_authority_bootstrap = original
    assert created["stricter_than_participant"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_authority_bootstrap
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_authority_bootstrap = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_authority_bootstrap = original
    assert _tables(conn) == []


def test_a_different_surname_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_authority_bootstrap (
            authority_identity, surname, stricter_than_participant, readable
        ) VALUES ('Kimmy', 'NOT-APIS', 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("Kimmy", "NOT-APIS", 1, 1)]


def test_a_different_stricter_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_authority_bootstrap (
            authority_identity, surname, stricter_than_participant, readable
        ) VALUES ('Chad', 'APIS', 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", authority_identity="Chad")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("Chad", "APIS", 0, 1)]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_authority_bootstrap (
            authority_identity, surname, stricter_than_participant, readable
        ) VALUES ('Kimmy', 'APIS', 1, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("Kimmy", "APIS", 1, 0)]


def test_a_leaked_ordinary_flag_stays_off_the_row() -> None:
    original = live.check_authority_bootstrap
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["ordinary_participant"] = True
        return result

    live.check_authority_bootstrap = leaked
    try:
        created = _store(conn, authority_identity="Chad")
    finally:
        live.check_authority_bootstrap = original
    assert created["kind"] == "authority_bootstrap"
    assert created["ordinary_participant"] is True
    assert created["authority_identity"] == "Chad"
    assert created["surname"] == "APIS"
    assert created["stricter_than_participant"] is True
    assert _rows(conn) == [CHAD]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_authority_bootstrap SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_authority_bootstrap")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [KIMMY]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_authority_bootstrap(conn, "Kimmy")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
