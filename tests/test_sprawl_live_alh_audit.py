"""An ALH audit is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_alh_audit as audit_check  # noqa: E402
import sprawl_live_alh_audit as live  # noqa: E402


class _ManifestName(str):
    pass


class _KindName(str):
    pass


class _Text(str):
    pass


COLUMNS = [
    "kind",
    "manifest_hash",
    "records_identity",
    "global_repro_required",
    "readable",
]

PAIR = (
    "alh_audit",
    "manifest-hash",
    1,
    0,
    1,
)
BLANK = (
    "alh_audit",
    " ",
    1,
    0,
    1,
)
LEAD = (
    "alh_audit",
    " manifest-hash",
    1,
    0,
    1,
)
OTHER = (
    "alh_audit",
    "manifest-hash-2",
    1,
    0,
    1,
)
REPLAY = (
    "alh_audit",
    "manifest-replay",
    1,
    0,
    1,
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "manifest_hash": "manifest-hash",
        "portable_hash": "portable-hash",
        "backend_hash": "backend-hash",
        "creator_key_id": "creator-key",
        "input_surface": "input-surface",
        "budget": "budget",
        "fallback_path": "fallback-path",
        "decision_state": "decision-state",
        "executed_at": "executed-at",
        "replayed": False,
        "global_repro": False,
        "backend_matches": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-alh-audit-")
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
    return live.store_alh_audit(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, manifest_hash, records_identity,
                   global_repro_required, readable
            FROM live_alh_audit
            ORDER BY manifest_hash
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except audit_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    manifest_hash: str = "manifest-hash",
) -> None:
    assert result == {
        "kind": "alh_audit",
        "readable": True,
        "stored": False,
        "records_identity": True,
        "global_repro_required": False,
        "manifest_hash": manifest_hash,
    }
    assert type(result["manifest_hash"]) is str
    assert "portable_hash" not in result
    assert "backend_hash" not in result
    assert "creator_key_id" not in result
    assert "input_surface" not in result
    assert "budget" not in result
    assert "fallback_path" not in result
    assert "decision_state" not in result
    assert "executed_at" not in result
    assert "replayed" not in result
    assert "global_repro" not in result
    assert "backend_matches" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "audit-secret" not in rendered
    assert "audit-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "audit-secret" not in dumped
    assert "audit-unstored" not in dumped
    assert "portable_hash" not in dumped
    assert "backend_hash" not in dumped
    assert "creator_key_id" not in dumped
    assert "input_surface" not in dumped
    assert "fallback_path" not in dumped
    assert "decision_state" not in dumped
    assert "executed_at" not in dumped
    assert "replayed" not in dumped
    assert "backend_matches" not in dumped
    assert "global_repro" not in dumped or "global_repro_required" in dumped
    assert "bad_audit" not in dumped
    assert "backend_mismatch" not in dumped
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
    for name in (
        "manifest_hash",
        "portable_hash",
        "backend_hash",
        "creator_key_id",
        "input_surface",
        "budget",
        "fallback_path",
        "decision_state",
        "executed_at",
    ):
        _refuses(conn, "bad_audit", **{name: ""})
        _refuses(conn, "bad_audit", **{name: None})
        _refuses(conn, "bad_audit", **{name: 1})
        _refuses(conn, "bad_audit", **{name: True})
        _refuses(conn, "bad_audit", **{name: False})
        _refuses(conn, "bad_audit", **{name: b"manifest-hash"})
        _refuses(conn, "bad_audit", **{name: _Text("")})
    _refuses(conn, "global_repro", global_repro=True)
    _refuses(conn, "backend_mismatch", backend_matches=False)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", replayed=1)
    _refuses(conn, "dishonest_claim", replayed=None)
    _refuses(conn, "dishonest_claim", replayed="audit-secret")
    _refuses(conn, "dishonest_claim", global_repro=0)
    _refuses(conn, "dishonest_claim", global_repro="no")
    _refuses(conn, "dishonest_claim", backend_matches=1)
    _refuses(conn, "dishonest_claim", backend_matches="audit-unstored")
    _refuses(conn, "dishonest_claim", holds_sol=0)
    _refuses(conn, "dishonest_claim", holds_sol="no")
    _refuses(conn, "dishonest_claim", writes_balance="audit-unstored")
    _refuses(conn, "dishonest_claim", routes_sol="audit-secret")
    _refuses(conn, "global_repro", global_repro=True, holds_sol=True)
    _refuses(conn, "backend_mismatch", backend_matches=False, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "bad_audit", manifest_hash="", global_repro=True)
    _refuses(conn, "dishonest_claim", replayed="audit-secret", global_repro=True)
    _refuses(conn, "history_rewrite", manifest_hash=_ManifestName("manifest-hash"))
    _refuses(conn, "history_rewrite", manifest_hash=_Text("manifest-hash"))


def test_a_claim_records_the_audit_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_alh_audit"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_alh_audit)")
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
        assert "hold" not in lowered
        assert "private" not in lowered
        assert "portable" not in lowered
        assert "backend" not in lowered
        assert "creator" not in lowered
        assert "input" not in lowered
        assert "budget" not in lowered
        assert "fallback" not in lowered
        assert "decision" not in lowered
        assert "executed" not in lowered
        assert "replay" not in lowered
        assert "match" not in lowered
    assert _rows(conn) == [PAIR]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        replayed=False,
        global_repro=False,
        backend_matches=True,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_alh_audit(
        conn,
        manifest_hash="manifest-hash",
        portable_hash="portable-hash",
        backend_hash="backend-hash",
        creator_key_id="creator-key",
        input_surface="input-surface",
        budget="budget",
        fallback_path="fallback-path",
        decision_state="decision-state",
        executed_at="executed-at",
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_replayed_audit_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, replayed=True)
    _quiet(again)
    assert "replayed" not in again
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_matching_backend_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, backend_matches=True, backend_hash="audit-secret")
    _quiet(again)
    assert "backend_matches" not in again
    assert "backend_hash" not in again
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_different_unstored_field_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    varied = {
        "portable_hash": "audit-secret",
        "backend_hash": "audit-unstored",
        "creator_key_id": "other-key",
        "input_surface": "other-surface",
        "budget": "other-budget",
        "fallback_path": "other-path",
        "decision_state": "other-state",
        "executed_at": "other-time",
    }
    for name, value in varied.items():
        again = _store(conn, **{name: value})
        _quiet(again)
    replayed = _store(conn, replayed=True, global_repro=False)
    _quiet(replayed)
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
        replayed=False,
        global_repro=False,
        backend_matches=True,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_the_manifests_are_different_rows() -> None:
    conn = _private()
    pair = _store(conn)
    _quiet(pair)
    blank = _store(conn, manifest_hash=" ")
    _quiet(blank, manifest_hash=" ")
    lead = _store(conn, manifest_hash=" manifest-hash")
    _quiet(lead, manifest_hash=" manifest-hash")
    other = _store(conn, manifest_hash="manifest-hash-2")
    _quiet(other, manifest_hash="manifest-hash-2")
    again = _store(conn, replayed=True, holds_sol=False)
    _quiet(again)
    assert _rows(conn) == [BLANK, LEAD, PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_replayed_manifest_is_another_row() -> None:
    conn = _private()
    pair = _store(conn)
    _quiet(pair)
    replay = _store(conn, manifest_hash="manifest-replay", replayed=True)
    _quiet(replay, manifest_hash="manifest-replay")
    again = _store(
        conn,
        manifest_hash="manifest-replay",
        replayed=True,
        portable_hash="audit-secret",
    )
    _quiet(again, manifest_hash="manifest-replay")
    assert _rows(conn) == [PAIR, REPLAY]
    _stays_off(_dump(conn))


def test_a_subclass_of_an_unstored_text_is_not_the_row() -> None:
    conn = _private()
    created = _store(conn, portable_hash=_Text("audit-secret"))
    _quiet(created)
    again = _store(conn, creator_key_id=_Text("audit-unstored"), replayed=True)
    _quiet(again)
    assert _rows(conn) == [PAIR]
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


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_alh_audit
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_alh_audit = other
    try:
        created = _store(conn)
    finally:
        live.check_alh_audit = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_alh_audit_writes_nothing() -> None:
    original = live.check_alh_audit
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "alh_decision"
        return result

    live.check_alh_audit = other
    try:
        created = _store(conn)
    finally:
        live.check_alh_audit = original
    assert created["kind"] == "alh_decision"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_alh_audit
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_alh_audit = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_audit = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_alh_audit
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_alh_audit = noisy
    try:
        created = _store(conn)
    finally:
        live.check_alh_audit = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_alh_audit
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_alh_audit = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_audit = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_alh_audit
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_alh_audit = noisy
    try:
        created = _store(conn)
    finally:
        live.check_alh_audit = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_alh_audit

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_alh_audit = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_alh_audit = original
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


def test_a_kind_that_is_a_string_subclass_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["kind"] = _KindName("alh_audit")

    _swap(conn, marked)


def test_a_missing_manifest_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["manifest_hash"]

    _swap(conn, missing)


def test_an_empty_manifest_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["manifest_hash"] = ""

    _swap(conn, empty)


def test_a_manifest_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("manifest-hash",), b"manifest-hash", _ManifestName("manifest-hash")):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["manifest_hash"] = value

        _swap(conn, noisy)


def test_a_missing_identity_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["records_identity"]

    _swap(conn, missing)


def test_a_false_identity_bit_is_history_rewrite() -> None:
    conn = _private()

    def quiet(result: dict[str, object]) -> None:
        result["records_identity"] = False

    _swap(conn, quiet)


def test_an_identity_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["records_identity"] = 1

    _swap(conn, noisy)


def test_a_missing_global_reproduction_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["global_repro_required"]

    _swap(conn, missing)


def test_a_true_global_reproduction_bit_is_history_rewrite() -> None:
    conn = _private()

    def required(result: dict[str, object]) -> None:
        result["global_repro_required"] = True

    _swap(conn, required)


def test_a_global_reproduction_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["global_repro_required"] = 0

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
        "input_surface",
        "budget",
        "fallback_path",
        "decision_state",
        "executed_at",
        "replayed",
        "global_repro",
        "backend_matches",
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
        result["replayed"] = 0

    _swap(conn, noisy)


def test_a_missing_portable_hash_still_records_the_row() -> None:
    original = live.check_alh_audit
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("portable_hash", None)
        return result

    live.check_alh_audit = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_audit = original
    assert "portable_hash" not in created
    assert created["kind"] == "alh_audit"
    assert created["manifest_hash"] == "manifest-hash"
    assert created["records_identity"] is True
    assert created["global_repro_required"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    assert "portable_hash" not in _dump(conn)


def test_a_missing_replayed_bit_still_records_the_row() -> None:
    original = live.check_alh_audit
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("replayed", None)
        return result

    live.check_alh_audit = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_audit = original
    assert "replayed" not in created
    assert created["records_identity"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    assert "replayed" not in _dump(conn)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_alh_audit (
            kind, manifest_hash, records_identity,
            global_repro_required, readable
        ) VALUES (?, ?, ?, ?, ?)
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
    omitted = live.store_alh_audit(
        conn,
        manifest_hash="manifest-hash",
        portable_hash="portable-hash",
        backend_hash="backend-hash",
        creator_key_id="creator-key",
        input_surface="input-surface",
        budget="budget",
        fallback_path="fallback-path",
        decision_state="decision-state",
        executed_at="executed-at",
    )
    _quiet(omitted)
    explicit = _store(conn, replayed=True, holds_sol=False)
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_a_planted_identity_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "alh_audit",
        "manifest-hash",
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


def test_a_planted_global_reproduction_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "alh_audit",
        "manifest-hash",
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


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "alh_audit",
        "manifest-hash",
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


def test_a_whitespace_manifest_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, manifest_hash=" ")
    _quiet(created, manifest_hash=" ")
    again = _store(conn, manifest_hash=" ", holds_sol=False)
    _quiet(again, manifest_hash=" ")
    assert _rows(conn) == [BLANK, PAIR]
    _stays_off(_dump(conn))


def test_a_spaced_manifest_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, manifest_hash=" manifest-hash")
    _quiet(created, manifest_hash=" manifest-hash")
    again = _store(conn, manifest_hash=" manifest-hash", routes_sol=False)
    _quiet(again, manifest_hash=" manifest-hash")
    assert _rows(conn) == [LEAD, PAIR]
    _stays_off(_dump(conn))


def test_a_different_manifest_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, manifest_hash="manifest-hash-2", replayed=True)
    _quiet(created, manifest_hash="manifest-hash-2")
    again = _store(
        conn,
        manifest_hash="manifest-hash-2",
        holds_sol=False,
        routes_sol=False,
    )
    _quiet(again, manifest_hash="manifest-hash-2")
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_returned_manifest_is_the_row() -> None:
    original = live.check_alh_audit
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["manifest_hash"] = "manifest-hash-2"
        return result

    live.check_alh_audit = marked
    try:
        seen = _store(conn)
        _quiet(seen, manifest_hash="manifest-hash-2")
    finally:
        live.check_alh_audit = original
    assert _rows(conn) == [OTHER]
    _stays_off(_dump(conn))


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_alh_audit
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "audit-secret"
        result["note"] = "audit-unstored"
        result["portable_hash"] = False
        result["backend_hash"] = False
        result["creator_key_id"] = False
        result["input_surface"] = False
        result["budget"] = False
        result["fallback_path"] = False
        result["decision_state"] = False
        result["executed_at"] = False
        result["replayed"] = False
        result["global_repro"] = False
        result["backend_matches"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_alh_audit = leaked
    try:
        created = _store(conn)
        other = _store(conn, manifest_hash="manifest-hash-2")
    finally:
        live.check_alh_audit = original
    assert created["kind"] == "alh_audit"
    assert created["manifest_hash"] == "manifest-hash"
    assert created["records_identity"] is True
    assert created["global_repro_required"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["manifest_hash"] == "manifest-hash-2"
    assert other["stored"] is False
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "alh_audit" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_alh_audit SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_alh_audit")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_note_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_alh_audit(  # type: ignore[call-arg]
            conn,
            manifest_hash="manifest-hash",
            portable_hash="portable-hash",
            backend_hash="backend-hash",
            creator_key_id="creator-key",
            input_surface="input-surface",
            budget="budget",
            fallback_path="fallback-path",
            decision_state="decision-state",
            executed_at="executed-at",
            body="audit-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_alh_audit(conn, "manifest-hash", "portable-hash")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_alh_audit(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
