"""A benchmark cache is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_benchmark_cache as cache_check  # noqa: E402
import sprawl_live_benchmark_cache as live  # noqa: E402


class _HashName(str):
    pass


class _KindName(str):
    pass


class _PrintName(str):
    pass


COLUMNS = [
    "kind",
    "shard_hash",
    "private",
    "shared",
    "readable",
]

PAIR = (
    "benchmark_cache",
    "shard-1",
    1,
    0,
    1,
)
BLANK = (
    "benchmark_cache",
    " ",
    1,
    0,
    1,
)
LEAD = (
    "benchmark_cache",
    " shard-1",
    1,
    0,
    1,
)
OTHER = (
    "benchmark_cache",
    "shard-2",
    1,
    0,
    1,
)
CASE = (
    "benchmark_cache",
    "SHARD-1",
    1,
    0,
    1,
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "shard_hash": "shard-1",
        "hardware_fingerprint": "gpu-1",
        "private": True,
        "shared": False,
        "hash_changed": False,
        "hardware_changed": False,
        "rebenchmark": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-benchmark-cache-")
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
    return live.store_benchmark_cache(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, shard_hash, private, shared, readable
            FROM live_benchmark_cache
            ORDER BY shard_hash
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except cache_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], shard_hash: str = "shard-1") -> None:
    assert result == {
        "kind": "benchmark_cache",
        "readable": True,
        "stored": False,
        "private": True,
        "shared": False,
        "shard_hash": shard_hash,
    }
    assert type(result["shard_hash"]) is str
    assert type(result["private"]) is bool
    assert type(result["shared"]) is bool
    assert "hardware_fingerprint" not in result
    assert "hash_changed" not in result
    assert "hardware_changed" not in result
    assert "rebenchmark" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "cache-secret" not in rendered
    assert "cache-unstored" not in rendered
    assert "cache-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "cache-secret" not in dumped
    assert "cache-unstored" not in dumped
    assert "cache-subclass-print" not in dumped
    assert "hardware_fingerprint" not in dumped
    assert "hash_changed" not in dumped
    assert "hardware_changed" not in dumped
    assert "rebenchmark" not in dumped
    assert "gpu-1" not in dumped
    assert "gpu-2" not in dumped
    assert "GPU-1" not in dumped
    assert "bad_hash" not in dumped
    assert "bad_hardware" not in dumped
    assert "shared_cache" not in dumped
    assert "stale_cache" not in dumped
    assert "needless_benchmark" not in dumped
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
    _refuses(conn, "bad_hash", shard_hash=b"shard-1")
    _refuses(conn, "bad_hash", shard_hash=_HashName(""))
    _refuses(conn, "bad_hardware", hardware_fingerprint="")
    _refuses(conn, "bad_hardware", hardware_fingerprint=None)
    _refuses(conn, "bad_hardware", hardware_fingerprint=7)
    _refuses(conn, "bad_hardware", hardware_fingerprint=True)
    _refuses(conn, "bad_hardware", hardware_fingerprint=b"gpu-1")
    _refuses(conn, "bad_hardware", hardware_fingerprint=_PrintName(""))
    _refuses(conn, "shared_cache", private=False)
    _refuses(conn, "shared_cache", shared=True)
    _refuses(conn, "shared_cache", private=False, shared=True)
    _refuses(conn, "stale_cache", hash_changed=True)
    _refuses(conn, "stale_cache", hardware_changed=True)
    _refuses(conn, "stale_cache", hash_changed=True, hardware_changed=True)
    _refuses(conn, "stale_cache", hash_changed=True, rebenchmark=False)
    _refuses(conn, "needless_benchmark", rebenchmark=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "stale_cache", hash_changed=True, holds_sol=True)
    _refuses(conn, "needless_benchmark", rebenchmark=True, routes_sol=True)
    _refuses(conn, "shared_cache", private=False, hash_changed=True)
    _refuses(conn, "dishonest_claim", private=1)
    _refuses(conn, "dishonest_claim", private=None)
    _refuses(conn, "dishonest_claim", private="cache-secret")
    _refuses(conn, "dishonest_claim", shared=0)
    _refuses(conn, "dishonest_claim", shared="false")
    _refuses(conn, "dishonest_claim", hash_changed="yes")
    _refuses(conn, "dishonest_claim", hardware_changed="false")
    _refuses(conn, "dishonest_claim", rebenchmark="cache-unstored")
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", writes_balance="yes")
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "dishonest_claim", routes_sol="cache-secret")
    _refuses(conn, "bad_hash", shard_hash="", hardware_fingerprint="")
    _refuses(conn, "bad_hardware", hardware_fingerprint="", private=False)
    _refuses(conn, "dishonest_claim", private="cache-secret", shared=True)
    _refuses(conn, "shared_cache", private=False, shared=True, rebenchmark=True)


def test_a_cache_records_the_hash_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_benchmark_cache"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_benchmark_cache)")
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
        hardware_fingerprint="gpu-1",
        private=True,
        shared=False,
        hash_changed=False,
        hardware_changed=False,
        rebenchmark=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_benchmark_cache(
        conn,
        shard_hash="shard-1",
        hardware_fingerprint="gpu-1",
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_fingerprint_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn, hardware_fingerprint="gpu-1")
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    for name in ("gpu-1", " ", "gpu-2", "GPU-1", "cache-secret", "cache-unstored"):
        again = _store(conn, hardware_fingerprint=name)
        _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_hash_change_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, hash_changed=True, rebenchmark=True)
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_hardware_change_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        hardware_changed=True,
        rebenchmark=True,
        hardware_fingerprint="cache-secret",
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_both_changes_do_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        hash_changed=True,
        hardware_changed=True,
        rebenchmark=True,
        hardware_fingerprint="cache-unstored",
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_change_still_records_only_the_hash() -> None:
    conn = _private()
    created = _store(
        conn,
        hash_changed=True,
        hardware_changed=True,
        rebenchmark=True,
        hardware_fingerprint="cache-secret",
    )
    _quiet(created)
    assert _rows(conn) == [PAIR]
    _stays_off(_dump(conn))


def test_a_false_change_bit_does_not_change_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        hash_changed=False,
        hardware_changed=False,
        rebenchmark=False,
        shared=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_the_hashes_are_different_rows() -> None:
    conn = _private()
    pair = _store(conn, hardware_fingerprint="gpu-2")
    _quiet(pair)
    blank = _store(conn, shard_hash=" ", hardware_fingerprint="cache-secret")
    _quiet(blank, shard_hash=" ")
    lead = _store(
        conn,
        shard_hash=" shard-1",
        hash_changed=True,
        rebenchmark=True,
    )
    _quiet(lead, shard_hash=" shard-1")
    other = _store(
        conn,
        shard_hash="shard-2",
        hardware_changed=True,
        rebenchmark=True,
    )
    _quiet(other, shard_hash="shard-2")
    marked = _store(conn, shard_hash="SHARD-1", hardware_fingerprint="GPU-1")
    _quiet(marked, shard_hash="SHARD-1")
    again = _store(conn, shared=False, holds_sol=False)
    _quiet(again)
    assert _rows(conn) == [BLANK, LEAD, CASE, PAIR, OTHER]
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
    original = live.check_benchmark_cache
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_benchmark_cache = other
    try:
        created = _store(conn)
    finally:
        live.check_benchmark_cache = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_benchmark_cache_writes_nothing() -> None:
    original = live.check_benchmark_cache
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "live_benchmark"
        return result

    live.check_benchmark_cache = other
    try:
        created = _store(conn)
    finally:
        live.check_benchmark_cache = original
    assert created["kind"] == "live_benchmark"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_benchmark_cache
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_benchmark_cache = missing
    try:
        created = _store(conn)
    finally:
        live.check_benchmark_cache = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_benchmark_cache
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_benchmark_cache = noisy
    try:
        created = _store(conn)
    finally:
        live.check_benchmark_cache = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_benchmark_cache
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_benchmark_cache = missing
    try:
        created = _store(conn)
    finally:
        live.check_benchmark_cache = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_benchmark_cache
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_benchmark_cache = noisy
    try:
        created = _store(conn)
    finally:
        live.check_benchmark_cache = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_benchmark_cache

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_benchmark_cache = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_benchmark_cache = original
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
        result["kind"] = _KindName("benchmark_cache")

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
        result["shard_hash"] = _HashName("shard-1")

    _swap(conn, marked)


def test_a_string_subclass_hash_is_history_rewrite() -> None:
    conn = _private()
    _refuses(conn, "history_rewrite", shard_hash=_HashName("shard-1"))
    assert _tables(conn) == []


def test_a_missing_private_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["private"]

    _swap(conn, missing)


def test_a_false_private_bit_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["private"] = False

    _swap(conn, marked)


def test_a_private_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["private"] = 1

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
        "hardware_fingerprint",
        "hash_changed",
        "hardware_changed",
        "rebenchmark",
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
        result["rebenchmark"] = 0

    _swap(conn, noisy)


def test_a_fingerprint_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["hardware_fingerprint"] = "cache-secret"

    _swap(conn, marked)


def test_a_hash_change_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["hash_changed"] = True

    _swap(conn, marked)


def test_a_hardware_change_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["hardware_changed"] = True

    _swap(conn, marked)


def test_a_rebenchmark_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["rebenchmark"] = True

    _swap(conn, marked)


def test_a_missing_fingerprint_still_records_the_row() -> None:
    original = live.check_benchmark_cache
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("hardware_fingerprint", None)
        return result

    live.check_benchmark_cache = missing
    try:
        created = _store(conn, hardware_fingerprint="cache-secret")
    finally:
        live.check_benchmark_cache = original
    assert "hardware_fingerprint" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "cache-secret" not in _dump(conn)


def test_a_missing_hash_change_still_records_the_row() -> None:
    original = live.check_benchmark_cache
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("hash_changed", None)
        return result

    live.check_benchmark_cache = missing
    try:
        created = _store(conn, hash_changed=True, rebenchmark=True)
    finally:
        live.check_benchmark_cache = original
    assert "hash_changed" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "hash_changed" not in _dump(conn)


def test_a_missing_hardware_change_still_records_the_row() -> None:
    original = live.check_benchmark_cache
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("hardware_changed", None)
        return result

    live.check_benchmark_cache = missing
    try:
        created = _store(
            conn,
            shard_hash="shard-2",
            hardware_changed=True,
            rebenchmark=True,
            hardware_fingerprint="cache-secret",
        )
    finally:
        live.check_benchmark_cache = original
    assert "hardware_changed" not in created
    _quiet(created, shard_hash="shard-2")
    assert _rows(conn) == [OTHER]
    assert "cache-secret" not in _dump(conn)
    assert "hardware_changed" not in _dump(conn)


def test_a_missing_rebenchmark_still_records_the_row() -> None:
    original = live.check_benchmark_cache
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("rebenchmark", None)
        return result

    live.check_benchmark_cache = missing
    try:
        created = _store(
            conn,
            hash_changed=True,
            hardware_changed=True,
            rebenchmark=True,
        )
    finally:
        live.check_benchmark_cache = original
    assert "rebenchmark" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "rebenchmark" not in _dump(conn)


def test_a_false_change_on_the_result_still_records_the_row() -> None:
    original = live.check_benchmark_cache
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["hardware_fingerprint"] = False
        result["hash_changed"] = False
        result["hardware_changed"] = False
        result["rebenchmark"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_benchmark_cache = marked
    try:
        created = _store(
            conn,
            hardware_fingerprint="cache-secret",
            hash_changed=True,
            hardware_changed=True,
            rebenchmark=True,
        )
    finally:
        live.check_benchmark_cache = original
    assert created["hardware_fingerprint"] is False
    assert created["hash_changed"] is False
    assert created["hardware_changed"] is False
    assert created["rebenchmark"] is False
    assert created["shard_hash"] == "shard-1"
    assert created["private"] is True
    assert created["shared"] is False
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    assert "cache-secret" not in dumped
    assert "hardware_fingerprint" not in dumped
    assert "hash_changed" not in dumped
    assert "rebenchmark" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_benchmark_cache (
            kind, shard_hash, private, shared, readable
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_cache_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PAIR)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, hash_changed=True, rebenchmark=True)
    _quiet(again)
    omitted = live.store_benchmark_cache(
        conn,
        shard_hash="shard-1",
        hardware_fingerprint="cache-secret",
    )
    _quiet(omitted)
    explicit = _store(
        conn,
        hardware_fingerprint="cache-unstored",
        hardware_changed=True,
        rebenchmark=True,
        routes_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_planted_private_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "benchmark_cache",
        "shard-1",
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
        "benchmark_cache",
        "shard-1",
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
        "benchmark_cache",
        "shard-1",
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
        hardware_fingerprint="cache-secret",
    )
    _quiet(created, shard_hash=" ")
    again = _store(conn, shard_hash=" ", holds_sol=False)
    _quiet(again, shard_hash=" ")
    assert _rows(conn) == [BLANK, PAIR]
    _stays_off(_dump(conn))


def test_a_spaced_hash_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(
        conn,
        shard_hash=" shard-1",
        hash_changed=True,
        rebenchmark=True,
    )
    _quiet(created, shard_hash=" shard-1")
    again = _store(conn, shard_hash=" shard-1", routes_sol=False)
    _quiet(again, shard_hash=" shard-1")
    assert _rows(conn) == [LEAD, PAIR]
    _stays_off(_dump(conn))


def test_a_different_hash_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(
        conn,
        shard_hash="shard-2",
        hardware_changed=True,
        rebenchmark=True,
        hardware_fingerprint="cache-unstored",
    )
    _quiet(created, shard_hash="shard-2")
    again = _store(
        conn,
        shard_hash="shard-2",
        hash_changed=True,
        hardware_changed=True,
        rebenchmark=True,
    )
    _quiet(again, shard_hash="shard-2")
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_case_different_hash_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, shard_hash="SHARD-1", hardware_fingerprint="GPU-1")
    _quiet(created, shard_hash="SHARD-1")
    again = _store(conn, shard_hash="SHARD-1", shared=False)
    _quiet(again, shard_hash="SHARD-1")
    assert _rows(conn) == [CASE, PAIR]
    _stays_off(_dump(conn))


def test_a_returned_hash_is_the_row() -> None:
    original = live.check_benchmark_cache
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["shard_hash"] = "shard-2"
        return result

    live.check_benchmark_cache = marked
    try:
        seen = _store(
            conn,
            hash_changed=True,
            rebenchmark=True,
            hardware_fingerprint="cache-secret",
        )
        _quiet(seen, shard_hash="shard-2")
    finally:
        live.check_benchmark_cache = original
    assert _rows(conn) == [OTHER]
    _stays_off(_dump(conn))


def test_a_subclass_fingerprint_stays_off_the_row() -> None:
    conn = _private()
    created = _store(
        conn,
        hardware_fingerprint=_PrintName("cache-subclass-print"),
    )
    _quiet(created)
    again = _store(conn, hardware_fingerprint=_PrintName("cache-secret"))
    _quiet(again)
    assert _rows(conn) == [PAIR]
    _stays_off(_dump(conn))


def test_a_leaked_change_stays_off_the_row() -> None:
    original = live.check_benchmark_cache
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "cache-secret"
        result["note"] = "cache-unstored"
        result["hardware_fingerprint"] = False
        result["hash_changed"] = False
        result["hardware_changed"] = False
        result["rebenchmark"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_benchmark_cache = leaked
    try:
        created = _store(conn, hardware_fingerprint="cache-subclass-print")
        other = _store(
            conn,
            shard_hash="shard-2",
            hardware_fingerprint="cache-secret",
            hash_changed=True,
            rebenchmark=True,
        )
    finally:
        live.check_benchmark_cache = original
    assert created["kind"] == "benchmark_cache"
    assert created["shard_hash"] == "shard-1"
    assert created["private"] is True
    assert created["shared"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["shard_hash"] == "shard-2"
    assert other["stored"] is False
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "benchmark_cache" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_benchmark_cache SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_benchmark_cache")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_fingerprint_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_benchmark_cache(  # type: ignore[call-arg]
            conn,
            shard_hash="shard-1",
            hardware_fingerprint="gpu-1",
            body="cache-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_benchmark_cache(conn, "shard-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_benchmark_cache(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
