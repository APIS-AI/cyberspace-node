"""A live benchmark is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_benchmark as benchmark_check  # noqa: E402
import sprawl_live_live_benchmark as live  # noqa: E402


class _HashName(str):
    pass


class _KindName(str):
    pass


class _HardwareName(str):
    pass


class _Count(int):
    pass


COLUMNS = [
    "kind",
    "shard_hash",
    "shared",
    "readable",
]

PAIR = (
    "live_benchmark",
    "shard-a",
    0,
    1,
)
BLANK = (
    "live_benchmark",
    " ",
    0,
    1,
)
LEAD = (
    "live_benchmark",
    " shard-a",
    0,
    1,
)
OTHER = (
    "live_benchmark",
    "shard-b",
    0,
    1,
)
CASE = (
    "live_benchmark",
    "SHARD-A",
    0,
    1,
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "shard_hash": "shard-a",
        "hardware_fingerprint": "gpu-a",
        "sample_count": 3,
        "median_ms": 4,
        "p95_ms": 5,
        "peak_vram_mb": 128,
        "shared": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-live-benchmark-")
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
    return live.store_live_benchmark(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, shard_hash, shared, readable
            FROM live_live_benchmark
            ORDER BY shard_hash
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except benchmark_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], shard_hash: str = "shard-a") -> None:
    assert result == {
        "kind": "live_benchmark",
        "readable": True,
        "stored": False,
        "shared": False,
        "shard_hash": shard_hash,
    }
    assert type(result["shard_hash"]) is str
    assert type(result["shared"]) is bool
    assert "hardware_fingerprint" not in result
    assert "sample_count" not in result
    assert "median_ms" not in result
    assert "p95_ms" not in result
    assert "peak_vram_mb" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "bench-secret" not in rendered
    assert "bench-unstored" not in rendered
    assert "bench-subclass-hw" not in rendered
    assert "gpu-a" not in rendered


def _stays_off(dumped: str) -> None:
    assert "bench-secret" not in dumped
    assert "bench-unstored" not in dumped
    assert "bench-subclass-hw" not in dumped
    assert "hardware_fingerprint" not in dumped
    assert "sample_count" not in dumped
    assert "median_ms" not in dumped
    assert "p95_ms" not in dumped
    assert "peak_vram_mb" not in dumped
    assert "gpu-a" not in dumped
    assert "gpu-b" not in dumped
    assert "128" not in dumped
    assert "4096" not in dumped
    assert "99" not in dumped
    assert "4.5" not in dumped
    assert "12.0" not in dumped
    assert "bad_hash" not in dumped
    assert "bad_hardware" not in dumped
    assert "bad_samples" not in dumped
    assert "bad_median" not in dumped
    assert "bad_vram" not in dumped
    assert "bad_p95" not in dumped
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
    _refuses(conn, "bad_hash", shard_hash=b"shard-a")
    _refuses(conn, "bad_hash", shard_hash=_HashName(""))
    _refuses(conn, "bad_hardware", hardware_fingerprint="")
    _refuses(conn, "bad_hardware", hardware_fingerprint=None)
    _refuses(conn, "bad_hardware", hardware_fingerprint=12)
    _refuses(conn, "bad_hardware", hardware_fingerprint=b"gpu-a")
    _refuses(conn, "bad_samples", sample_count=0)
    _refuses(conn, "bad_samples", sample_count=-1)
    _refuses(conn, "bad_samples", sample_count=True)
    _refuses(conn, "bad_samples", sample_count=False)
    _refuses(conn, "bad_samples", sample_count=1.5)
    _refuses(conn, "bad_samples", sample_count="3")
    _refuses(conn, "bad_median", median_ms=-1)
    _refuses(conn, "bad_median", median_ms=True)
    _refuses(conn, "bad_median", median_ms="4")
    _refuses(conn, "bad_vram", peak_vram_mb=-0.1)
    _refuses(conn, "bad_vram", peak_vram_mb=False)
    _refuses(conn, "bad_vram", peak_vram_mb="128")
    _refuses(conn, "bad_p95", p95_ms=3)
    _refuses(conn, "bad_p95", p95_ms=True)
    _refuses(conn, "bad_p95", p95_ms="5")
    _refuses(conn, "shared", shared=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "shared", shared=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "dishonest_claim", shared=1)
    _refuses(conn, "dishonest_claim", shared=None)
    _refuses(conn, "dishonest_claim", shared="bench-secret")
    _refuses(conn, "dishonest_claim", holds_sol=0)
    _refuses(conn, "dishonest_claim", holds_sol="no")
    _refuses(conn, "dishonest_claim", writes_balance="yes")
    _refuses(conn, "dishonest_claim", writes_balance=None)
    _refuses(conn, "dishonest_claim", routes_sol="bench-unstored")
    _refuses(conn, "bad_hash", shard_hash="", hardware_fingerprint="")
    _refuses(conn, "bad_hardware", hardware_fingerprint="", sample_count=0)
    _refuses(conn, "bad_samples", sample_count=0, median_ms=-1)
    _refuses(conn, "bad_median", median_ms=-1, peak_vram_mb=-0.1)
    _refuses(conn, "bad_vram", peak_vram_mb=-0.1, p95_ms=3)
    _refuses(conn, "bad_p95", p95_ms=3, shared=True)
    _refuses(conn, "dishonest_claim", shared="bench-secret", holds_sol=True)
    _refuses(conn, "shared", shared=True, routes_sol=True)


def test_a_benchmark_records_the_hash_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_live_benchmark"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_live_benchmark)")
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
        assert "public" not in lowered
    assert _rows(conn) == [PAIR]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        hardware_fingerprint="gpu-a",
        sample_count=3,
        median_ms=4,
        p95_ms=5,
        peak_vram_mb=128,
        shared=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_live_benchmark(
        conn,
        shard_hash="shard-a",
        hardware_fingerprint="gpu-a",
        sample_count=3,
        median_ms=4,
        p95_ms=5,
        peak_vram_mb=128,
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_fingerprint_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn, hardware_fingerprint="gpu-a")
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    for name in ("gpu-a", " ", "gpu-b", "bench-secret"):
        again = _store(conn, hardware_fingerprint=name)
        _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_sample_count_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn, sample_count=1)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    for count in (1, 3, 8, 99):
        again = _store(conn, sample_count=count)
        _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_median_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn, median_ms=0, p95_ms=0, peak_vram_mb=0)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again_zero = _store(conn, median_ms=0, p95_ms=0)
    _quiet(again_zero)
    again_equal = _store(conn, median_ms=4, p95_ms=4)
    _quiet(again_equal)
    again_float = _store(conn, median_ms=4.5, p95_ms=4.5)
    _quiet(again_float)
    again_wide = _store(conn, median_ms=10, p95_ms=12.0)
    _quiet(again_wide)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_p95_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn, p95_ms=4)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    for pace in (4, 5, 9.5, 100):
        again = _store(conn, p95_ms=pace)
        _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_peak_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn, peak_vram_mb=0)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    for peak in (0, 0.0, 128, 4096):
        again = _store(conn, peak_vram_mb=peak)
        _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_false_shared_bit_does_not_change_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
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
    pair = _store(conn, hardware_fingerprint="gpu-b")
    _quiet(pair)
    blank = _store(conn, shard_hash=" ", hardware_fingerprint="bench-secret")
    _quiet(blank, shard_hash=" ")
    lead = _store(conn, shard_hash=" shard-a", sample_count=8)
    _quiet(lead, shard_hash=" shard-a")
    other = _store(conn, shard_hash="shard-b", peak_vram_mb=4096)
    _quiet(other, shard_hash="shard-b")
    marked = _store(conn, shard_hash="SHARD-A", median_ms=4.5, p95_ms=9.5)
    _quiet(marked, shard_hash="SHARD-A")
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
    original = live.check_live_benchmark
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_live_benchmark = other
    try:
        created = _store(conn)
    finally:
        live.check_live_benchmark = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_live_benchmark_writes_nothing() -> None:
    original = live.check_live_benchmark
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "static_inspection"
        return result

    live.check_live_benchmark = other
    try:
        created = _store(conn)
    finally:
        live.check_live_benchmark = original
    assert created["kind"] == "static_inspection"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_live_benchmark
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_live_benchmark = missing
    try:
        created = _store(conn)
    finally:
        live.check_live_benchmark = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_live_benchmark
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_live_benchmark = noisy
    try:
        created = _store(conn)
    finally:
        live.check_live_benchmark = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_live_benchmark
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_live_benchmark = missing
    try:
        created = _store(conn)
    finally:
        live.check_live_benchmark = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_live_benchmark
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_live_benchmark = noisy
    try:
        created = _store(conn)
    finally:
        live.check_live_benchmark = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_live_benchmark

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_live_benchmark = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_live_benchmark = original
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
        result["kind"] = _KindName("live_benchmark")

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
        result["shard_hash"] = _HashName("shard-a")

    _swap(conn, marked)


def test_a_string_subclass_hash_is_history_rewrite() -> None:
    conn = _private()
    _refuses(conn, "history_rewrite", shard_hash=_HashName("shard-a"))
    assert _tables(conn) == []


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
        "sample_count",
        "median_ms",
        "p95_ms",
        "peak_vram_mb",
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
        result["sample_count"] = 0

    _swap(conn, noisy)


def test_a_fingerprint_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["hardware_fingerprint"] = "bench-secret"

    _swap(conn, marked)


def test_a_sample_count_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["sample_count"] = 8

    _swap(conn, marked)


def test_a_median_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["median_ms"] = 4.5

    _swap(conn, marked)


def test_a_p95_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["p95_ms"] = 9.5

    _swap(conn, marked)


def test_a_peak_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["peak_vram_mb"] = 4096

    _swap(conn, marked)


def test_a_missing_fingerprint_still_records_the_row() -> None:
    original = live.check_live_benchmark
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("hardware_fingerprint", None)
        return result

    live.check_live_benchmark = missing
    try:
        created = _store(conn, hardware_fingerprint="bench-secret")
    finally:
        live.check_live_benchmark = original
    assert "hardware_fingerprint" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "bench-secret" not in _dump(conn)


def test_a_missing_sample_count_still_records_the_row() -> None:
    original = live.check_live_benchmark
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("sample_count", None)
        return result

    live.check_live_benchmark = missing
    try:
        created = _store(conn, shard_hash="shard-b", sample_count=99)
    finally:
        live.check_live_benchmark = original
    assert "sample_count" not in created
    _quiet(created, shard_hash="shard-b")
    assert _rows(conn) == [OTHER]
    assert "99" not in _dump(conn)


def test_a_missing_median_still_records_the_row() -> None:
    original = live.check_live_benchmark
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("median_ms", None)
        return result

    live.check_live_benchmark = missing
    try:
        created = _store(conn, median_ms=4.5, p95_ms=9.5)
    finally:
        live.check_live_benchmark = original
    assert "median_ms" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "4.5" not in _dump(conn)


def test_a_missing_p95_still_records_the_row() -> None:
    original = live.check_live_benchmark
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("p95_ms", None)
        return result

    live.check_live_benchmark = missing
    try:
        created = _store(conn, shard_hash="shard-b", p95_ms=12.0)
    finally:
        live.check_live_benchmark = original
    assert "p95_ms" not in created
    _quiet(created, shard_hash="shard-b")
    assert _rows(conn) == [OTHER]
    assert "12.0" not in _dump(conn)


def test_a_missing_peak_still_records_the_row() -> None:
    original = live.check_live_benchmark
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("peak_vram_mb", None)
        return result

    live.check_live_benchmark = missing
    try:
        created = _store(conn, peak_vram_mb=4096)
    finally:
        live.check_live_benchmark = original
    assert "peak_vram_mb" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "4096" not in _dump(conn)


def test_a_false_measurement_on_the_result_still_records_the_row() -> None:
    original = live.check_live_benchmark
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["hardware_fingerprint"] = False
        result["sample_count"] = False
        result["median_ms"] = False
        result["p95_ms"] = False
        result["peak_vram_mb"] = False
        return result

    live.check_live_benchmark = marked
    try:
        created = _store(
            conn,
            hardware_fingerprint="bench-secret",
            sample_count=99,
            median_ms=4.5,
            p95_ms=9.5,
            peak_vram_mb=4096,
        )
    finally:
        live.check_live_benchmark = original
    assert created["hardware_fingerprint"] is False
    assert created["sample_count"] is False
    assert created["median_ms"] is False
    assert created["p95_ms"] is False
    assert created["peak_vram_mb"] is False
    assert created["shard_hash"] == "shard-a"
    assert created["shared"] is False
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    assert "bench-secret" not in dumped
    assert "99" not in dumped
    assert "4.5" not in dumped
    assert "4096" not in dumped
    assert "hardware_fingerprint" not in dumped
    assert "sample_count" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_live_benchmark (
            kind, shard_hash, shared, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_benchmark_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PAIR)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, hardware_fingerprint="bench-secret", sample_count=8)
    _quiet(again)
    omitted = live.store_live_benchmark(
        conn,
        shard_hash="shard-a",
        hardware_fingerprint="gpu-b",
        sample_count=1,
        median_ms=0,
        p95_ms=0,
        peak_vram_mb=0,
    )
    _quiet(omitted)
    explicit = _store(
        conn,
        hardware_fingerprint="bench-unstored",
        shared=False,
        routes_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_planted_shared_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "live_benchmark",
        "shard-a",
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
        "live_benchmark",
        "shard-a",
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
    created = _store(conn, shard_hash=" ", hardware_fingerprint="bench-secret")
    _quiet(created, shard_hash=" ")
    again = _store(conn, shard_hash=" ", holds_sol=False)
    _quiet(again, shard_hash=" ")
    assert _rows(conn) == [BLANK, PAIR]
    _stays_off(_dump(conn))


def test_a_spaced_hash_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, shard_hash=" shard-a", sample_count=8)
    _quiet(created, shard_hash=" shard-a")
    again = _store(conn, shard_hash=" shard-a", routes_sol=False)
    _quiet(again, shard_hash=" shard-a")
    assert _rows(conn) == [LEAD, PAIR]
    _stays_off(_dump(conn))


def test_a_different_hash_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(
        conn,
        shard_hash="shard-b",
        hardware_fingerprint="bench-unstored",
        peak_vram_mb=4096,
    )
    _quiet(created, shard_hash="shard-b")
    again = _store(
        conn,
        shard_hash="shard-b",
        sample_count=99,
        shared=False,
    )
    _quiet(again, shard_hash="shard-b")
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_case_different_hash_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, shard_hash="SHARD-A", median_ms=4.5, p95_ms=4.5)
    _quiet(created, shard_hash="SHARD-A")
    again = _store(conn, shard_hash="SHARD-A", peak_vram_mb=0)
    _quiet(again, shard_hash="SHARD-A")
    assert _rows(conn) == [CASE, PAIR]
    _stays_off(_dump(conn))


def test_a_returned_hash_is_the_row() -> None:
    original = live.check_live_benchmark
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["shard_hash"] = "shard-b"
        return result

    live.check_live_benchmark = marked
    try:
        seen = _store(conn, hardware_fingerprint="bench-secret", sample_count=8)
        _quiet(seen, shard_hash="shard-b")
    finally:
        live.check_live_benchmark = original
    assert _rows(conn) == [OTHER]
    _stays_off(_dump(conn))


def test_a_subclass_fingerprint_stays_off_the_row() -> None:
    conn = _private()
    created = _store(conn, hardware_fingerprint=_HardwareName("bench-subclass-hw"))
    _quiet(created)
    again = _store(conn, hardware_fingerprint=_HardwareName("bench-secret"))
    _quiet(again)
    assert _rows(conn) == [PAIR]
    _stays_off(_dump(conn))


def test_a_subclass_count_stays_off_the_row() -> None:
    conn = _private()
    created = _store(conn, sample_count=_Count(8), peak_vram_mb=_Count(128))
    _quiet(created)
    again = _store(conn, sample_count=_Count(1), peak_vram_mb=_Count(0))
    _quiet(again)
    assert _rows(conn) == [PAIR]
    _stays_off(_dump(conn))


def test_a_leaked_measurement_stays_off_the_row() -> None:
    original = live.check_live_benchmark
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "bench-secret"
        result["note"] = "bench-unstored"
        result["hardware_fingerprint"] = False
        result["sample_count"] = False
        result["median_ms"] = False
        result["p95_ms"] = False
        result["peak_vram_mb"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_live_benchmark = leaked
    try:
        created = _store(conn, sample_count=8)
        other = _store(
            conn,
            shard_hash="shard-b",
            hardware_fingerprint="bench-secret",
        )
    finally:
        live.check_live_benchmark = original
    assert created["kind"] == "live_benchmark"
    assert created["shard_hash"] == "shard-a"
    assert created["shared"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["shard_hash"] == "shard-b"
    assert other["stored"] is False
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_benchmark" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_live_benchmark SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_live_benchmark")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_measurement_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_live_benchmark(  # type: ignore[call-arg]
            conn,
            shard_hash="shard-a",
            hardware_fingerprint="gpu-a",
            sample_count=3,
            median_ms=4,
            p95_ms=5,
            peak_vram_mb=128,
            body="bench-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_live_benchmark(conn, "shard-a")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_live_benchmark(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
