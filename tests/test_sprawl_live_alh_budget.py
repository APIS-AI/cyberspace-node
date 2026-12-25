"""An ALH budget is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_alh_budget as budget_check  # noqa: E402
import sprawl_live_alh_budget as live  # noqa: E402


class _BundleName(str):
    pass


class _BackendName(str):
    pass


class _Count(int):
    pass


COLUMNS = [
    "kind",
    "bundle_id",
    "governor_grants",
    "premium_baseline",
    "readable",
]

PAIR = (
    "alh_budget",
    "bundle-1",
    1,
    0,
    1,
)
BLANK = (
    "alh_budget",
    " ",
    1,
    0,
    1,
)
LEAD = (
    "alh_budget",
    " bundle-1",
    1,
    0,
    1,
)
OTHER = (
    "alh_budget",
    "bundle-2",
    1,
    0,
    1,
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "bundle_id": "bundle-1",
        "backend": "cpu",
        "tick_rate": "1",
        "time_slice": 1,
        "memory_budget": 1,
        "concurrency": 1,
        "requested": True,
        "granted_by_governor": True,
        "claims_hardware": False,
        "premium_required": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-alh-budget-")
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
    return live.store_alh_budget(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, bundle_id, governor_grants, premium_baseline, readable
            FROM live_alh_budget
            ORDER BY bundle_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except budget_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], bundle_id: str = "bundle-1") -> None:
    assert result == {
        "kind": "alh_budget",
        "readable": True,
        "stored": False,
        "governor_grants": True,
        "premium_baseline": False,
        "bundle_id": bundle_id,
    }
    assert type(result["governor_grants"]) is bool
    assert type(result["premium_baseline"]) is bool
    assert "requested" not in result
    assert "granted_by_governor" not in result
    assert "claims_hardware" not in result
    assert "premium_required" not in result
    assert "backend" not in result
    assert "tick_rate" not in result
    assert "time_slice" not in result
    assert "memory_budget" not in result
    assert "concurrency" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "budget-secret" not in rendered
    assert "budget-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "budget-secret" not in dumped
    assert "budget-unstored" not in dumped
    assert "requested" not in dumped
    assert "granted_by_governor" not in dumped
    assert "claims_hardware" not in dumped
    assert "premium_required" not in dumped
    assert "backend" not in dumped
    assert "tick_rate" not in dumped
    assert "time_slice" not in dumped
    assert "memory_budget" not in dumped
    assert "concurrency" not in dumped
    assert "not_requested" not in dumped
    assert "bundle_grants" not in dumped
    assert "bad_budget" not in dumped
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
    _refuses(conn, "bad_budget", bundle_id="")
    _refuses(conn, "bad_budget", bundle_id=None)
    _refuses(conn, "bad_budget", bundle_id=1)
    _refuses(conn, "bad_budget", bundle_id=True)
    _refuses(conn, "bad_budget", bundle_id=False)
    _refuses(conn, "bad_budget", bundle_id=b"bundle-1")
    _refuses(conn, "bad_budget", bundle_id=_BundleName(""))
    _refuses(conn, "bad_budget", backend="")
    _refuses(conn, "bad_budget", backend=None)
    _refuses(conn, "bad_budget", backend=1)
    _refuses(conn, "bad_budget", backend=True)
    _refuses(conn, "bad_budget", backend=b"cpu")
    _refuses(conn, "bad_budget", tick_rate="")
    _refuses(conn, "bad_budget", tick_rate=None)
    _refuses(conn, "bad_budget", tick_rate=1)
    _refuses(conn, "bad_budget", tick_rate=b"1")
    _refuses(conn, "bad_budget", time_slice=0)
    _refuses(conn, "bad_budget", time_slice=-1)
    _refuses(conn, "bad_budget", time_slice=True)
    _refuses(conn, "bad_budget", time_slice=False)
    _refuses(conn, "bad_budget", time_slice=None)
    _refuses(conn, "bad_budget", time_slice=1.5)
    _refuses(conn, "bad_budget", time_slice=_Count(1))
    _refuses(conn, "bad_budget", memory_budget=0)
    _refuses(conn, "bad_budget", memory_budget=True)
    _refuses(conn, "bad_budget", memory_budget="1")
    _refuses(conn, "bad_budget", concurrency=0)
    _refuses(conn, "bad_budget", concurrency=False)
    _refuses(conn, "bad_budget", concurrency=_Count(2))
    _refuses(conn, "not_requested", requested=False)
    _refuses(conn, "bundle_grants", granted_by_governor=False)
    _refuses(conn, "claims_hardware", claims_hardware=True)
    _refuses(conn, "premium_baseline", premium_required=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", requested=1)
    _refuses(conn, "dishonest_claim", requested=None)
    _refuses(conn, "dishonest_claim", requested="budget-secret")
    _refuses(conn, "dishonest_claim", granted_by_governor=0)
    _refuses(conn, "dishonest_claim", granted_by_governor="yes")
    _refuses(conn, "dishonest_claim", claims_hardware=1)
    _refuses(conn, "dishonest_claim", claims_hardware="budget-unstored")
    _refuses(conn, "dishonest_claim", premium_required=0)
    _refuses(conn, "dishonest_claim", premium_required="no")
    _refuses(conn, "dishonest_claim", holds_sol=0)
    _refuses(conn, "dishonest_claim", writes_balance="no")
    _refuses(conn, "dishonest_claim", routes_sol="budget-secret")
    _refuses(conn, "not_requested", requested=False, holds_sol=True)
    _refuses(conn, "bundle_grants", granted_by_governor=False, claims_hardware=True)
    _refuses(conn, "claims_hardware", claims_hardware=True, premium_required=True)
    _refuses(conn, "premium_baseline", premium_required=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "history_rewrite", bundle_id=_BundleName("bundle-1"))


def test_a_claim_records_the_budget_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_alh_budget"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_alh_budget)")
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
        assert "backend" not in lowered
        assert "tick" not in lowered
        assert "slice" not in lowered
        assert "memory" not in lowered
        assert "hardware" not in lowered
        assert "request" not in lowered
        assert "concurrency" not in lowered
    assert _rows(conn) == [PAIR]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        requested=True,
        granted_by_governor=True,
        claims_hardware=False,
        premium_required=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_alh_budget(
        conn,
        bundle_id="bundle-1",
        backend="cpu",
        tick_rate="1",
        time_slice=1,
        memory_budget=1,
        concurrency=1,
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_requested_budget_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, requested=True)
    _quiet(again)
    assert "requested" not in again
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_the_governor_granting_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, granted_by_governor=True)
    _quiet(again)
    assert "granted_by_governor" not in again
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_false_hardware_claim_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, claims_hardware=False)
    _quiet(again)
    assert "claims_hardware" not in again
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_false_premium_requirement_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, premium_required=False)
    _quiet(again)
    assert "premium_required" not in again
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_different_backend_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, backend="gpu")
    _quiet(again)
    assert "backend" not in again
    assert "gpu" not in _dump(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_different_tick_rate_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, tick_rate="2")
    _quiet(again)
    assert "tick_rate" not in again
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_different_time_slice_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, time_slice=2)
    _quiet(again)
    assert "time_slice" not in again
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_different_memory_budget_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, memory_budget=8)
    _quiet(again)
    assert "memory_budget" not in again
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_different_concurrency_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, concurrency=3)
    _quiet(again)
    assert "concurrency" not in again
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
        requested=True,
        granted_by_governor=True,
        claims_hardware=False,
        premium_required=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_a_backend_subclass_is_not_the_row() -> None:
    conn = _private()
    created = _store(conn, backend=_BackendName("budget-secret"))
    _quiet(created)
    again = _store(conn, tick_rate=_BackendName("budget-unstored"))
    _quiet(again)
    assert _rows(conn) == [PAIR]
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
    again = _store(conn, backend="gpu", holds_sol=False)
    _quiet(again)
    assert "gpu" not in _dump(conn)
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
    original = live.check_alh_budget
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_alh_budget = other
    try:
        created = _store(conn)
    finally:
        live.check_alh_budget = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_alh_budget_writes_nothing() -> None:
    original = live.check_alh_budget
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "alh_fallback"
        return result

    live.check_alh_budget = other
    try:
        created = _store(conn)
    finally:
        live.check_alh_budget = original
    assert created["kind"] == "alh_fallback"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_alh_budget
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_alh_budget = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_budget = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_alh_budget
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_alh_budget = noisy
    try:
        created = _store(conn)
    finally:
        live.check_alh_budget = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_alh_budget
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_alh_budget = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_budget = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_alh_budget
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_alh_budget = noisy
    try:
        created = _store(conn)
    finally:
        live.check_alh_budget = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_alh_budget

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_alh_budget = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_alh_budget = original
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


def test_a_missing_governor_grant_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["governor_grants"]

    _swap(conn, missing)


def test_a_governor_grant_bit_that_is_not_true_is_history_rewrite() -> None:
    conn = _private()

    def quiet(result: dict[str, object]) -> None:
        result["governor_grants"] = False

    _swap(conn, quiet)


def test_a_governor_grant_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["governor_grants"] = 1

    _swap(conn, noisy)


def test_a_missing_premium_baseline_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["premium_baseline"]

    _swap(conn, missing)


def test_a_premium_baseline_bit_that_is_true_is_history_rewrite() -> None:
    conn = _private()

    def premium(result: dict[str, object]) -> None:
        result["premium_baseline"] = True

    _swap(conn, premium)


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
        "requested",
        "granted_by_governor",
        "claims_hardware",
        "premium_required",
        "backend",
        "tick_rate",
        "time_slice",
        "memory_budget",
        "concurrency",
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
        result["time_slice"] = 0

    _swap(conn, noisy)


def test_a_missing_backend_still_records_the_row() -> None:
    original = live.check_alh_budget
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("backend", None)
        return result

    live.check_alh_budget = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_budget = original
    assert "backend" not in created
    assert created["kind"] == "alh_budget"
    assert created["bundle_id"] == "bundle-1"
    assert created["governor_grants"] is True
    assert created["premium_baseline"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    assert "backend" not in _dump(conn)


def test_a_missing_request_still_records_the_row() -> None:
    original = live.check_alh_budget
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("requested", None)
        return result

    live.check_alh_budget = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_budget = original
    assert "requested" not in created
    assert created["governor_grants"] is True
    assert created["premium_baseline"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    assert "requested" not in _dump(conn)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_alh_budget (
            kind, bundle_id, governor_grants, premium_baseline, readable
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
    omitted = live.store_alh_budget(
        conn,
        bundle_id="bundle-1",
        backend="cpu",
        tick_rate="1",
        time_slice=1,
        memory_budget=1,
        concurrency=1,
    )
    _quiet(omitted)
    explicit = _store(
        conn,
        backend="gpu",
        tick_rate="2",
        time_slice=4,
        memory_budget=8,
        concurrency=3,
        holds_sol=False,
    )
    _quiet(explicit)
    assert "gpu" not in _dump(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "alh_budget",
        "bundle-1",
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


def test_a_planted_governor_grant_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "alh_budget",
        "bundle-1",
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
        "alh_budget",
        "bundle-1",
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
    created = _store(conn, bundle_id="bundle-2", backend="gpu")
    _quiet(created, bundle_id="bundle-2")
    again = _store(
        conn,
        bundle_id="bundle-2",
        tick_rate="9",
        time_slice=9,
        memory_budget=9,
        concurrency=9,
        holds_sol=False,
    )
    _quiet(again, bundle_id="bundle-2")
    assert "gpu" not in _dump(conn)
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_returned_bundle_is_the_row() -> None:
    original = live.check_alh_budget
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["bundle_id"] = "bundle-2"
        return result

    live.check_alh_budget = marked
    try:
        seen = _store(conn)
        _quiet(seen, bundle_id="bundle-2")
    finally:
        live.check_alh_budget = original
    assert _rows(conn) == [OTHER]
    _stays_off(_dump(conn))


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_alh_budget
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "budget-secret"
        result["note"] = "budget-unstored"
        result["requested"] = False
        result["granted_by_governor"] = False
        result["claims_hardware"] = False
        result["premium_required"] = False
        result["backend"] = False
        result["tick_rate"] = False
        result["time_slice"] = False
        result["memory_budget"] = False
        result["concurrency"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_alh_budget = leaked
    try:
        created = _store(conn)
        other = _store(conn, bundle_id="bundle-2")
    finally:
        live.check_alh_budget = original
    assert created["kind"] == "alh_budget"
    assert created["bundle_id"] == "bundle-1"
    assert created["governor_grants"] is True
    assert created["premium_baseline"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["bundle_id"] == "bundle-2"
    assert other["stored"] is False
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "alh_budget" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_alh_budget SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_alh_budget")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_note_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_alh_budget(  # type: ignore[call-arg]
            conn,
            bundle_id="bundle-1",
            backend="cpu",
            tick_rate="1",
            time_slice=1,
            memory_budget=1,
            concurrency=1,
            body="budget-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_alh_budget(conn, "bundle-1", "cpu", "1", 1, 1, 1)  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_alh_budget(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
