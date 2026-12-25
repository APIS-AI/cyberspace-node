"""An ALH identity is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_alh_identity as identity_check  # noqa: E402
import sprawl_live_alh_identity as live  # noqa: E402


class _HashName(str):
    pass


class _ScopeName(str):
    pass


COLUMNS = [
    "kind",
    "manifest_hash",
    "scope",
    "revoked",
    "answered",
    "readable",
]

PAIR = (
    "alh_identity",
    "manifest-hash",
    "manifest",
    0,
    1,
    1,
)
BLANK = (
    "alh_identity",
    " ",
    "manifest",
    0,
    1,
    1,
)
LEAD = (
    "alh_identity",
    " manifest-hash",
    "manifest",
    0,
    1,
    1,
)
OTHER = (
    "alh_identity",
    "manifest-hash-2",
    "manifest",
    0,
    1,
    1,
)
BACKEND = (
    "alh_identity",
    "manifest-hash",
    "backend",
    0,
    1,
    1,
)
CREATOR = (
    "alh_identity",
    "manifest-hash",
    "creator_key",
    0,
    1,
    1,
)
FAMILY = (
    "alh_identity",
    "manifest-hash",
    "family",
    0,
    1,
    1,
)
REVOKED = (
    "alh_identity",
    "manifest-hash",
    "manifest",
    1,
    1,
    1,
)
BACKEND_REVOKED = (
    "alh_identity",
    "manifest-hash",
    "backend",
    1,
    1,
    1,
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "manifest_hash": "manifest-hash",
        "portable_hash": "portable-hash",
        "backend_hash": "backend-hash",
        "creator_key_id": "creator-key",
        "bundle_version": "identity-version",
        "presented": True,
        "executed": False,
        "rejected": False,
        "revoked": False,
        "scope": "manifest",
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-alh-identity-")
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
    return live.store_alh_identity(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, manifest_hash, scope, revoked, answered, readable
            FROM live_alh_identity
            ORDER BY manifest_hash, scope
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


def _quiet(
    result: dict[str, object],
    manifest_hash: str = "manifest-hash",
    scope: str = "manifest",
    revoked: bool = False,
) -> None:
    assert result == {
        "kind": "alh_identity",
        "readable": True,
        "stored": False,
        "answered": True,
        "revoked": revoked,
        "scope": scope,
        "manifest_hash": manifest_hash,
    }
    assert type(result["answered"]) is bool
    assert type(result["revoked"]) is bool
    assert "portable_hash" not in result
    assert "backend_hash" not in result
    assert "creator_key_id" not in result
    assert "bundle_version" not in result
    assert "presented" not in result
    assert "executed" not in result
    assert "rejected" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "identity-secret" not in rendered
    assert "identity-unstored" not in rendered
    assert "portable-hash" not in rendered
    assert "backend-hash" not in rendered
    assert "creator-key" not in rendered
    assert "identity-version" not in rendered


def _stays_off(dumped: str) -> None:
    assert "identity-secret" not in dumped
    assert "identity-unstored" not in dumped
    assert "portable-hash" not in dumped
    assert "backend-hash" not in dumped
    assert "creator-key" not in dumped
    assert "identity-version" not in dumped
    assert "portable_hash" not in dumped
    assert "backend_hash" not in dumped
    assert "creator_key_id" not in dumped
    assert "bundle_version" not in dumped
    assert "presented" not in dumped
    assert "executed" not in dumped
    assert "rejected" not in dumped
    assert "bad_identity" not in dumped
    assert "bad_scope" not in dumped
    assert "no_artifact" not in dumped
    assert "dishonest_claim" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_identity", manifest_hash="")
    _refuses(conn, "bad_identity", manifest_hash=None)
    _refuses(conn, "bad_identity", manifest_hash=1)
    _refuses(conn, "bad_identity", manifest_hash=True)
    _refuses(conn, "bad_identity", manifest_hash=False)
    _refuses(conn, "bad_identity", manifest_hash=b"manifest-hash")
    _refuses(conn, "bad_identity", portable_hash="")
    _refuses(conn, "bad_identity", portable_hash=None)
    _refuses(conn, "bad_identity", backend_hash="")
    _refuses(conn, "bad_identity", creator_key_id="")
    _refuses(conn, "bad_identity", bundle_version="")
    _refuses(conn, "bad_identity", bundle_version=1)
    _refuses(conn, "dishonest_claim", presented=1)
    _refuses(conn, "dishonest_claim", presented=None)
    _refuses(conn, "dishonest_claim", presented="identity-secret")
    _refuses(conn, "dishonest_claim", executed=0)
    _refuses(conn, "dishonest_claim", executed="no")
    _refuses(conn, "dishonest_claim", rejected="identity-unstored")
    _refuses(conn, "dishonest_claim", revoked=1)
    _refuses(conn, "dishonest_claim", revoked="identity-secret")
    _refuses(conn, "dishonest_claim", revoked=None)
    _refuses(conn, "bad_scope", scope="missing")
    _refuses(conn, "bad_scope", scope="")
    _refuses(conn, "bad_scope", scope=None)
    _refuses(conn, "bad_scope", scope=1)
    _refuses(conn, "bad_scope", scope=True)
    _refuses(conn, "bad_scope", scope="creator-key")
    _refuses(conn, "bad_scope", scope="Manifest")
    _refuses(conn, "no_artifact", presented=False, executed=False, rejected=False)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", holds_sol=0)
    _refuses(conn, "dishonest_claim", writes_balance="no")
    _refuses(conn, "dishonest_claim", routes_sol="identity-secret")
    _refuses(conn, "bad_identity", manifest_hash="", scope="missing")
    _refuses(conn, "bad_scope", scope="missing", presented=False, executed=False, rejected=False)
    _refuses(conn, "dishonest_claim", presented="yes", scope="missing")
    _refuses(conn, "no_artifact", presented=False, executed=False, rejected=False, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "history_rewrite", manifest_hash=_HashName("manifest-hash"))
    _refuses(conn, "history_rewrite", scope=_ScopeName("manifest"))


def test_a_claim_records_the_identity_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_alh_identity"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_alh_identity)")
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
        assert "pending" not in lowered
        assert "sol" not in lowered
        assert "route" not in lowered
        assert "host" not in lowered
        assert "transfer" not in lowered
        assert "owner" not in lowered
        assert "portable" not in lowered
        assert "backend" not in lowered
        assert "creator" not in lowered
        assert "version" not in lowered
        assert "present" not in lowered
        assert "execut" not in lowered
        assert "reject" not in lowered
        assert "artifact" not in lowered
        assert "hold" not in lowered
        assert "private" not in lowered
    assert _rows(conn) == [PAIR]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        portable_hash="portable-hash",
        backend_hash="backend-hash",
        creator_key_id="creator-key",
        bundle_version="identity-version",
        presented=True,
        executed=False,
        rejected=False,
        revoked=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_alh_identity(
        conn,
        manifest_hash="manifest-hash",
        portable_hash="portable-hash",
        backend_hash="backend-hash",
        creator_key_id="creator-key",
        bundle_version="identity-version",
        presented=True,
        executed=False,
        rejected=False,
        revoked=False,
        scope="manifest",
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_an_executed_artifact_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    executed = _store(conn, presented=False, executed=True, rejected=False)
    _quiet(executed)
    both = _store(conn, presented=True, executed=True, rejected=True)
    _quiet(both)
    assert "executed" not in executed
    assert "presented" not in both
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_rejected_artifact_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    rejected = _store(conn, presented=False, executed=False, rejected=True)
    _quiet(rejected)
    assert "rejected" not in rejected
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_different_hash_input_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        portable_hash="other-portable",
        backend_hash="other-backend",
        creator_key_id="other-creator",
        bundle_version="9",
    )
    _quiet(again)
    assert "other-portable" not in again
    assert "other-backend" not in repr(again)
    assert "other-creator" not in repr(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    assert "other-portable" not in dumped
    assert "other-backend" not in dumped
    assert "other-creator" not in dumped
    _stays_off(dumped)


def test_a_false_flag_does_not_change_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        presented=True,
        executed=False,
        rejected=False,
        revoked=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_the_scopes_are_different_rows() -> None:
    conn = _private()
    manifest = _store(conn)
    _quiet(manifest)
    creator = _store(conn, scope="creator_key")
    _quiet(creator, scope="creator_key")
    backend = _store(conn, scope="backend", executed=True)
    _quiet(backend, scope="backend")
    family = _store(conn, scope="family", rejected=True, presented=False)
    _quiet(family, scope="family")
    again = _store(conn, scope="creator_key", portable_hash="other-portable")
    _quiet(again, scope="creator_key")
    assert _rows(conn) == [BACKEND, CREATOR, FAMILY, PAIR]
    dumped = _dump(conn)
    assert "other-portable" not in dumped
    _stays_off(dumped)


def test_a_revoked_identity_records_the_bit() -> None:
    conn = _private()
    created = _store(conn, revoked=True)
    _quiet(created, revoked=True)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, revoked=True, executed=True)
    _quiet(again, revoked=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [REVOKED]
    _stays_off(before)


def test_a_revoked_scope_is_another_row() -> None:
    conn = _private()
    manifest = _store(conn)
    _quiet(manifest)
    backend = _store(conn, scope="backend", revoked=True)
    _quiet(backend, scope="backend", revoked=True)
    again = _store(conn, scope="backend", revoked=True, executed=True)
    _quiet(again, scope="backend", revoked=True)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", scope="backend", revoked=False)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [BACKEND_REVOKED, PAIR]
    _stays_off(before)


def test_the_hashes_are_different_rows() -> None:
    conn = _private()
    pair = _store(conn)
    _quiet(pair)
    blank = _store(conn, manifest_hash=" ")
    _quiet(blank, manifest_hash=" ")
    lead = _store(conn, manifest_hash=" manifest-hash")
    _quiet(lead, manifest_hash=" manifest-hash")
    other = _store(conn, manifest_hash="manifest-hash-2")
    _quiet(other, manifest_hash="manifest-hash-2")
    again = _store(conn, executed=True, holds_sol=False)
    _quiet(again)
    assert _rows(conn) == [BLANK, LEAD, PAIR, OTHER]
    _stays_off(_dump(conn))


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []


def test_a_refusal_after_a_row_leaves_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_alh_identity
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_alh_identity = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_identity = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_alh_identity
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_alh_identity = noisy
    try:
        created = _store(conn)
    finally:
        live.check_alh_identity = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_alh_identity_writes_nothing() -> None:
    original = live.check_alh_identity
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "alh_layers"
        return result

    live.check_alh_identity = other
    try:
        created = _store(conn)
    finally:
        live.check_alh_identity = original
    assert created["kind"] == "alh_layers"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_alh_identity
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_alh_identity = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_identity = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_alh_identity
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_alh_identity = noisy
    try:
        created = _store(conn)
    finally:
        live.check_alh_identity = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_alh_identity
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_alh_identity = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_identity = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_alh_identity
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_alh_identity = noisy
    try:
        created = _store(conn)
    finally:
        live.check_alh_identity = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_alh_identity

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_alh_identity = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_alh_identity = original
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


def test_a_missing_manifest_hash_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["manifest_hash"]

    _swap(conn, missing)


def test_an_empty_manifest_hash_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["manifest_hash"] = ""

    _swap(conn, empty)


def test_a_manifest_hash_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("manifest-hash",), b"manifest-hash", _HashName("manifest-hash")):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["manifest_hash"] = value

        _swap(conn, noisy)


def test_a_missing_scope_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["scope"]

    _swap(conn, missing)


def test_a_scope_outside_the_four_is_history_rewrite() -> None:
    for bad in (None, True, False, 1, "", "missing", "creator-key", "Manifest", b"manifest", _ScopeName("manifest")):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["scope"] = value

        _swap(conn, noisy)


def test_a_missing_revoked_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["revoked"]

    _swap(conn, missing)


def test_a_revoked_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (None, 0, 1, "false", (False,)):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["revoked"] = value

        _swap(conn, noisy)


def test_a_missing_answered_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["answered"]

    _swap(conn, missing)


def test_an_unanswered_result_is_history_rewrite() -> None:
    conn = _private()

    def unanswered(result: dict[str, object]) -> None:
        result["answered"] = False

    _swap(conn, unanswered)


def test_an_answered_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["answered"] = 1

    _swap(conn, noisy)


def test_a_true_balance_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["balance"] = True

    _swap(conn, funded)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "portable_hash",
        "backend_hash",
        "creator_key_id",
        "bundle_version",
        "presented",
        "executed",
        "rejected",
        "balance",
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
        result["portable_hash"] = 0

    _swap(conn, noisy)


def test_a_missing_portable_hash_still_records_the_row() -> None:
    original = live.check_alh_identity
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("portable_hash", None)
        return result

    live.check_alh_identity = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_identity = original
    assert "portable_hash" not in created
    assert created["kind"] == "alh_identity"
    assert created["manifest_hash"] == "manifest-hash"
    assert created["scope"] == "manifest"
    assert created["revoked"] is False
    assert created["answered"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    assert "portable_hash" not in _dump(conn)


def test_a_missing_presented_bit_still_records_the_row() -> None:
    original = live.check_alh_identity
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("presented", None)
        return result

    live.check_alh_identity = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_identity = original
    assert "presented" not in created
    assert created["answered"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    assert "presented" not in _dump(conn)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_alh_identity (
            kind, manifest_hash, scope, revoked, answered, readable
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PAIR)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    omitted = live.store_alh_identity(
        conn,
        manifest_hash="manifest-hash",
        portable_hash="portable-hash",
        backend_hash="backend-hash",
        creator_key_id="creator-key",
        bundle_version="identity-version",
        presented=False,
        executed=True,
        rejected=False,
        revoked=False,
        scope="manifest",
    )
    _quiet(omitted)
    explicit = _store(conn, holds_sol=False, routes_sol=False)
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    assert "identity-secret" not in before


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "alh_identity",
        "manifest-hash",
        "manifest",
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


def test_a_planted_revoked_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _plant(conn, REVOKED)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", revoked=False)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [REVOKED]


def test_a_planted_answered_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "alh_identity",
        "manifest-hash",
        "manifest",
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


def test_a_whitespace_hash_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, manifest_hash=" ")
    _quiet(created, manifest_hash=" ")
    again = _store(conn, manifest_hash=" ", holds_sol=False)
    _quiet(again, manifest_hash=" ")
    assert _rows(conn) == [BLANK, PAIR]
    _stays_off(_dump(conn))


def test_a_spaced_hash_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, manifest_hash=" manifest-hash")
    _quiet(created, manifest_hash=" manifest-hash")
    again = _store(conn, manifest_hash=" manifest-hash", routes_sol=False)
    _quiet(again, manifest_hash=" manifest-hash")
    assert _rows(conn) == [LEAD, PAIR]
    _stays_off(_dump(conn))


def test_a_different_hash_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, manifest_hash="manifest-hash-2", executed=True)
    _quiet(created, manifest_hash="manifest-hash-2")
    again = _store(
        conn,
        manifest_hash="manifest-hash-2",
        presented=False,
        rejected=True,
        holds_sol=False,
    )
    _quiet(again, manifest_hash="manifest-hash-2")
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_different_scope_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, scope="family", revoked=False)
    _quiet(created, scope="family")
    again = _store(conn, scope="family", executed=True, routes_sol=False)
    _quiet(again, scope="family")
    assert _rows(conn) == [FAMILY, PAIR]
    _stays_off(_dump(conn))


def test_a_returned_hash_and_scope_are_the_row() -> None:
    original = live.check_alh_identity
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["manifest_hash"] = "manifest-hash-2"
        result["scope"] = "backend"
        result["revoked"] = True
        return result

    live.check_alh_identity = marked
    try:
        seen = _store(conn)
        _quiet(seen, manifest_hash="manifest-hash-2", scope="backend", revoked=True)
    finally:
        live.check_alh_identity = original
    assert _rows(conn) == [(
        "alh_identity",
        "manifest-hash-2",
        "backend",
        1,
        1,
        1,
    )]
    _stays_off(_dump(conn))


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_alh_identity
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "identity-secret"
        result["note"] = "identity-unstored"
        result["portable_hash"] = False
        result["backend_hash"] = False
        result["creator_key_id"] = False
        result["bundle_version"] = False
        result["presented"] = False
        result["executed"] = False
        result["rejected"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_alh_identity = leaked
    try:
        created = _store(conn)
        other = _store(conn, manifest_hash="manifest-hash-2")
    finally:
        live.check_alh_identity = original
    assert created["kind"] == "alh_identity"
    assert created["manifest_hash"] == "manifest-hash"
    assert created["scope"] == "manifest"
    assert created["revoked"] is False
    assert created["answered"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["manifest_hash"] == "manifest-hash-2"
    assert other["stored"] is False
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "alh_identity" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_alh_identity SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_alh_identity")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_note_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_alh_identity(  # type: ignore[call-arg]
            conn,
            manifest_hash="manifest-hash",
            portable_hash="portable-hash",
            backend_hash="backend-hash",
            creator_key_id="creator-key",
            bundle_version="identity-version",
            presented=True,
            executed=False,
            rejected=False,
            revoked=False,
            scope="manifest",
            body="identity-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_scope_argument_is_type_error() -> None:
    conn = _private()
    try:
        live.store_alh_identity(  # type: ignore[call-arg]
            conn,
            manifest_hash="manifest-hash",
            portable_hash="portable-hash",
            backend_hash="backend-hash",
            creator_key_id="creator-key",
            bundle_version="identity-version",
            presented=True,
            executed=False,
            rejected=False,
            revoked=False,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("scope")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_alh_identity(  # type: ignore[misc]
            conn,
            "manifest-hash",
            "portable-hash",
            "backend-hash",
            "creator-key",
            "identity-version",
            True,
            False,
            False,
            False,
            "manifest",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_alh_identity(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
