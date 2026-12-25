"""A skeleton forbidden field is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_skeleton_forbidden as live  # noqa: E402
import sprawl_skeleton_forbidden as forbidden_check  # noqa: E402


class _ShardName(str):
    pass


class _FieldName(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "shard_id",
    "field",
    "ignored",
    "authoritative",
    "readable",
]

FIELDS = (
    "GPU_Cost",
    "INFERENCE_MS_ESTIMATE",
    "PARAM_COUNT",
    "Render_Cost_Tier",
    "Vram_Estimate",
    "frame_budget",
    "inference_ms_estimate",
    "model_weight",
    "param_count",
    "performance_hint",
    "render_cost_tier",
    "vram_estimate",
)


def _row(shard_id: str, field: str) -> tuple[object, ...]:
    return (
        "skeleton_forbidden",
        shard_id,
        field,
        1,
        0,
        1,
    )


PAIR = _row("shard-1", "param_count")
BLANK = _row(" ", "param_count")
LEAD = _row(" shard-1", "param_count")
OTHER = _row("shard-2", "param_count")
UPPER = _row("shard-1", "PARAM_COUNT")
MARKER = _row("shard-1", "GPU_Cost")
VRAM = _row("shard-1", "vram_estimate")


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "shard_id": "shard-1",
        "field": "param_count",
        "present": True,
        "ignored": True,
        "used_for_budget": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-skeleton-forbidden-")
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
    return live.store_skeleton_forbidden(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, shard_id, field, ignored, authoritative, readable
            FROM live_skeleton_forbidden
            ORDER BY shard_id, field
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except forbidden_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    shard_id: str = "shard-1",
    field: str = "param_count",
) -> None:
    assert result == {
        "kind": "skeleton_forbidden",
        "readable": True,
        "stored": False,
        "ignored": True,
        "authoritative": False,
        "field": field,
        "shard_id": shard_id,
    }
    assert type(result["shard_id"]) is str
    assert type(result["field"]) is str
    assert type(result["ignored"]) is bool
    assert type(result["authoritative"]) is bool
    assert "present" not in result
    assert "used_for_budget" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "skeleton-secret" not in rendered
    assert "skeleton-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "skeleton-secret" not in dumped
    assert "skeleton-unstored" not in dumped
    assert "present" not in dumped
    assert "used_for_budget" not in dumped
    assert "not_a_cost_field" not in dumped
    assert "trusted_cost" not in dumped
    assert "bad_field" not in dumped
    assert "bad_shard" not in dumped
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
    _refuses(conn, "bad_shard", shard_id="")
    _refuses(conn, "bad_shard", shard_id=None)
    _refuses(conn, "bad_shard", shard_id=1)
    _refuses(conn, "bad_shard", shard_id=True)
    _refuses(conn, "bad_shard", shard_id=False)
    _refuses(conn, "bad_shard", shard_id=b"shard-1")
    _refuses(conn, "bad_shard", shard_id=_ShardName(""))
    _refuses(conn, "bad_shard", shard_id=_ShardName("shard-1"))
    _refuses(conn, "bad_field", field="")
    _refuses(conn, "bad_field", field=None)
    _refuses(conn, "bad_field", field=1)
    _refuses(conn, "bad_field", field=True)
    _refuses(conn, "bad_field", field=False)
    _refuses(conn, "bad_field", field=b"param_count")
    _refuses(conn, "bad_field", field=_FieldName(""))
    _refuses(conn, "bad_field", field=_FieldName("param_count"))
    _refuses(conn, "not_a_cost_field", field="intended_quality_tier")
    _refuses(conn, "not_a_cost_field", field=" ")
    _refuses(conn, "not_a_cost_field", field=" param_count")
    _refuses(conn, "not_a_cost_field", field="param_count ")
    _refuses(conn, "trusted_cost", ignored=False)
    _refuses(conn, "used_for_budget", used_for_budget=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "bad_shard", shard_id="", field="")
    _refuses(conn, "bad_field", field="", ignored=False)
    _refuses(
        conn,
        "not_a_cost_field",
        field="intended_quality_tier",
        ignored=False,
    )
    _refuses(conn, "trusted_cost", ignored=False, used_for_budget=True)
    _refuses(conn, "used_for_budget", used_for_budget=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "dishonest_claim", present=1)
    _refuses(conn, "dishonest_claim", present=None)
    _refuses(conn, "dishonest_claim", present="skeleton-secret")
    _refuses(conn, "dishonest_claim", ignored=0)
    _refuses(conn, "dishonest_claim", ignored="no")
    _refuses(conn, "dishonest_claim", used_for_budget=1)
    _refuses(conn, "dishonest_claim", used_for_budget="skeleton-unstored")
    _refuses(conn, "dishonest_claim", holds_sol=0)
    _refuses(conn, "dishonest_claim", holds_sol="no")
    _refuses(conn, "dishonest_claim", writes_balance="skeleton-unstored")
    _refuses(conn, "dishonest_claim", routes_sol="skeleton-secret")
    _refuses(conn, "dishonest_claim", present=1, ignored=False)
    _refuses(conn, "bad_shard", shard_id="", holds_sol=True)
    _refuses(conn, "trusted_cost", ignored=False, holds_sol=True)
    _refuses(
        conn,
        "dishonest_claim",
        used_for_budget="skeleton-secret",
        ignored=False,
    )


def test_a_field_records_the_shard_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_skeleton_forbidden"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_skeleton_forbidden)")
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
        present=True,
        ignored=True,
        used_for_budget=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    hidden = _store(conn, present=False)
    _quiet(hidden)
    omitted = live.store_skeleton_forbidden(
        conn,
        shard_id="shard-1",
        field="param_count",
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_present_bit_does_not_change_the_row() -> None:
    conn = _private()
    created = _store(conn, present=True)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, present=False, used_for_budget=False)
    _quiet(again)
    shown = _store(conn, present=True, ignored=True)
    _quiet(shown)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_false_budget_bit_does_not_change_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        present=False,
        used_for_budget=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_each_forbidden_name_is_its_own_row() -> None:
    conn = _private()
    for field in FIELDS:
        created = _store(conn, field=field)
        _quiet(created, field=field)
        again = _store(conn, field=field, present=False, used_for_budget=False)
        _quiet(again, field=field)
    assert _rows(conn) == [_row("shard-1", field) for field in FIELDS]
    _stays_off(_dump(conn))


def test_the_shards_are_different_rows() -> None:
    conn = _private()
    pair = _store(conn)
    _quiet(pair)
    blank = _store(conn, shard_id=" ")
    _quiet(blank, shard_id=" ")
    lead = _store(conn, shard_id=" shard-1")
    _quiet(lead, shard_id=" shard-1")
    other = _store(conn, shard_id="shard-2")
    _quiet(other, shard_id="shard-2")
    again = _store(conn, present=False, holds_sol=False)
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
    original = live.check_skeleton_forbidden
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_skeleton_forbidden = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_forbidden = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_skeleton_forbidden_writes_nothing() -> None:
    original = live.check_skeleton_forbidden
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "shard_cost_origin"
        return result

    live.check_skeleton_forbidden = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_forbidden = original
    assert created["kind"] == "shard_cost_origin"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_skeleton_forbidden
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_skeleton_forbidden = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_forbidden = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_skeleton_forbidden
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_skeleton_forbidden = noisy
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_forbidden = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_skeleton_forbidden
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_skeleton_forbidden = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_forbidden = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_skeleton_forbidden
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_skeleton_forbidden = noisy
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_forbidden = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_skeleton_forbidden

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_skeleton_forbidden = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_skeleton_forbidden = original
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
        result["kind"] = _KindName("skeleton_forbidden")

    _swap(conn, marked)


def test_a_missing_shard_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["shard_id"]

    _swap(conn, missing)


def test_an_empty_shard_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["shard_id"] = ""

    _swap(conn, empty)


def test_a_shard_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["shard_id"] = 1

    _swap(conn, marked)


def test_a_returned_shard_subclass_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["shard_id"] = _ShardName("shard-1")

    _swap(conn, marked)


def test_a_missing_field_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["field"]

    _swap(conn, missing)


def test_an_empty_field_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["field"] = ""

    _swap(conn, empty)


def test_a_field_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["field"] = 1

    _swap(conn, marked)


def test_a_returned_field_subclass_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["field"] = _FieldName("param_count")

    _swap(conn, marked)


def test_a_missing_ignored_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["ignored"]

    _swap(conn, missing)


def test_a_false_ignored_bit_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["ignored"] = False

    _swap(conn, marked)


def test_an_ignored_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["ignored"] = 1

    _swap(conn, noisy)


def test_a_missing_authoritative_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["authoritative"]

    _swap(conn, missing)


def test_a_true_authoritative_bit_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["authoritative"] = True

    _swap(conn, marked)


def test_an_authoritative_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["authoritative"] = 0

    _swap(conn, noisy)


def test_a_true_balance_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["balance"] = True

    _swap(conn, funded)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "present",
        "used_for_budget",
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
        result["present"] = 0

    _swap(conn, noisy)


def test_a_missing_present_bit_still_records_the_row() -> None:
    original = live.check_skeleton_forbidden
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("present", None)
        return result

    live.check_skeleton_forbidden = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_forbidden = original
    assert "present" not in created
    assert created["kind"] == "skeleton_forbidden"
    assert created["shard_id"] == "shard-1"
    assert created["field"] == "param_count"
    assert created["ignored"] is True
    assert created["authoritative"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    assert "present" not in _dump(conn)


def test_a_missing_budget_use_still_records_the_row() -> None:
    original = live.check_skeleton_forbidden
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("used_for_budget", None)
        return result

    live.check_skeleton_forbidden = missing
    try:
        created = _store(conn, shard_id="shard-2", used_for_budget=False)
    finally:
        live.check_skeleton_forbidden = original
    assert "used_for_budget" not in created
    assert created["shard_id"] == "shard-2"
    assert created["field"] == "param_count"
    assert created["ignored"] is True
    assert created["authoritative"] is False
    assert created["stored"] is False
    assert _rows(conn) == [OTHER]
    assert "used_for_budget" not in _dump(conn)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_skeleton_forbidden (
            kind, shard_id, field, ignored, authoritative, readable
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_field_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PAIR)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    omitted = live.store_skeleton_forbidden(
        conn,
        shard_id="shard-1",
        field="param_count",
    )
    _quiet(omitted)
    explicit = _store(
        conn,
        present=False,
        ignored=True,
        used_for_budget=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_a_planted_ignored_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "skeleton_forbidden",
        "shard-1",
        "param_count",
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


def test_a_planted_authoritative_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "skeleton_forbidden",
        "shard-1",
        "param_count",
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
        "skeleton_forbidden",
        "shard-1",
        "param_count",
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


def test_a_whitespace_shard_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, shard_id=" ")
    _quiet(created, shard_id=" ")
    again = _store(conn, shard_id=" ", holds_sol=False)
    _quiet(again, shard_id=" ")
    assert _rows(conn) == [BLANK, PAIR]
    _stays_off(_dump(conn))


def test_a_spaced_shard_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, shard_id=" shard-1")
    _quiet(created, shard_id=" shard-1")
    again = _store(conn, shard_id=" shard-1", routes_sol=False)
    _quiet(again, shard_id=" shard-1")
    assert _rows(conn) == [LEAD, PAIR]
    _stays_off(_dump(conn))


def test_a_different_shard_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, shard_id="shard-2", present=False)
    _quiet(created, shard_id="shard-2")
    again = _store(
        conn,
        shard_id="shard-2",
        present=True,
        routes_sol=False,
    )
    _quiet(again, shard_id="shard-2")
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_case_different_field_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, field="PARAM_COUNT")
    _quiet(created, field="PARAM_COUNT")
    again = _store(conn, field="PARAM_COUNT", present=False)
    _quiet(again, field="PARAM_COUNT")
    assert _rows(conn) == [UPPER, PAIR]
    _stays_off(_dump(conn))


def test_a_marker_field_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, field="GPU_Cost", used_for_budget=False)
    _quiet(created, field="GPU_Cost")
    again = _store(conn, field="GPU_Cost", present=False)
    _quiet(again, field="GPU_Cost")
    assert _rows(conn) == [MARKER, PAIR]
    _stays_off(_dump(conn))


def test_a_different_field_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, field="vram_estimate", present=False)
    _quiet(created, field="vram_estimate")
    again = _store(
        conn,
        field="vram_estimate",
        present=True,
        routes_sol=False,
    )
    _quiet(again, field="vram_estimate")
    assert _rows(conn) == [PAIR, VRAM]
    _stays_off(_dump(conn))


def test_a_returned_shard_is_the_row() -> None:
    original = live.check_skeleton_forbidden
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["shard_id"] = "shard-2"
        return result

    live.check_skeleton_forbidden = marked
    try:
        seen = _store(conn)
        _quiet(seen, shard_id="shard-2")
    finally:
        live.check_skeleton_forbidden = original
    assert _rows(conn) == [OTHER]
    _stays_off(_dump(conn))


def test_a_returned_field_is_the_row() -> None:
    original = live.check_skeleton_forbidden
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["field"] = "vram_estimate"
        return result

    live.check_skeleton_forbidden = marked
    try:
        seen = _store(conn)
        _quiet(seen, field="vram_estimate")
    finally:
        live.check_skeleton_forbidden = original
    assert _rows(conn) == [VRAM]
    _stays_off(_dump(conn))


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_skeleton_forbidden
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "skeleton-secret"
        result["note"] = "skeleton-unstored"
        result["present"] = False
        result["used_for_budget"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_skeleton_forbidden = leaked
    try:
        created = _store(conn)
        other = _store(conn, shard_id="shard-2")
    finally:
        live.check_skeleton_forbidden = original
    assert created["kind"] == "skeleton_forbidden"
    assert created["shard_id"] == "shard-1"
    assert created["field"] == "param_count"
    assert created["ignored"] is True
    assert created["authoritative"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["shard_id"] == "shard-2"
    assert other["field"] == "param_count"
    assert other["stored"] is False
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "skeleton_forbidden" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_skeleton_forbidden SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_skeleton_forbidden")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_note_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_skeleton_forbidden(  # type: ignore[call-arg]
            conn,
            shard_id="shard-1",
            field="param_count",
            body="skeleton-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_skeleton_forbidden(  # type: ignore[misc]
            conn,
            "shard-1",
            "param_count",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_skeleton_forbidden(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
