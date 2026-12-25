"""A static inspection is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_static_inspection as live  # noqa: E402
import sprawl_static_inspection as inspection_check  # noqa: E402


class _HashName(str):
    pass


class _KindName(str):
    pass


class _PrintName(str):
    pass


class _QuantName(str):
    pass


class _Count(int):
    pass


COLUMNS = [
    "kind",
    "shard_hash",
    "from_weights",
    "readable",
]

PAIR = (
    "static_inspection",
    "shard-hash-0",
    1,
    1,
)
BLANK = (
    "static_inspection",
    " ",
    1,
    1,
)
LEAD = (
    "static_inspection",
    " shard-hash-0",
    1,
    1,
)
OTHER = (
    "static_inspection",
    "shard-hash-1",
    1,
    1,
)
CASE = (
    "static_inspection",
    "SHARD-HASH-0",
    1,
    1,
)

_QUANTIZATIONS = (
    "fp32",
    "fp16",
    "bf16",
    "int8",
    "int4",
    "ternary",
    "1-bit",
    "mixed",
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "shard_hash": "shard-hash-0",
        "parameter_count": 4,
        "file_bytes": 128,
        "quantization": "fp32",
        "architecture_fingerprint": "arch-fp-0",
        "from_weights": True,
        "from_skeleton": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-static-inspection-")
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
    return live.store_static_inspection(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, shard_hash, from_weights, readable
            FROM live_static_inspection
            ORDER BY shard_hash
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except inspection_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], shard_hash: str = "shard-hash-0") -> None:
    assert result == {
        "kind": "static_inspection",
        "readable": True,
        "stored": False,
        "from_weights": True,
        "shard_hash": shard_hash,
    }
    assert type(result["shard_hash"]) is str
    assert type(result["from_weights"]) is bool
    assert "parameter_count" not in result
    assert "file_bytes" not in result
    assert "quantization" not in result
    assert "architecture_fingerprint" not in result
    assert "from_skeleton" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "inspect-secret" not in rendered
    assert "inspect-unstored" not in rendered
    assert "inspect-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "inspect-secret" not in dumped
    assert "inspect-unstored" not in dumped
    assert "inspect-subclass-print" not in dumped
    assert "parameter_count" not in dumped
    assert "file_bytes" not in dumped
    assert "quantization" not in dumped
    assert "architecture_fingerprint" not in dumped
    assert "from_skeleton" not in dumped
    assert "arch-fp-0" not in dumped
    assert "arch-fp-1" not in dumped
    for name in _QUANTIZATIONS:
        assert name not in dumped
    assert "128" not in dumped
    assert "bad_hash" not in dumped
    assert "bad_fingerprint" not in dumped
    assert "bad_count" not in dumped
    assert "bad_size" not in dumped
    assert "bad_quantization" not in dumped
    assert "not_from_weights" not in dumped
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
    _refuses(conn, "bad_hash", shard_hash=b"shard-hash-0")
    _refuses(conn, "bad_hash", shard_hash=_HashName(""))
    _refuses(conn, "bad_fingerprint", architecture_fingerprint="")
    _refuses(conn, "bad_fingerprint", architecture_fingerprint=None)
    _refuses(conn, "bad_fingerprint", architecture_fingerprint=7)
    _refuses(conn, "bad_fingerprint", architecture_fingerprint=b"arch-fp-0")
    _refuses(conn, "bad_count", parameter_count=-1)
    _refuses(conn, "bad_count", parameter_count=1.2)
    _refuses(conn, "bad_count", parameter_count=True)
    _refuses(conn, "bad_count", parameter_count=False)
    _refuses(conn, "bad_count", parameter_count="4")
    _refuses(conn, "bad_size", file_bytes=-1)
    _refuses(conn, "bad_size", file_bytes=2.0)
    _refuses(conn, "bad_size", file_bytes=True)
    _refuses(conn, "bad_size", file_bytes=False)
    _refuses(conn, "bad_size", file_bytes="128")
    _refuses(conn, "bad_quantization", quantization="fp64")
    _refuses(conn, "bad_quantization", quantization="")
    _refuses(conn, "bad_quantization", quantization=None)
    _refuses(conn, "bad_quantization", quantization="FP32")
    _refuses(conn, "bad_quantization", quantization="1-bit ")
    _refuses(conn, "not_from_weights", from_weights=False)
    _refuses(conn, "from_skeleton", from_skeleton=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "from_skeleton", from_skeleton=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "dishonest_claim", from_weights=1)
    _refuses(conn, "dishonest_claim", from_weights=None)
    _refuses(conn, "dishonest_claim", from_weights="inspect-secret")
    _refuses(conn, "dishonest_claim", from_skeleton=0)
    _refuses(conn, "dishonest_claim", from_skeleton="false")
    _refuses(conn, "dishonest_claim", from_skeleton="inspect-unstored")
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", writes_balance="yes")
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "dishonest_claim", routes_sol="inspect-secret")
    _refuses(conn, "bad_hash", shard_hash="", architecture_fingerprint="")
    _refuses(
        conn,
        "bad_fingerprint",
        architecture_fingerprint="",
        parameter_count=-1,
    )
    _refuses(conn, "bad_count", parameter_count=-1, file_bytes=-1)
    _refuses(conn, "bad_size", file_bytes=-1, quantization="fp64")
    _refuses(
        conn,
        "bad_quantization",
        quantization="fp64",
        from_weights="inspect-unstored",
    )
    _refuses(
        conn,
        "dishonest_claim",
        from_weights="inspect-secret",
        from_skeleton=True,
    )
    _refuses(conn, "not_from_weights", from_weights=False, from_skeleton=True)
    _refuses(conn, "from_skeleton", from_skeleton=True, holds_sol=True)


def test_an_inspection_records_the_hash_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_static_inspection"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_static_inspection)")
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
        parameter_count=4,
        file_bytes=128,
        quantization="fp32",
        architecture_fingerprint="arch-fp-0",
        from_weights=True,
        from_skeleton=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_static_inspection(
        conn,
        shard_hash="shard-hash-0",
        parameter_count=4,
        file_bytes=128,
        quantization="fp32",
        architecture_fingerprint="arch-fp-0",
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_count_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn, parameter_count=0)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    for count in (0, 1, 4, 99):
        again = _store(conn, parameter_count=count)
        _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)
    assert "99" not in before


def test_a_size_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn, file_bytes=0)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    for size in (0, 1, 128, 4096):
        again = _store(conn, file_bytes=size)
        _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)
    assert "4096" not in before


def test_a_quantization_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn, quantization="fp32")
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    for name in _QUANTIZATIONS:
        again = _store(conn, quantization=name)
        _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_fingerprint_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn, architecture_fingerprint="arch-fp-0")
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    spaced = _store(conn, architecture_fingerprint=" ")
    _quiet(spaced)
    noted = _store(
        conn,
        architecture_fingerprint="inspect-secret",
        quantization="mixed",
        parameter_count=0,
        file_bytes=0,
    )
    _quiet(noted)
    other = _store(conn, architecture_fingerprint="inspect-unstored")
    _quiet(other)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_false_skeleton_bit_does_not_change_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        from_skeleton=False,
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
    pair = _store(conn, quantization="fp16")
    _quiet(pair)
    blank = _store(conn, shard_hash=" ", architecture_fingerprint="inspect-secret")
    _quiet(blank, shard_hash=" ")
    lead = _store(conn, shard_hash=" shard-hash-0", quantization="1-bit")
    _quiet(lead, shard_hash=" shard-hash-0")
    other = _store(conn, shard_hash="shard-hash-1", quantization="mixed")
    _quiet(other, shard_hash="shard-hash-1")
    marked = _store(conn, shard_hash="SHARD-HASH-0", quantization="ternary")
    _quiet(marked, shard_hash="SHARD-HASH-0")
    again = _store(conn, from_skeleton=False, holds_sol=False)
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
    original = live.check_static_inspection
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_static_inspection = other
    try:
        created = _store(conn)
    finally:
        live.check_static_inspection = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_static_inspection_writes_nothing() -> None:
    original = live.check_static_inspection
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "skeleton_intent"
        return result

    live.check_static_inspection = other
    try:
        created = _store(conn)
    finally:
        live.check_static_inspection = original
    assert created["kind"] == "skeleton_intent"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_static_inspection
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_static_inspection = missing
    try:
        created = _store(conn)
    finally:
        live.check_static_inspection = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_static_inspection
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_static_inspection = noisy
    try:
        created = _store(conn)
    finally:
        live.check_static_inspection = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_static_inspection
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_static_inspection = missing
    try:
        created = _store(conn)
    finally:
        live.check_static_inspection = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_static_inspection
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_static_inspection = noisy
    try:
        created = _store(conn)
    finally:
        live.check_static_inspection = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_static_inspection

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_static_inspection = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_static_inspection = original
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
        result["kind"] = _KindName("static_inspection")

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
        result["shard_hash"] = _HashName("shard-hash-0")

    _swap(conn, marked)


def test_a_string_subclass_hash_is_history_rewrite() -> None:
    conn = _private()
    _refuses(conn, "history_rewrite", shard_hash=_HashName("shard-hash-0"))
    assert _tables(conn) == []


def test_a_missing_from_weights_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["from_weights"]

    _swap(conn, missing)


def test_a_false_from_weights_bit_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["from_weights"] = False

    _swap(conn, marked)


def test_a_from_weights_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["from_weights"] = 1

    _swap(conn, noisy)


def test_a_true_balance_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["balance"] = True

    _swap(conn, funded)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "parameter_count",
        "file_bytes",
        "quantization",
        "architecture_fingerprint",
        "from_skeleton",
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
        result["parameter_count"] = 0

    _swap(conn, noisy)


def test_a_count_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["parameter_count"] = 4

    _swap(conn, marked)


def test_a_size_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["file_bytes"] = 128

    _swap(conn, marked)


def test_a_quantization_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["quantization"] = "fp16"

    _swap(conn, marked)


def test_a_fingerprint_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["architecture_fingerprint"] = "inspect-secret"

    _swap(conn, marked)


def test_a_missing_count_still_records_the_row() -> None:
    original = live.check_static_inspection
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("parameter_count", None)
        return result

    live.check_static_inspection = missing
    try:
        created = _store(conn, parameter_count=99)
    finally:
        live.check_static_inspection = original
    assert "parameter_count" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "99" not in _dump(conn)


def test_a_missing_size_still_records_the_row() -> None:
    original = live.check_static_inspection
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("file_bytes", None)
        return result

    live.check_static_inspection = missing
    try:
        created = _store(conn, shard_hash="shard-hash-1", file_bytes=4096)
    finally:
        live.check_static_inspection = original
    assert "file_bytes" not in created
    _quiet(created, shard_hash="shard-hash-1")
    assert _rows(conn) == [OTHER]
    assert "4096" not in _dump(conn)


def test_a_missing_quantization_still_records_the_row() -> None:
    original = live.check_static_inspection
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("quantization", None)
        return result

    live.check_static_inspection = missing
    try:
        created = _store(conn, quantization="1-bit")
    finally:
        live.check_static_inspection = original
    assert "quantization" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "1-bit" not in _dump(conn)


def test_a_missing_fingerprint_still_records_the_row() -> None:
    original = live.check_static_inspection
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("architecture_fingerprint", None)
        return result

    live.check_static_inspection = missing
    try:
        created = _store(
            conn,
            shard_hash="shard-hash-1",
            architecture_fingerprint="inspect-secret",
        )
    finally:
        live.check_static_inspection = original
    assert "architecture_fingerprint" not in created
    _quiet(created, shard_hash="shard-hash-1")
    assert _rows(conn) == [OTHER]
    assert "inspect-secret" not in _dump(conn)


def test_a_missing_skeleton_bit_still_records_the_row() -> None:
    original = live.check_static_inspection
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("from_skeleton", None)
        return result

    live.check_static_inspection = missing
    try:
        created = _store(conn, from_skeleton=False, quantization="mixed")
    finally:
        live.check_static_inspection = original
    assert "from_skeleton" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "mixed" not in _dump(conn)
    assert "from_skeleton" not in _dump(conn)


def test_a_false_count_on_the_result_still_records_the_row() -> None:
    original = live.check_static_inspection
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["parameter_count"] = False
        result["file_bytes"] = False
        result["quantization"] = False
        result["architecture_fingerprint"] = False
        result["from_skeleton"] = False
        return result

    live.check_static_inspection = marked
    try:
        created = _store(
            conn,
            parameter_count=99,
            file_bytes=4096,
            quantization="ternary",
            architecture_fingerprint="inspect-secret",
        )
    finally:
        live.check_static_inspection = original
    assert created["parameter_count"] is False
    assert created["file_bytes"] is False
    assert created["quantization"] is False
    assert created["architecture_fingerprint"] is False
    assert created["from_skeleton"] is False
    assert created["shard_hash"] == "shard-hash-0"
    assert created["from_weights"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    assert "99" not in dumped
    assert "4096" not in dumped
    assert "ternary" not in dumped
    assert "inspect-secret" not in dumped
    assert "parameter_count" not in dumped
    assert "architecture_fingerprint" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_static_inspection (
            kind, shard_hash, from_weights, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_inspection_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PAIR)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, quantization="1-bit")
    _quiet(again)
    omitted = live.store_static_inspection(
        conn,
        shard_hash="shard-hash-0",
        parameter_count=0,
        file_bytes=0,
        quantization="mixed",
        architecture_fingerprint="inspect-secret",
    )
    _quiet(omitted)
    explicit = _store(
        conn,
        architecture_fingerprint="inspect-unstored",
        from_skeleton=False,
        routes_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_planted_from_weights_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "static_inspection",
        "shard-hash-0",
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


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "static_inspection",
        "shard-hash-0",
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


def test_a_whitespace_hash_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(
        conn,
        shard_hash=" ",
        architecture_fingerprint="inspect-secret",
    )
    _quiet(created, shard_hash=" ")
    again = _store(conn, shard_hash=" ", holds_sol=False)
    _quiet(again, shard_hash=" ")
    assert _rows(conn) == [BLANK, PAIR]
    _stays_off(_dump(conn))


def test_a_spaced_hash_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, shard_hash=" shard-hash-0", quantization="fp16")
    _quiet(created, shard_hash=" shard-hash-0")
    again = _store(conn, shard_hash=" shard-hash-0", routes_sol=False)
    _quiet(again, shard_hash=" shard-hash-0")
    assert _rows(conn) == [LEAD, PAIR]
    _stays_off(_dump(conn))


def test_a_different_hash_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(
        conn,
        shard_hash="shard-hash-1",
        quantization="mixed",
        architecture_fingerprint="inspect-unstored",
    )
    _quiet(created, shard_hash="shard-hash-1")
    again = _store(
        conn,
        shard_hash="shard-hash-1",
        quantization="ternary",
        from_skeleton=False,
    )
    _quiet(again, shard_hash="shard-hash-1")
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_case_different_hash_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, shard_hash="SHARD-HASH-0", quantization="int8")
    _quiet(created, shard_hash="SHARD-HASH-0")
    again = _store(conn, shard_hash="SHARD-HASH-0", file_bytes=0)
    _quiet(again, shard_hash="SHARD-HASH-0")
    assert _rows(conn) == [CASE, PAIR]
    _stays_off(_dump(conn))


def test_a_returned_hash_is_the_row() -> None:
    original = live.check_static_inspection
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["shard_hash"] = "shard-hash-1"
        return result

    live.check_static_inspection = marked
    try:
        seen = _store(conn, quantization="fp16", architecture_fingerprint="inspect-secret")
        _quiet(seen, shard_hash="shard-hash-1")
    finally:
        live.check_static_inspection = original
    assert _rows(conn) == [OTHER]
    _stays_off(_dump(conn))


def test_a_subclass_fingerprint_stays_off_the_row() -> None:
    conn = _private()
    created = _store(
        conn,
        architecture_fingerprint=_PrintName("inspect-subclass-print"),
    )
    _quiet(created)
    again = _store(conn, architecture_fingerprint=_PrintName("inspect-secret"))
    _quiet(again)
    assert _rows(conn) == [PAIR]
    _stays_off(_dump(conn))


def test_a_subclass_quantization_stays_off_the_row() -> None:
    conn = _private()
    created = _store(conn, quantization=_QuantName("fp32"))
    _quiet(created)
    again = _store(conn, quantization=_QuantName("1-bit"))
    _quiet(again)
    assert _rows(conn) == [PAIR]
    _stays_off(_dump(conn))


def test_a_subclass_count_stays_off_the_row() -> None:
    conn = _private()
    created = _store(conn, parameter_count=_Count(4), file_bytes=_Count(128))
    _quiet(created)
    again = _store(conn, parameter_count=_Count(0), file_bytes=_Count(0))
    _quiet(again)
    assert _rows(conn) == [PAIR]
    _stays_off(_dump(conn))


def test_a_leaked_count_stays_off_the_row() -> None:
    original = live.check_static_inspection
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "inspect-secret"
        result["note"] = "inspect-unstored"
        result["parameter_count"] = False
        result["file_bytes"] = False
        result["quantization"] = False
        result["architecture_fingerprint"] = False
        result["from_skeleton"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_static_inspection = leaked
    try:
        created = _store(conn, quantization="mixed")
        other = _store(
            conn,
            shard_hash="shard-hash-1",
            architecture_fingerprint="inspect-secret",
        )
    finally:
        live.check_static_inspection = original
    assert created["kind"] == "static_inspection"
    assert created["shard_hash"] == "shard-hash-0"
    assert created["from_weights"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["shard_hash"] == "shard-hash-1"
    assert other["stored"] is False
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "static_inspection" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_static_inspection SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_static_inspection")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_count_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_static_inspection(  # type: ignore[call-arg]
            conn,
            shard_hash="shard-hash-0",
            parameter_count=4,
            file_bytes=128,
            quantization="fp32",
            architecture_fingerprint="arch-fp-0",
            body="inspect-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_static_inspection(conn, "shard-hash-0")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_static_inspection(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
