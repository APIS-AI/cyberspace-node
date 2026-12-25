"""An identity-registry claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_identity_registry as identity_check  # noqa: E402
import sprawl_live_identity_registry as live  # noqa: E402


COLUMNS = [
    "kind",
    "identity_id",
    "registered",
    "name_is_proof",
    "readable",
]

PUBLIC = ("identity_registry", "id-public", 0, 0, 1)
ANON = ("identity_registry", "id-anon", 0, 0, 1)

_FIELDS = {
    "identity_id": "id-public",
    "public_key_ref": "identity-registry-key-secret",
    "display_handle": "identity-registry-handle-secret",
    "anonymity_mode": "public",
    "trust_origin": "identity-registry-trust-secret",
    "name_is_proof": False,
    "includes_private_key": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-identity-registry-")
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
    return live.store_identity_registry(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, identity_id, registered, name_is_proof, readable
            FROM live_identity_registry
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
        "kind": "identity_registry",
        "readable": True,
        "stored": False,
        "registered": False,
        "name_is_proof": False,
        "identity_id": identity_id,
    }
    assert "public_key_ref" not in result
    assert "display_handle" not in result
    assert "anonymity_mode" not in result
    assert "trust_origin" not in result
    assert "includes_private_key" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "identity-registry-key-secret" not in rendered
    assert "identity-registry-handle-secret" not in rendered
    assert "identity-registry-trust-secret" not in rendered
    assert "identity-registry-mode-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "identity-registry-key-secret" not in dumped
    assert "identity-registry-handle-secret" not in dumped
    assert "identity-registry-trust-secret" not in dumped
    assert "identity-registry-mode-secret" not in dumped
    assert "public_key_ref" not in dumped
    assert "display_handle" not in dumped
    assert "anonymity_mode" not in dumped
    assert "trust_origin" not in dumped
    assert "includes_private_key" not in dumped
    assert "anonymous" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "live_registry_independence" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_identity", identity_id="")
    _refuses(conn, "bad_identity", identity_id=None)
    _refuses(conn, "bad_identity", identity_id=1)
    _refuses(conn, "bad_key_ref", public_key_ref="")
    _refuses(conn, "bad_key_ref", public_key_ref=None)
    _refuses(conn, "bad_handle", display_handle="")
    _refuses(conn, "bad_handle", display_handle=None)
    _refuses(conn, "bad_anonymity", anonymity_mode="identity-registry-mode-secret")
    _refuses(conn, "bad_anonymity", anonymity_mode="")
    _refuses(conn, "bad_anonymity", anonymity_mode=1)
    _refuses(conn, "bad_trust", trust_origin="")
    _refuses(conn, "bad_trust", trust_origin=None)
    _refuses(conn, "name_as_proof", name_is_proof=True)
    _refuses(conn, "private_key", includes_private_key=True)
    _refuses(conn, "dishonest_claim", name_is_proof="no")
    _refuses(conn, "dishonest_claim", includes_private_key=0)
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_claim_records_the_identity_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created, "id-public")
    assert _tables(conn) == ["live_identity_registry"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_identity_registry)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "key" not in lowered
        assert "handle" not in lowered
        assert "anonym" not in lowered
        assert "trust" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert "sol" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, anonymity_mode="anonymous")
    _quiet(again, "id-public")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    other = _store(
        conn,
        identity_id="id-anon",
        anonymity_mode="anonymous",
    )
    _quiet(other, "id-anon")
    before = _dump(conn)
    changes = conn.total_changes
    repeated = _store(conn, identity_id="id-anon", anonymity_mode="public")
    _quiet(repeated, "id-anon")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ANON, PUBLIC]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_identity_registry" in dumped
    assert "id-public" in dumped
    assert "id-anon" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_identity", identity_id="")
    _refuses(conn, "bad_key_ref", public_key_ref="")
    _refuses(
        conn,
        "bad_anonymity",
        anonymity_mode="identity-registry-mode-secret",
    )
    _refuses(conn, "name_as_proof", name_is_proof=True)
    _refuses(conn, "private_key", includes_private_key=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_identity_registry"
    ).fetchone()[0]
    assert count == 0
    assert "identity-registry-key-secret" not in before
    assert "identity-registry-mode-secret" not in before


def test_a_result_that_is_not_the_registry_writes_nothing() -> None:
    original = live.check_identity_registry
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "registry"
        return result

    live.check_identity_registry = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_identity_registry = original
    assert created["kind"] == "registry"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_identity_registry
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_identity_registry = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_identity_registry = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_identity_registry
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_identity_registry = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_identity_registry = original
    assert _tables(conn) == []


def test_a_missing_identity_id_is_history_rewrite() -> None:
    original = live.check_identity_registry
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["identity_id"]
        return result

    live.check_identity_registry = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_identity_registry = original
    assert _tables(conn) == []


def test_an_identity_id_that_is_not_a_string_is_history_rewrite() -> None:
    original = live.check_identity_registry
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["identity_id"] = 1
        return result

    live.check_identity_registry = noisy
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_identity_registry = original
    assert _tables(conn) == []


def test_an_empty_identity_id_is_history_rewrite() -> None:
    original = live.check_identity_registry
    conn = _private()

    def empty(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["identity_id"] = ""
        return result

    live.check_identity_registry = empty
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_identity_registry = original
    assert _tables(conn) == []


def test_a_missing_registered_bit_is_history_rewrite() -> None:
    original = live.check_identity_registry
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["registered"]
        return result

    live.check_identity_registry = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_identity_registry = original
    assert _tables(conn) == []


def test_a_registered_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    original = live.check_identity_registry
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["registered"] = 0
        return result

    live.check_identity_registry = noisy
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_identity_registry = original
    assert _tables(conn) == []


def test_a_registered_identity_is_history_rewrite() -> None:
    original = live.check_identity_registry
    conn = _private()

    def registered(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["registered"] = True
        return result

    live.check_identity_registry = registered
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_identity_registry = original
    assert _tables(conn) == []


def test_a_missing_name_is_proof_bit_is_history_rewrite() -> None:
    original = live.check_identity_registry
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["name_is_proof"]
        return result

    live.check_identity_registry = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_identity_registry = original
    assert _tables(conn) == []


def test_a_name_is_proof_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    original = live.check_identity_registry
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["name_is_proof"] = 0
        return result

    live.check_identity_registry = noisy
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_identity_registry = original
    assert _tables(conn) == []


def test_a_name_used_as_proof_is_history_rewrite() -> None:
    original = live.check_identity_registry
    conn = _private()

    def proof(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["name_is_proof"] = True
        return result

    live.check_identity_registry = proof
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_identity_registry = original
    assert _tables(conn) == []


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_identity_registry
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_identity_registry = noisy
    try:
        created = _store(conn)
    finally:
        live.check_identity_registry = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_identity_registry
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_identity_registry = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_identity_registry = original
    assert _tables(conn) == []


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_identity_registry (
            kind, identity_id, registered, name_is_proof, readable
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_a_different_registered_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("identity_registry", "id-public", 1, 0, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]
    created = _store(conn, identity_id="id-anon", anonymity_mode="anonymous")
    _quiet(created, "id-anon")
    assert _rows(conn) == [
        ANON,
        planted,
    ]


def test_a_different_name_is_proof_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("identity_registry", "id-public", 0, 1, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("identity_registry", "id-public", 0, 0, 0)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_leaked_key_reference_stays_off_the_row() -> None:
    original = live.check_identity_registry
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["public_key_ref"] = "identity-registry-key-secret"
        result["display_handle"] = "identity-registry-handle-secret"
        result["anonymity_mode"] = "anonymous"
        result["trust_origin"] = "identity-registry-trust-secret"
        result["includes_private_key"] = True
        return result

    live.check_identity_registry = leaked
    try:
        created = _store(conn)
    finally:
        live.check_identity_registry = original
    assert created["kind"] == "identity_registry"
    assert created["identity_id"] == "id-public"
    assert created["registered"] is False
    assert created["name_is_proof"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PUBLIC]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_identity_registry SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_identity_registry")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PUBLIC]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_identity_registry(  # type: ignore[misc]
            conn,
            "id-public",
            "identity-registry-key-secret",
            "identity-registry-handle-secret",
            "public",
            "identity-registry-trust-secret",
            False,
            False,
            False,
            False,
            False,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
