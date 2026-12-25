"""An ALH portability claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_alh_portability as portability_check  # noqa: E402
import sprawl_live_alh_portability as live  # noqa: E402


class _BundleName(str):
    pass


class _BackendName(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "bundle_id",
    "backend",
    "backend_neutral",
    "premium_baseline",
    "readable",
]

BACKENDS = (
    "cpu",
    "cuda",
    "metal",
    "other",
    "webgpu",
)

PAIR = (
    "alh_portability",
    "bundle-1",
    "cpu",
    1,
    0,
    1,
)
BLANK = (
    "alh_portability",
    " ",
    "cpu",
    1,
    0,
    1,
)
LEAD = (
    "alh_portability",
    " bundle-1",
    "cpu",
    1,
    0,
    1,
)
OTHER = (
    "alh_portability",
    "bundle-2",
    "cpu",
    1,
    0,
    1,
)
CUDA = (
    "alh_portability",
    "bundle-1",
    "cuda",
    1,
    0,
    1,
)
METAL = (
    "alh_portability",
    "bundle-1",
    "metal",
    1,
    0,
    1,
)
WEBGPU = (
    "alh_portability",
    "bundle-1",
    "webgpu",
    1,
    0,
    1,
)
OTHER_BACKEND = (
    "alh_portability",
    "bundle-1",
    "other",
    1,
    0,
    1,
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "bundle_id": "bundle-1",
        "backend": "cpu",
        "many_backends": True,
        "host_chooses": True,
        "reject_backend_keep_fallback": True,
        "cuda_is_protocol": False,
        "premium_required": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-alh-portability-")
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
    return live.store_alh_portability(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT
                kind, bundle_id, backend, backend_neutral,
                premium_baseline, readable
            FROM live_alh_portability
            ORDER BY bundle_id, backend
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except portability_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    bundle_id: str = "bundle-1",
    backend: str = "cpu",
) -> None:
    assert result == {
        "kind": "alh_portability",
        "readable": True,
        "stored": False,
        "backend_neutral": True,
        "premium_baseline": False,
        "backend": backend,
        "bundle_id": bundle_id,
    }
    assert type(result["bundle_id"]) is str
    assert type(result["backend"]) is str
    assert "many_backends" not in result
    assert "host_chooses" not in result
    assert "reject_backend_keep_fallback" not in result
    assert "cuda_is_protocol" not in result
    assert "premium_required" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "portability-secret" not in rendered
    assert "portability-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "portability-secret" not in dumped
    assert "portability-unstored" not in dumped
    assert "many_backends" not in dumped
    assert "host_chooses" not in dumped
    assert "reject_backend_keep_fallback" not in dumped
    assert "cuda_is_protocol" not in dumped
    assert "premium_required" not in dumped
    assert "one_backend" not in dumped
    assert "bundle_chooses" not in dumped
    assert "drops_fallback" not in dumped
    assert "cuda_native" not in dumped
    assert "bad_bundle" not in dumped
    assert "bad_backend" not in dumped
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
    _refuses(conn, "bad_bundle", bundle_id="")
    _refuses(conn, "bad_bundle", bundle_id=None)
    _refuses(conn, "bad_bundle", bundle_id=1)
    _refuses(conn, "bad_bundle", bundle_id=True)
    _refuses(conn, "bad_bundle", bundle_id=False)
    _refuses(conn, "bad_bundle", bundle_id=b"bundle-1")
    _refuses(conn, "bad_bundle", bundle_id=_BundleName(""))
    _refuses(conn, "bad_backend", backend="tpu")
    _refuses(conn, "bad_backend", backend="")
    _refuses(conn, "bad_backend", backend=None)
    _refuses(conn, "bad_backend", backend=1)
    _refuses(conn, "bad_backend", backend=True)
    _refuses(conn, "bad_backend", backend=False)
    _refuses(conn, "bad_backend", backend=b"cpu")
    _refuses(conn, "bad_backend", backend=_BackendName("tpu"))
    _refuses(conn, "bad_backend", backend="CPU")
    _refuses(conn, "bad_backend", backend=" cpu")
    _refuses(conn, "bad_backend", backend="cpu ")
    _refuses(conn, "bad_backend", backend=" ")
    _refuses(conn, "one_backend", many_backends=False)
    _refuses(conn, "bundle_chooses", host_chooses=False)
    _refuses(conn, "drops_fallback", reject_backend_keep_fallback=False)
    _refuses(conn, "cuda_native", backend="cuda", cuda_is_protocol=True)
    _refuses(conn, "premium_baseline", premium_required=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", many_backends=1)
    _refuses(conn, "dishonest_claim", many_backends=None)
    _refuses(conn, "dishonest_claim", many_backends="portability-secret")
    _refuses(conn, "dishonest_claim", host_chooses=0)
    _refuses(conn, "dishonest_claim", host_chooses="no")
    _refuses(conn, "dishonest_claim", cuda_is_protocol=1)
    _refuses(conn, "dishonest_claim", cuda_is_protocol="portability-unstored")
    _refuses(conn, "dishonest_claim", premium_required=1)
    _refuses(conn, "dishonest_claim", holds_sol=0)
    _refuses(conn, "dishonest_claim", holds_sol="no")
    _refuses(conn, "dishonest_claim", writes_balance="portability-unstored")
    _refuses(conn, "dishonest_claim", routes_sol="portability-secret")
    _refuses(conn, "one_backend", many_backends=False, holds_sol=True)
    _refuses(conn, "bad_bundle", bundle_id="", backend="tpu")
    _refuses(conn, "bad_backend", backend="tpu", premium_required=True)
    _refuses(conn, "cuda_native", backend="cpu", cuda_is_protocol=True)
    _refuses(
        conn,
        "premium_baseline",
        premium_required=True,
        holds_sol=True,
    )
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(
        conn,
        "dishonest_claim",
        many_backends="portability-secret",
        host_chooses=False,
    )
    _refuses(conn, "history_rewrite", bundle_id=_BundleName("bundle-1"))
    _refuses(conn, "history_rewrite", backend=_BackendName("cpu"))


def test_a_claim_records_the_portability_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_alh_portability"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_alh_portability)")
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
        many_backends=True,
        host_chooses=True,
        reject_backend_keep_fallback=True,
        cuda_is_protocol=False,
        premium_required=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_alh_portability(
        conn,
        bundle_id="bundle-1",
        backend="cpu",
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_cuda_claim_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn, backend="cuda", cuda_is_protocol=False)
    _quiet(created, backend="cuda")
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, backend="cuda")
    _quiet(again, backend="cuda")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [CUDA]
    _stays_off(before)


def test_a_false_flag_does_not_change_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        many_backends=True,
        host_chooses=True,
        reject_backend_keep_fallback=True,
        cuda_is_protocol=False,
        premium_required=False,
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_each_backend_is_its_own_row() -> None:
    conn = _private()
    for backend in BACKENDS:
        created = _store(conn, backend=backend)
        _quiet(created, backend=backend)
        again = _store(conn, backend=backend, cuda_is_protocol=False)
        _quiet(again, backend=backend)
    assert _rows(conn) == [PAIR, CUDA, METAL, OTHER_BACKEND, WEBGPU]
    _stays_off(_dump(conn))


def test_the_bundles_are_different_rows() -> None:
    conn = _private()
    pair = _store(conn)
    _quiet(pair)
    blank = _store(conn, bundle_id=" ")
    _quiet(blank, bundle_id=" ")
    lead = _store(conn, bundle_id=" bundle-1")
    _quiet(lead, bundle_id=" bundle-1")
    other = _store(conn, bundle_id="bundle-2")
    _quiet(other, bundle_id="bundle-2")
    again = _store(conn, premium_required=False, holds_sol=False)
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


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_alh_portability
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_alh_portability = other
    try:
        created = _store(conn)
    finally:
        live.check_alh_portability = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_alh_portability_writes_nothing() -> None:
    original = live.check_alh_portability
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "alh_privacy"
        return result

    live.check_alh_portability = other
    try:
        created = _store(conn)
    finally:
        live.check_alh_portability = original
    assert created["kind"] == "alh_privacy"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_alh_portability
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_alh_portability = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_portability = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_alh_portability
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_alh_portability = noisy
    try:
        created = _store(conn)
    finally:
        live.check_alh_portability = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_alh_portability
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_alh_portability = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_portability = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_alh_portability
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_alh_portability = noisy
    try:
        created = _store(conn)
    finally:
        live.check_alh_portability = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_alh_portability

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_alh_portability = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_alh_portability = original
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
        result["kind"] = _KindName("alh_portability")

    _swap(conn, marked)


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
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["bundle_id"] = 1

    _swap(conn, marked)


def test_a_missing_backend_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["backend"]

    _swap(conn, missing)


def test_a_backend_that_is_not_a_member_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["backend"] = "tpu"

    _swap(conn, marked)


def test_an_empty_backend_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["backend"] = ""

    _swap(conn, empty)


def test_a_backend_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["backend"] = 1

    _swap(conn, marked)


def test_a_missing_backend_neutral_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["backend_neutral"]

    _swap(conn, missing)


def test_a_false_backend_neutral_bit_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["backend_neutral"] = False

    _swap(conn, marked)


def test_a_backend_neutral_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["backend_neutral"] = 1

    _swap(conn, noisy)


def test_a_missing_premium_baseline_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["premium_baseline"]

    _swap(conn, missing)


def test_a_true_premium_baseline_bit_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["premium_baseline"] = True

    _swap(conn, marked)


def test_a_premium_baseline_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["premium_baseline"] = 0

    _swap(conn, noisy)


def test_a_true_balance_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["balance"] = True

    _swap(conn, funded)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "many_backends",
        "host_chooses",
        "reject_backend_keep_fallback",
        "cuda_is_protocol",
        "premium_required",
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
        result["many_backends"] = 0

    _swap(conn, noisy)


def test_a_missing_many_backends_bit_still_records_the_row() -> None:
    original = live.check_alh_portability
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("many_backends", None)
        return result

    live.check_alh_portability = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_portability = original
    assert "many_backends" not in created
    assert created["kind"] == "alh_portability"
    assert created["bundle_id"] == "bundle-1"
    assert created["backend"] == "cpu"
    assert created["backend_neutral"] is True
    assert created["premium_baseline"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    assert "many_backends" not in _dump(conn)


def test_a_missing_cuda_protocol_bit_still_records_the_row() -> None:
    original = live.check_alh_portability
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("cuda_is_protocol", None)
        return result

    live.check_alh_portability = missing
    try:
        created = _store(conn, backend="cuda", cuda_is_protocol=False)
    finally:
        live.check_alh_portability = original
    assert "cuda_is_protocol" not in created
    assert created["backend"] == "cuda"
    assert created["backend_neutral"] is True
    assert created["premium_baseline"] is False
    assert created["stored"] is False
    assert _rows(conn) == [CUDA]
    assert "cuda_is_protocol" not in _dump(conn)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_alh_portability (
            kind, bundle_id, backend, backend_neutral, premium_baseline, readable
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
    omitted = live.store_alh_portability(
        conn,
        bundle_id="bundle-1",
        backend="cpu",
    )
    _quiet(omitted)
    explicit = _store(
        conn,
        many_backends=True,
        cuda_is_protocol=False,
        premium_required=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_a_planted_backend_neutral_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "alh_portability",
        "bundle-1",
        "cpu",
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


def test_a_planted_premium_baseline_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "alh_portability",
        "bundle-1",
        "cpu",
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
        "alh_portability",
        "bundle-1",
        "cpu",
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
    created = _store(conn, bundle_id="bundle-2", premium_required=False)
    _quiet(created, bundle_id="bundle-2")
    again = _store(
        conn,
        bundle_id="bundle-2",
        many_backends=True,
        routes_sol=False,
    )
    _quiet(again, bundle_id="bundle-2")
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_different_backend_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, backend="cuda", cuda_is_protocol=False)
    _quiet(created, backend="cuda")
    again = _store(conn, backend="cuda", cuda_is_protocol=False)
    _quiet(again, backend="cuda")
    assert _rows(conn) == [PAIR, CUDA]
    _stays_off(_dump(conn))


def test_a_returned_bundle_is_the_row() -> None:
    original = live.check_alh_portability
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["bundle_id"] = "bundle-2"
        return result

    live.check_alh_portability = marked
    try:
        seen = _store(conn)
        _quiet(seen, bundle_id="bundle-2")
    finally:
        live.check_alh_portability = original
    assert _rows(conn) == [OTHER]
    _stays_off(_dump(conn))


def test_a_returned_backend_is_the_row() -> None:
    original = live.check_alh_portability
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["backend"] = "metal"
        return result

    live.check_alh_portability = marked
    try:
        seen = _store(conn)
        _quiet(seen, backend="metal")
    finally:
        live.check_alh_portability = original
    assert _rows(conn) == [METAL]
    _stays_off(_dump(conn))


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_alh_portability
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "portability-secret"
        result["note"] = "portability-unstored"
        result["many_backends"] = False
        result["host_chooses"] = False
        result["reject_backend_keep_fallback"] = False
        result["cuda_is_protocol"] = False
        result["premium_required"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_alh_portability = leaked
    try:
        created = _store(conn)
        other = _store(conn, bundle_id="bundle-2")
    finally:
        live.check_alh_portability = original
    assert created["kind"] == "alh_portability"
    assert created["bundle_id"] == "bundle-1"
    assert created["backend"] == "cpu"
    assert created["backend_neutral"] is True
    assert created["premium_baseline"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["bundle_id"] == "bundle-2"
    assert other["stored"] is False
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "alh_portability" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_alh_portability SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_alh_portability")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_note_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_alh_portability(  # type: ignore[call-arg]
            conn,
            bundle_id="bundle-1",
            backend="cpu",
            body="portability-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_alh_portability(conn, "bundle-1", "cpu")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_alh_portability(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
