"""A benchmark isolation is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_benchmark_isolation as isolation_check  # noqa: E402
import sprawl_live_benchmark_isolation as live  # noqa: E402


class _HashName(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "shard_hash",
    "sandboxed",
    "shared",
    "readable",
]


def _row(shard_hash: str = "shard-hash-1") -> tuple:
    return (
        "benchmark_isolation",
        shard_hash,
        1,
        0,
        1,
    )


PAIR = _row()
BLANK = _row(" ")
LEAD = _row(" shard-hash-1")
OTHER = _row("shard-hash-2")
CASE = _row("SHARD-HASH-1")


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "shard_hash": "shard-hash-1",
        "renders_shards": True,
        "sandboxed": True,
        "untrusted": True,
        "shares_results": False,
        "signed_share": False,
        "measurement_required": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-benchmark-isolation-")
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
    return live.store_benchmark_isolation(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, shard_hash, sandboxed, shared, readable
            FROM live_benchmark_isolation
            ORDER BY shard_hash
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except isolation_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    shard_hash: str = "shard-hash-1",
) -> None:
    assert result == {
        "kind": "benchmark_isolation",
        "readable": True,
        "stored": False,
        "sandboxed": True,
        "shared": False,
        "shard_hash": shard_hash,
    }
    assert type(result["shard_hash"]) is str
    assert type(result["sandboxed"]) is bool
    assert result["sandboxed"] is True
    assert type(result["shared"]) is bool
    assert result["shared"] is False
    assert "renders_shards" not in result
    assert "untrusted" not in result
    assert "shares_results" not in result
    assert "signed_share" not in result
    assert "measurement_required" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "isolation-secret" not in rendered
    assert "isolation-unstored" not in rendered
    assert "isolation-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "isolation-secret" not in dumped
    assert "isolation-unstored" not in dumped
    assert "isolation-subclass-print" not in dumped
    assert "renders_shards" not in dumped
    assert "untrusted" not in dumped
    assert "shares_results" not in dumped
    assert "signed_share" not in dumped
    assert "measurement_required" not in dumped
    assert "bad_hash" not in dumped
    assert "unsandboxed" not in dumped
    assert "trusted_executable" not in dumped
    assert "shared_benchmark" not in dumped
    assert "signing_enabled" not in dumped
    assert "skipped_measurement" not in dumped
    assert "text_measures" not in dumped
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
    _refuses(conn, "bad_hash", shard_hash="")
    _refuses(conn, "bad_hash", shard_hash=None)
    _refuses(conn, "bad_hash", shard_hash=1)
    _refuses(conn, "bad_hash", shard_hash=True)
    _refuses(conn, "bad_hash", shard_hash=False)
    _refuses(conn, "bad_hash", shard_hash=b"shard-hash-1")
    _refuses(conn, "bad_hash", shard_hash=_HashName(""))
    _refuses(conn, "history_rewrite", shard_hash=_HashName("shard-hash-1"))
    _refuses(
        conn,
        "history_rewrite",
        shard_hash=_HashName("isolation-subclass-print"),
    )
    _refuses(conn, "unsandboxed", sandboxed=False)
    _refuses(conn, "trusted_executable", untrusted=False)
    _refuses(conn, "shared_benchmark", shares_results=True)
    _refuses(conn, "signing_enabled", signed_share=True)
    _refuses(conn, "skipped_measurement", measurement_required=False)
    _refuses(conn, "text_measures", renders_shards=False)
    _refuses(conn, "dishonest_claim", renders_shards=1)
    _refuses(conn, "dishonest_claim", renders_shards=None)
    _refuses(conn, "dishonest_claim", renders_shards="isolation-secret")
    _refuses(conn, "dishonest_claim", sandboxed="yes")
    _refuses(conn, "dishonest_claim", untrusted=None)
    _refuses(conn, "dishonest_claim", shares_results="isolation-unstored")
    _refuses(conn, "dishonest_claim", signed_share=0)
    _refuses(conn, "dishonest_claim", measurement_required="yes")
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance="yes")
    _refuses(conn, "dishonest_claim", routes_sol=None)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "bad_hash", shard_hash="", holds_sol=True)
    _refuses(conn, "unsandboxed", sandboxed=False, holds_sol=True)
    _refuses(
        conn,
        "text_measures",
        renders_shards=False,
        holds_sol=True,
    )
    _refuses(
        conn,
        "shared_benchmark",
        shares_results=True,
        signed_share=True,
    )


def test_an_isolation_records_the_hash_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_benchmark_isolation"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_benchmark_isolation)")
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
        assert "public" not in lowered
    assert _rows(conn) == [PAIR]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        renders_shards=True,
        sandboxed=True,
        untrusted=True,
        shares_results=False,
        signed_share=False,
        measurement_required=True,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_benchmark_isolation(
        conn,
        shard_hash="shard-hash-1",
        renders_shards=True,
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_text_client_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        renders_shards=False,
        measurement_required=False,
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_rendering_client_does_not_write_again_after_text() -> None:
    conn = _private()
    created = _store(
        conn,
        renders_shards=False,
        measurement_required=False,
    )
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, renders_shards=True, measurement_required=True)
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_the_hashes_are_different_rows() -> None:
    conn = _private()
    pair = _store(conn, renders_shards=True)
    _quiet(pair)
    blank = _store(
        conn,
        shard_hash=" ",
        renders_shards=False,
        measurement_required=False,
    )
    _quiet(blank, shard_hash=" ")
    lead = _store(conn, shard_hash=" shard-hash-1")
    _quiet(lead, shard_hash=" shard-hash-1")
    other = _store(
        conn,
        shard_hash="shard-hash-2",
        renders_shards=False,
        measurement_required=False,
    )
    _quiet(other, shard_hash="shard-hash-2")
    marked = _store(conn, shard_hash="SHARD-HASH-1")
    _quiet(marked, shard_hash="SHARD-HASH-1")
    again = _store(
        conn,
        renders_shards=False,
        measurement_required=False,
        holds_sol=False,
    )
    _quiet(again)
    assert _rows(conn) == [
        BLANK,
        LEAD,
        CASE,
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


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_benchmark_isolation
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_benchmark_isolation = other
    try:
        created = _store(conn)
    finally:
        live.check_benchmark_isolation = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_benchmark_isolation_writes_nothing() -> None:
    original = live.check_benchmark_isolation
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "benchmark_threat"
        return result

    live.check_benchmark_isolation = other
    try:
        created = _store(conn)
    finally:
        live.check_benchmark_isolation = original
    assert created["kind"] == "benchmark_threat"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_benchmark_isolation
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_benchmark_isolation = missing
    try:
        created = _store(conn)
    finally:
        live.check_benchmark_isolation = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_benchmark_isolation
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_benchmark_isolation = noisy
    try:
        created = _store(conn)
    finally:
        live.check_benchmark_isolation = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_benchmark_isolation
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_benchmark_isolation = missing
    try:
        created = _store(conn)
    finally:
        live.check_benchmark_isolation = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_benchmark_isolation
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_benchmark_isolation = noisy
    try:
        created = _store(conn)
    finally:
        live.check_benchmark_isolation = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_benchmark_isolation

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_benchmark_isolation = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_benchmark_isolation = original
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
        result["kind"] = _KindName("benchmark_isolation")

    _swap(conn, marked)


def test_a_missing_hash_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["shard_hash"]

    _swap(conn, missing)


def test_an_empty_hash_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["shard_hash"] = ""

    _swap(conn, empty)


def test_a_hash_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["shard_hash"] = 1

    _swap(conn, marked)


def test_a_returned_hash_subclass_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["shard_hash"] = _HashName("shard-hash-1")

    _swap(conn, marked)


def test_a_string_subclass_hash_is_history_rewrite() -> None:
    conn = _private()
    _refuses(conn, "history_rewrite", shard_hash=_HashName("shard-hash-1"))
    assert _tables(conn) == []


def test_a_missing_sandboxed_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["sandboxed"]

    _swap(conn, missing)


def test_a_false_sandboxed_bit_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["sandboxed"] = False

    _swap(conn, marked)


def test_a_sandboxed_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["sandboxed"] = 1

    _swap(conn, noisy)


def test_a_missing_shared_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["shared"]

    _swap(conn, missing)


def test_a_true_shared_bit_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["shared"] = True

    _swap(conn, marked)


def test_a_shared_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["shared"] = 0

    _swap(conn, noisy)


def test_a_true_balance_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["balance"] = True

    _swap(conn, funded)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "renders_shards",
        "untrusted",
        "shares_results",
        "signed_share",
        "measurement_required",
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
        result["renders_shards"] = 0

    _swap(conn, noisy)


def test_a_renders_shards_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["renders_shards"] = True

    _swap(conn, marked)


def test_an_untrusted_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["untrusted"] = True

    _swap(conn, marked)


def test_a_shares_results_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["shares_results"] = "isolation-secret"

    _swap(conn, marked)


def test_a_signed_share_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["signed_share"] = True

    _swap(conn, marked)


def test_a_measurement_required_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["measurement_required"] = True

    _swap(conn, marked)


def test_a_missing_renders_shards_bit_still_records_the_row() -> None:
    original = live.check_benchmark_isolation
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("renders_shards", None)
        return result

    live.check_benchmark_isolation = missing
    try:
        created = _store(conn, renders_shards=True)
    finally:
        live.check_benchmark_isolation = original
    assert "renders_shards" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "renders_shards" not in _dump(conn)


def test_a_missing_untrusted_bit_still_records_the_row() -> None:
    original = live.check_benchmark_isolation
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("untrusted", None)
        return result

    live.check_benchmark_isolation = missing
    try:
        created = _store(conn, untrusted=True)
    finally:
        live.check_benchmark_isolation = original
    assert "untrusted" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "untrusted" not in _dump(conn)


def test_a_missing_shares_results_bit_still_records_the_row() -> None:
    original = live.check_benchmark_isolation
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("shares_results", None)
        return result

    live.check_benchmark_isolation = missing
    try:
        created = _store(conn, shares_results=False)
    finally:
        live.check_benchmark_isolation = original
    assert "shares_results" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "shares_results" not in _dump(conn)


def test_a_missing_signed_share_bit_still_records_the_row() -> None:
    original = live.check_benchmark_isolation
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("signed_share", None)
        return result

    live.check_benchmark_isolation = missing
    try:
        created = _store(conn, signed_share=False)
    finally:
        live.check_benchmark_isolation = original
    assert "signed_share" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "signed_share" not in _dump(conn)


def test_a_missing_measurement_required_bit_still_records_the_row() -> None:
    original = live.check_benchmark_isolation
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("measurement_required", None)
        return result

    live.check_benchmark_isolation = missing
    try:
        created = _store(
            conn,
            renders_shards=False,
            measurement_required=False,
        )
    finally:
        live.check_benchmark_isolation = original
    assert "measurement_required" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "measurement_required" not in _dump(conn)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_benchmark_isolation
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["renders_shards"] = False
        result["untrusted"] = False
        result["shares_results"] = False
        result["signed_share"] = False
        result["measurement_required"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_benchmark_isolation = marked
    try:
        created = _store(
            conn,
            renders_shards=False,
            measurement_required=False,
        )
    finally:
        live.check_benchmark_isolation = original
    assert created["renders_shards"] is False
    assert created["untrusted"] is False
    assert created["shares_results"] is False
    assert created["signed_share"] is False
    assert created["measurement_required"] is False
    assert created["shard_hash"] == "shard-hash-1"
    assert created["sandboxed"] is True
    assert created["shared"] is False
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    assert "renders_shards" not in dumped
    assert "untrusted" not in dumped
    assert "shares_results" not in dumped
    assert "signed_share" not in dumped
    assert "measurement_required" not in dumped
    assert "isolation-secret" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_benchmark_isolation (
            kind, shard_hash, sandboxed, shared, readable
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_isolation_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PAIR)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        renders_shards=False,
        measurement_required=False,
    )
    _quiet(again)
    omitted = live.store_benchmark_isolation(
        conn,
        shard_hash="shard-hash-1",
        renders_shards=True,
    )
    _quiet(omitted)
    explicit = _store(conn, untrusted=True, shares_results=False, routes_sol=False)
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_planted_sandboxed_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "benchmark_isolation",
        "shard-hash-1",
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


def test_a_planted_shared_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "benchmark_isolation",
        "shard-hash-1",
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
        "benchmark_isolation",
        "shard-hash-1",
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


def test_a_whitespace_hash_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(
        conn,
        shard_hash=" ",
        renders_shards=False,
        measurement_required=False,
    )
    _quiet(created, shard_hash=" ")
    again = _store(conn, shard_hash=" ", holds_sol=False)
    _quiet(again, shard_hash=" ")
    assert _rows(conn) == [BLANK, PAIR]
    _stays_off(_dump(conn))


def test_a_spaced_hash_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, shard_hash=" shard-hash-1")
    _quiet(created, shard_hash=" shard-hash-1")
    again = _store(conn, shard_hash=" shard-hash-1", routes_sol=False)
    _quiet(again, shard_hash=" shard-hash-1")
    assert _rows(conn) == [LEAD, PAIR]
    _stays_off(_dump(conn))


def test_a_different_hash_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(
        conn,
        shard_hash="shard-hash-2",
        renders_shards=False,
        measurement_required=False,
    )
    _quiet(created, shard_hash="shard-hash-2")
    again = _store(conn, shard_hash="shard-hash-2", untrusted=True, holds_sol=False)
    _quiet(again, shard_hash="shard-hash-2")
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_case_different_hash_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, shard_hash="SHARD-HASH-1")
    _quiet(created, shard_hash="SHARD-HASH-1")
    again = _store(conn, shard_hash="SHARD-HASH-1", sandboxed=True)
    _quiet(again, shard_hash="SHARD-HASH-1")
    assert _rows(conn) == [CASE, PAIR]
    _stays_off(_dump(conn))


def test_a_returned_hash_is_the_row() -> None:
    original = live.check_benchmark_isolation
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["shard_hash"] = "shard-hash-2"
        return result

    live.check_benchmark_isolation = marked
    try:
        seen = _store(
            conn,
            renders_shards=False,
            measurement_required=False,
        )
        _quiet(seen, shard_hash="shard-hash-2")
    finally:
        live.check_benchmark_isolation = original
    assert _rows(conn) == [OTHER]
    _stays_off(_dump(conn))


def test_a_leaked_flag_stays_off_the_row() -> None:
    original = live.check_benchmark_isolation
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "isolation-secret"
        result["note"] = "isolation-unstored"
        result["renders_shards"] = False
        result["untrusted"] = False
        result["shares_results"] = False
        result["signed_share"] = False
        result["measurement_required"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_benchmark_isolation = leaked
    try:
        created = _store(conn)
        other = _store(
            conn,
            shard_hash="shard-hash-2",
            renders_shards=False,
            measurement_required=False,
        )
    finally:
        live.check_benchmark_isolation = original
    assert created["kind"] == "benchmark_isolation"
    assert created["shard_hash"] == "shard-hash-1"
    assert created["sandboxed"] is True
    assert created["shared"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["shard_hash"] == "shard-hash-2"
    assert other["shared"] is False
    assert other["stored"] is False
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "benchmark_isolation" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_benchmark_isolation SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_benchmark_isolation")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_benchmark_isolation(  # type: ignore[call-arg]
            conn,
            shard_hash="shard-hash-1",
            renders_shards=True,
            body="isolation-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_benchmark_isolation(conn, "shard-hash-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_benchmark_isolation(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
