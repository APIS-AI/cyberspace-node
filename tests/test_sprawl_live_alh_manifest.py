"""An ALH manifest is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_alh_manifest as manifest_check  # noqa: E402
import sprawl_live_alh_manifest as live  # noqa: E402


class _BundleName(str):
    pass


COLUMNS = [
    "kind",
    "bundle_id",
    "first_object",
    "readable",
]

PAIR = (
    "alh_manifest",
    "bundle-1",
    1,
    1,
)
BLANK = (
    "alh_manifest",
    " ",
    1,
    1,
)
LEAD = (
    "alh_manifest",
    " bundle-1",
    1,
    1,
)
OTHER = (
    "alh_manifest",
    "bundle-2",
    1,
    1,
)

_TEXT = (
    "bundle_version",
    "creator_key_id",
    "artifact_class",
    "affordance_class",
    "input_subscription",
    "budget_request",
    "fallback_mode",
    "portable_logic_hash",
    "backend_artifact_hash",
    "created_at",
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "bundle_id": "bundle-1",
        "bundle_version": "1",
        "creator_key_id": "creator-1",
        "artifact_class": "logic",
        "affordance_class": "observe",
        "input_subscription": "none",
        "budget_request": "0",
        "fallback_mode": "refuse",
        "portable_logic_hash": "hash-logic",
        "backend_artifact_hash": "hash-backend",
        "created_at": "2026-10-07T00:00:00Z",
        "signature_present": True,
        "anonymous_blob": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-alh-manifest-")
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
    return live.store_alh_manifest(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, bundle_id, first_object, readable
            FROM live_alh_manifest
            ORDER BY bundle_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except manifest_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], bundle_id: str = "bundle-1") -> None:
    assert result == {
        "kind": "alh_manifest",
        "readable": True,
        "stored": False,
        "first_object": True,
        "anonymous": False,
        "bundle_id": bundle_id,
    }
    assert type(result["first_object"]) is bool
    assert type(result["anonymous"]) is bool
    assert "anonymous_blob" not in result
    assert "signature_present" not in result
    assert "bundle_version" not in result
    assert "creator_key_id" not in result
    assert "artifact_class" not in result
    assert "affordance_class" not in result
    assert "input_subscription" not in result
    assert "budget_request" not in result
    assert "fallback_mode" not in result
    assert "portable_logic_hash" not in result
    assert "backend_artifact_hash" not in result
    assert "created_at" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "manifest-secret" not in rendered
    assert "manifest-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "manifest-secret" not in dumped
    assert "manifest-unstored" not in dumped
    assert "creator-1" not in dumped
    assert "hash-logic" not in dumped
    assert "hash-backend" not in dumped
    assert "2026-10-07T00:00:00Z" not in dumped
    assert "anonymous_blob" not in dumped
    assert "signature_present" not in dumped
    assert "bundle_version" not in dumped
    assert "creator_key_id" not in dumped
    assert "artifact_class" not in dumped
    assert "affordance_class" not in dumped
    assert "input_subscription" not in dumped
    assert "budget_request" not in dumped
    assert "fallback_mode" not in dumped
    assert "portable_logic_hash" not in dumped
    assert "backend_artifact_hash" not in dumped
    assert "created_at" not in dumped
    assert "anonymous" not in dumped
    assert "unsigned" not in dumped
    assert "bad_manifest" not in dumped
    assert "dishonest_claim" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "private_key" not in dumped
    assert "signature" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_manifest", bundle_id="")
    _refuses(conn, "bad_manifest", bundle_id=None)
    _refuses(conn, "bad_manifest", bundle_id=1)
    _refuses(conn, "bad_manifest", bundle_id=True)
    _refuses(conn, "bad_manifest", bundle_id=False)
    _refuses(conn, "bad_manifest", bundle_id=b"bundle-1")
    _refuses(conn, "bad_manifest", bundle_id=_BundleName(""))
    for name in _TEXT:
        _refuses(conn, "bad_manifest", **{name: ""})
        _refuses(conn, "bad_manifest", **{name: None})
        _refuses(conn, "bad_manifest", **{name: 1})
    _refuses(conn, "unsigned", signature_present=False)
    _refuses(conn, "anonymous_blob", anonymous_blob=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", signature_present=1)
    _refuses(conn, "dishonest_claim", signature_present=None)
    _refuses(conn, "dishonest_claim", signature_present="manifest-secret")
    _refuses(conn, "dishonest_claim", anonymous_blob=0)
    _refuses(conn, "dishonest_claim", anonymous_blob="no")
    _refuses(conn, "dishonest_claim", holds_sol=0)
    _refuses(conn, "dishonest_claim", holds_sol="manifest-unstored")
    _refuses(conn, "dishonest_claim", writes_balance="no")
    _refuses(conn, "dishonest_claim", routes_sol="manifest-secret")
    _refuses(conn, "bad_manifest", bundle_id="", signature_present=False)
    _refuses(conn, "unsigned", signature_present=False, anonymous_blob=True)
    _refuses(conn, "anonymous_blob", anonymous_blob=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "history_rewrite", bundle_id=_BundleName("bundle-1"))


def test_a_claim_records_the_manifest_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_alh_manifest"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_alh_manifest)")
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
        assert "sight" not in lowered
        assert "count" not in lowered
        assert "ids" not in lowered
        assert "home" not in lowered
        assert "presence" not in lowered
        assert "group" not in lowered
        assert "fog" not in lowered
        assert "render" not in lowered
        assert "law" not in lowered
        assert "plugin" not in lowered
        assert "world" not in lowered
        assert "market" not in lowered
        assert "engine" not in lowered
        assert "lock" not in lowered
        assert "outside" not in lowered
        assert "hash" not in lowered
        assert "version" not in lowered
        assert "creator" not in lowered
        assert "anonymous" not in lowered
        assert "blob" not in lowered
        assert "artifact" not in lowered
        assert "affordance" not in lowered
        assert "budget" not in lowered
        assert "fallback" not in lowered
        assert "class" not in lowered
        assert "created" not in lowered
        assert "sign" not in lowered
        assert "input" not in lowered
        assert "mode" not in lowered
        assert "backend" not in lowered
        assert "portable" not in lowered
        assert "subscription" not in lowered
        assert "time" not in lowered
    assert _rows(conn) == [PAIR]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        signature_present=True,
        anonymous_blob=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_alh_manifest(
        conn,
        bundle_id="bundle-1",
        bundle_version="1",
        creator_key_id="creator-1",
        artifact_class="logic",
        affordance_class="observe",
        input_subscription="none",
        budget_request="0",
        fallback_mode="refuse",
        portable_logic_hash="hash-logic",
        backend_artifact_hash="hash-backend",
        created_at="2026-10-07T00:00:00Z",
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_false_flag_does_not_change_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        anonymous_blob=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
        signature_present=True,
    )
    _quiet(again)
    assert "anonymous_blob" not in again
    assert "signature_present" not in again
    assert again["first_object"] is True
    assert again["anonymous"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_a_different_version_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        bundle_version="2",
        creator_key_id="manifest-secret",
        portable_logic_hash="manifest-unstored",
        backend_artifact_hash="hash-other",
        created_at="2026-11-15T00:00:00Z",
        artifact_class="other",
        affordance_class="act",
        input_subscription="room",
        budget_request="9",
        fallback_mode="drop",
        signature_present=True,
        anonymous_blob=False,
    )
    _quiet(again)
    blank = _store(conn, bundle_version=" ")
    _quiet(blank)
    assert "bundle_version" not in again
    assert "creator_key_id" not in again
    assert "portable_logic_hash" not in again
    assert again["first_object"] is True
    assert again["anonymous"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_version_subclass_stays_off_the_row() -> None:
    conn = _private()
    created = _store(conn, bundle_version=_BundleName("manifest-secret"))
    _quiet(created)
    assert "manifest-secret" not in _dump(conn)
    assert _rows(conn) == [PAIR]
    _stays_off(_dump(conn))


def test_the_bundle_is_another_row() -> None:
    conn = _private()
    pair = _store(conn)
    _quiet(pair)
    blank = _store(conn, bundle_id=" ")
    _quiet(blank, bundle_id=" ")
    lead = _store(conn, bundle_id=" bundle-1")
    _quiet(lead, bundle_id=" bundle-1")
    other = _store(conn, bundle_id="bundle-2")
    _quiet(other, bundle_id="bundle-2")
    again = _store(
        conn,
        signature_present=True,
        anonymous_blob=False,
        holds_sol=False,
    )
    _quiet(again)
    assert _rows(conn) == [
        BLANK,
        LEAD,
        PAIR,
        OTHER,
    ]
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
    original = live.check_alh_manifest
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_alh_manifest = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_manifest = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_alh_manifest
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_alh_manifest = noisy
    try:
        created = _store(conn)
    finally:
        live.check_alh_manifest = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_an_alh_manifest_writes_nothing() -> None:
    original = live.check_alh_manifest
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "alh_role"
        return result

    live.check_alh_manifest = other
    try:
        created = _store(conn)
    finally:
        live.check_alh_manifest = original
    assert created["kind"] == "alh_role"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_alh_manifest
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_alh_manifest = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_manifest = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_alh_manifest
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_alh_manifest = noisy
    try:
        created = _store(conn)
    finally:
        live.check_alh_manifest = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_alh_manifest
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_alh_manifest = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_manifest = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_alh_manifest
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_alh_manifest = noisy
    try:
        created = _store(conn)
    finally:
        live.check_alh_manifest = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_alh_manifest

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_alh_manifest = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_alh_manifest = original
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


def test_a_missing_bundle_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["bundle_id"]

    _swap(conn, missing)


def test_an_empty_bundle_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["bundle_id"] = ""

    _swap(conn, empty)


def test_a_bundle_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("bundle-1",), b"bundle-1", _BundleName("bundle-1")):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["bundle_id"] = value

        _swap(conn, noisy)


def test_a_missing_first_object_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["first_object"]

    _swap(conn, missing)


def test_a_first_object_that_is_not_true_is_history_rewrite() -> None:
    for bad in (False, 1, None, "manifest-secret"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["first_object"] = value

        _swap(conn, noisy)


def test_a_true_anonymous_claim_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["anonymous"] = True

    _swap(conn, named)


def test_a_true_anonymous_blob_is_history_rewrite() -> None:
    conn = _private()

    def blob(result: dict[str, object]) -> None:
        result["anonymous_blob"] = True

    _swap(conn, blob)


def test_a_true_balance_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["balance"] = True

    _swap(conn, funded)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "anonymous",
        "anonymous_blob",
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
        result["anonymous"] = 0

    _swap(conn, noisy)


def test_a_missing_anonymous_claim_still_records_the_row() -> None:
    original = live.check_alh_manifest
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["anonymous"]
        return result

    live.check_alh_manifest = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_manifest = original
    assert "anonymous" not in created
    assert created["kind"] == "alh_manifest"
    assert created["bundle_id"] == "bundle-1"
    assert created["first_object"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    assert "anonymous" not in _dump(conn)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_alh_manifest (
            kind, bundle_id, first_object, readable
        ) VALUES (?, ?, ?, ?)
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
    omitted = live.store_alh_manifest(
        conn,
        bundle_id="bundle-1",
        bundle_version="1",
        creator_key_id="creator-1",
        artifact_class="logic",
        affordance_class="observe",
        input_subscription="none",
        budget_request="0",
        fallback_mode="refuse",
        portable_logic_hash="hash-logic",
        backend_artifact_hash="hash-backend",
        created_at="2026-10-07T00:00:00Z",
    )
    _quiet(omitted)
    explicit = _store(
        conn,
        signature_present=True,
        anonymous_blob=False,
        holds_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "alh_manifest",
        "bundle-1",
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


def test_a_planted_first_object_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "alh_manifest",
        "bundle-1",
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


def test_a_whitespace_bundle_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, bundle_id=" ")
    _quiet(created, bundle_id=" ")
    again = _store(conn, bundle_id=" ", holds_sol=False)
    _quiet(again, bundle_id=" ")
    assert _rows(conn) == [BLANK, PAIR]
    _stays_off(_dump(conn))


def test_a_spaced_bundle_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, bundle_id=" bundle-1")
    _quiet(created, bundle_id=" bundle-1")
    again = _store(conn, bundle_id=" bundle-1", routes_sol=False)
    _quiet(again, bundle_id=" bundle-1")
    assert _rows(conn) == [LEAD, PAIR]
    _stays_off(_dump(conn))


def test_a_different_bundle_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, bundle_id="bundle-2")
    _quiet(created, bundle_id="bundle-2")
    again = _store(
        conn,
        bundle_id="bundle-2",
        bundle_version="2",
        creator_key_id="manifest-secret",
        anonymous_blob=False,
    )
    _quiet(again, bundle_id="bundle-2")
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_returned_bundle_is_the_row() -> None:
    original = live.check_alh_manifest
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["bundle_id"] = "bundle-2"
        return result

    live.check_alh_manifest = marked
    try:
        seen = _store(conn)
        _quiet(seen, bundle_id="bundle-2")
    finally:
        live.check_alh_manifest = original
    assert _rows(conn) == [OTHER]
    _stays_off(_dump(conn))


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_alh_manifest
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "manifest-secret"
        result["note"] = "manifest-unstored"
        result["signature_present"] = True
        result["creator_key_id"] = "creator-1"
        result["portable_logic_hash"] = "hash-logic"
        result["anonymous"] = False
        result["anonymous_blob"] = False
        result["first_object"] = True
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_alh_manifest = leaked
    try:
        created = _store(conn)
        other = _store(conn, bundle_id="bundle-2")
    finally:
        live.check_alh_manifest = original
    assert created["kind"] == "alh_manifest"
    assert created["bundle_id"] == "bundle-1"
    assert created["first_object"] is True
    assert created["anonymous"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["bundle_id"] == "bundle-2"
    assert other["stored"] is False
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "alh_manifest" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_alh_manifest SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_alh_manifest")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_note_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_alh_manifest(  # type: ignore[call-arg]
            conn,
            bundle_id="bundle-1",
            bundle_version="1",
            creator_key_id="creator-1",
            artifact_class="logic",
            affordance_class="observe",
            input_subscription="none",
            budget_request="0",
            fallback_mode="refuse",
            portable_logic_hash="hash-logic",
            backend_artifact_hash="hash-backend",
            created_at="2026-10-07T00:00:00Z",
            body="manifest-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_bundle_is_type_error() -> None:
    conn = _private()
    try:
        live.store_alh_manifest(  # type: ignore[call-arg]
            conn,
            bundle_version="1",
            creator_key_id="creator-1",
            artifact_class="logic",
            affordance_class="observe",
            input_subscription="none",
            budget_request="0",
            fallback_mode="refuse",
            portable_logic_hash="hash-logic",
            backend_artifact_hash="hash-backend",
            created_at="2026-10-07T00:00:00Z",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("bundle")
    assert _tables(conn) == []


def test_a_missing_version_is_type_error() -> None:
    conn = _private()
    try:
        live.store_alh_manifest(  # type: ignore[call-arg]
            conn,
            bundle_id="bundle-1",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("version")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_alh_manifest(  # type: ignore[misc]
            conn,
            "bundle-1",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_alh_manifest(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
