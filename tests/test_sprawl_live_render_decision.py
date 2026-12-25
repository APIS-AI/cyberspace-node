"""A render decision is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_render_decision as live  # noqa: E402
import sprawl_render_decision as decision_check  # noqa: E402


class _ShardName(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "shard_id",
    "live",
    "ghost_floor",
    "readable",
]

PAIR = (
    "render_decision",
    "shard-1",
    1,
    1,
    1,
)
BLANK = (
    "render_decision",
    " ",
    1,
    1,
    1,
)
LEAD = (
    "render_decision",
    " shard-1",
    1,
    1,
    1,
)
OTHER = (
    "render_decision",
    "shard-2",
    0,
    1,
    1,
)
CASE = (
    "render_decision",
    "SHARD-1",
    1,
    1,
    1,
)
GHOST = (
    "render_decision",
    "shard-1",
    0,
    1,
    1,
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "shard_id": "shard-1",
        "fits_policy": True,
        "user_override": False,
        "live": True,
        "ghost": False,
        "ghost_available": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _ghost(**overrides: object) -> dict[str, object]:
    fields = _input(
        fits_policy=False,
        user_override=False,
        live=False,
        ghost=True,
    )
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-render-decision-")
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
    return live.store_render_decision(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, shard_id, live, ghost_floor, readable
            FROM live_render_decision
            ORDER BY shard_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except decision_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    shard_id: str = "shard-1",
    live_bit: bool = True,
) -> None:
    assert result == {
        "kind": "render_decision",
        "readable": True,
        "stored": False,
        "ghost_floor": True,
        "live": live_bit,
        "shard_id": shard_id,
    }
    assert type(result["shard_id"]) is str
    assert type(result["live"]) is bool
    assert type(result["ghost_floor"]) is bool
    assert "fits_policy" not in result
    assert "user_override" not in result
    assert "ghost" not in result
    assert "ghost_available" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "decision-secret" not in rendered
    assert "decision-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "decision-secret" not in dumped
    assert "decision-unstored" not in dumped
    assert "fits_policy" not in dumped
    assert "user_override" not in dumped
    assert "ghost_available" not in dumped
    assert "bad_shard" not in dumped
    assert "no_floor" not in dumped
    assert "both_modes" not in dumped
    assert "no_mode" not in dumped
    assert "must_render" not in dumped
    assert "over_budget" not in dumped
    assert "render_anyway" not in dumped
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
    _refuses(conn, "no_floor", ghost_available=False)
    _refuses(
        conn,
        "no_floor",
        fits_policy=False,
        user_override=False,
        live=False,
        ghost=True,
        ghost_available=False,
    )
    _refuses(conn, "both_modes", live=True, ghost=True)
    _refuses(
        conn,
        "both_modes",
        fits_policy=False,
        user_override=False,
        live=True,
        ghost=True,
    )
    _refuses(
        conn,
        "both_modes",
        fits_policy=False,
        user_override=True,
        live=True,
        ghost=True,
    )
    _refuses(conn, "no_mode", live=False, ghost=False)
    _refuses(
        conn,
        "no_mode",
        fits_policy=False,
        user_override=False,
        live=False,
        ghost=False,
    )
    _refuses(
        conn,
        "no_mode",
        fits_policy=False,
        user_override=True,
        live=False,
        ghost=False,
    )
    _refuses(conn, "must_render", fits_policy=True, live=False, ghost=True)
    _refuses(
        conn,
        "over_budget",
        fits_policy=False,
        user_override=False,
        live=True,
        ghost=False,
    )
    _refuses(
        conn,
        "render_anyway",
        fits_policy=False,
        user_override=True,
        live=False,
        ghost=True,
    )
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "no_floor", ghost_available=False, holds_sol=True)
    _refuses(conn, "both_modes", live=True, ghost=True, routes_sol=True)
    _refuses(
        conn,
        "over_budget",
        fits_policy=False,
        live=True,
        ghost=False,
        holds_sol=True,
    )
    _refuses(conn, "dishonest_claim", fits_policy=1)
    _refuses(conn, "dishonest_claim", fits_policy=None)
    _refuses(conn, "dishonest_claim", fits_policy="decision-secret")
    _refuses(conn, "dishonest_claim", user_override="yes")
    _refuses(conn, "dishonest_claim", user_override="decision-unstored")
    _refuses(conn, "dishonest_claim", live=1)
    _refuses(conn, "dishonest_claim", ghost=0)
    _refuses(conn, "dishonest_claim", ghost_available=None)
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", writes_balance="yes")
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "dishonest_claim", routes_sol="decision-secret")
    _refuses(conn, "bad_shard", shard_id="", fits_policy=False, live=False, ghost=True)
    _refuses(conn, "dishonest_claim", fits_policy="decision-secret", live=True, ghost=True)
    _refuses(conn, "both_modes", live=True, ghost=True, user_override=True)


def test_a_decision_records_the_shard_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_render_decision"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_render_decision)")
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
        assert "host" not in lowered.replace("ghost_floor", "")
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
        fits_policy=True,
        user_override=False,
        live=True,
        ghost=False,
        ghost_available=True,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_render_decision(
        conn,
        shard_id="shard-1",
        fits_policy=True,
        live=True,
        ghost=False,
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_user_override_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        fits_policy=False,
        user_override=True,
        live=True,
        ghost=False,
    )
    _quiet(again)
    kept = _store(conn, fits_policy=True, user_override=True, live=True, ghost=False)
    _quiet(kept)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_false_ghost_bit_does_not_change_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        ghost=False,
        user_override=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_a_ghost_for_the_same_shard_is_history_rewrite() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(
        conn,
        "history_rewrite",
        fits_policy=False,
        user_override=False,
        live=False,
        ghost=True,
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_a_live_bit_for_a_ghost_shard_is_history_rewrite() -> None:
    conn = _private()
    created = _store(conn, **_ghost())
    _quiet(created, live_bit=False)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [GHOST]


def test_a_ghost_repeat_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn, **_ghost())
    _quiet(created, live_bit=False)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, **_ghost())
    _quiet(again, live_bit=False)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [GHOST]
    _stays_off(before)


def test_the_shards_are_different_rows() -> None:
    conn = _private()
    pair = _store(conn)
    _quiet(pair)
    blank = _store(conn, shard_id=" ")
    _quiet(blank, shard_id=" ")
    lead = _store(conn, shard_id=" shard-1", user_override=True)
    _quiet(lead, shard_id=" shard-1")
    other = _store(conn, **_ghost(shard_id="shard-2"))
    _quiet(other, shard_id="shard-2", live_bit=False)
    marked = _store(conn, shard_id="SHARD-1")
    _quiet(marked, shard_id="SHARD-1")
    again = _store(conn, ghost=False, holds_sol=False)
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
    original = live.check_render_decision
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_render_decision = other
    try:
        created = _store(conn)
    finally:
        live.check_render_decision = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_render_decision_writes_nothing() -> None:
    original = live.check_render_decision
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "benchmark_cache"
        return result

    live.check_render_decision = other
    try:
        created = _store(conn)
    finally:
        live.check_render_decision = original
    assert created["kind"] == "benchmark_cache"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_render_decision
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_render_decision = missing
    try:
        created = _store(conn)
    finally:
        live.check_render_decision = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_render_decision
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_render_decision = noisy
    try:
        created = _store(conn)
    finally:
        live.check_render_decision = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_render_decision
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_render_decision = missing
    try:
        created = _store(conn)
    finally:
        live.check_render_decision = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_render_decision
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_render_decision = noisy
    try:
        created = _store(conn)
    finally:
        live.check_render_decision = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_render_decision

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_render_decision = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_render_decision = original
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
        result["kind"] = _KindName("render_decision")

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


def test_a_string_subclass_shard_is_history_rewrite() -> None:
    conn = _private()
    _refuses(conn, "history_rewrite", shard_id=_ShardName("shard-1"))
    assert _tables(conn) == []


def test_a_missing_live_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["live"]

    _swap(conn, missing)


def test_a_live_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["live"] = 1

    _swap(conn, noisy)


def test_a_missing_ghost_floor_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["ghost_floor"]

    _swap(conn, missing)


def test_a_false_ghost_floor_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["ghost_floor"] = False

    _swap(conn, marked)


def test_a_ghost_floor_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["ghost_floor"] = 1

    _swap(conn, noisy)


def test_a_true_balance_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["balance"] = True

    _swap(conn, funded)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "fits_policy",
        "user_override",
        "ghost",
        "ghost_available",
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
        result["fits_policy"] = 0

    _swap(conn, noisy)


def test_a_fit_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["fits_policy"] = True

    _swap(conn, marked)


def test_a_user_override_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["user_override"] = True

    _swap(conn, marked)


def test_a_ghost_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["ghost"] = True

    _swap(conn, marked)


def test_a_ghost_available_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["ghost_available"] = True

    _swap(conn, marked)


def test_a_missing_fit_still_records_the_row() -> None:
    original = live.check_render_decision
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("fits_policy", None)
        return result

    live.check_render_decision = missing
    try:
        created = _store(conn, fits_policy=True)
    finally:
        live.check_render_decision = original
    assert "fits_policy" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "fits_policy" not in _dump(conn)


def test_a_missing_user_override_still_records_the_row() -> None:
    original = live.check_render_decision
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("user_override", None)
        return result

    live.check_render_decision = missing
    try:
        created = _store(
            conn,
            fits_policy=False,
            user_override=True,
            live=True,
            ghost=False,
        )
    finally:
        live.check_render_decision = original
    assert "user_override" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "user_override" not in _dump(conn)


def test_a_missing_ghost_bit_still_records_the_row() -> None:
    original = live.check_render_decision
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("ghost", None)
        return result

    live.check_render_decision = missing
    try:
        created = _store(conn, **_ghost(shard_id="shard-2"))
    finally:
        live.check_render_decision = original
    assert "ghost" not in created
    _quiet(created, shard_id="shard-2", live_bit=False)
    assert _rows(conn) == [OTHER]
    assert "ghost_available" not in _dump(conn)


def test_a_missing_ghost_available_bit_still_records_the_row() -> None:
    original = live.check_render_decision
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("ghost_available", None)
        return result

    live.check_render_decision = missing
    try:
        created = _store(conn, ghost_available=True)
    finally:
        live.check_render_decision = original
    assert "ghost_available" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "ghost_available" not in _dump(conn)


def test_a_false_closed_flag_still_records_the_row() -> None:
    original = live.check_render_decision
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["fits_policy"] = False
        result["user_override"] = False
        result["ghost"] = False
        result["ghost_available"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_render_decision = marked
    try:
        created = _store(
            conn,
            fits_policy=False,
            user_override=True,
            live=True,
            ghost=False,
        )
    finally:
        live.check_render_decision = original
    assert created["fits_policy"] is False
    assert created["user_override"] is False
    assert created["ghost"] is False
    assert created["ghost_available"] is False
    assert created["shard_id"] == "shard-1"
    assert created["live"] is True
    assert created["ghost_floor"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    assert "fits_policy" not in dumped
    assert "user_override" not in dumped
    assert "ghost_available" not in dumped
    assert "decision-secret" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_render_decision (
            kind, shard_id, live, ghost_floor, readable
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_decision_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PAIR)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, user_override=True, fits_policy=False, live=True, ghost=False)
    _quiet(again)
    omitted = live.store_render_decision(
        conn,
        shard_id="shard-1",
        fits_policy=True,
        live=True,
        ghost=False,
    )
    _quiet(omitted)
    explicit = _store(conn, ghost=False, holds_sol=False, routes_sol=False)
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_planted_live_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _plant(conn, GHOST)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [GHOST]


def test_a_planted_ghost_floor_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "render_decision",
        "shard-1",
        1,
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
        "render_decision",
        "shard-1",
        1,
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
    created = _store(conn, shard_id=" shard-1", user_override=True)
    _quiet(created, shard_id=" shard-1")
    again = _store(conn, shard_id=" shard-1", routes_sol=False)
    _quiet(again, shard_id=" shard-1")
    assert _rows(conn) == [LEAD, PAIR]
    _stays_off(_dump(conn))


def test_a_different_shard_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, **_ghost(shard_id="shard-2"))
    _quiet(created, shard_id="shard-2", live_bit=False)
    again = _store(conn, **_ghost(shard_id="shard-2"))
    _quiet(again, shard_id="shard-2", live_bit=False)
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_case_different_shard_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, shard_id="SHARD-1")
    _quiet(created, shard_id="SHARD-1")
    again = _store(conn, shard_id="SHARD-1", ghost=False)
    _quiet(again, shard_id="SHARD-1")
    assert _rows(conn) == [CASE, PAIR]
    _stays_off(_dump(conn))


def test_a_returned_shard_is_the_row() -> None:
    original = live.check_render_decision
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["shard_id"] = "shard-2"
        result["live"] = False
        return result

    live.check_render_decision = marked
    try:
        seen = _store(conn, user_override=True, fits_policy=False)
        _quiet(seen, shard_id="shard-2", live_bit=False)
    finally:
        live.check_render_decision = original
    assert _rows(conn) == [OTHER]
    _stays_off(_dump(conn))


def test_a_returned_live_bit_is_the_row() -> None:
    original = live.check_render_decision
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["live"] = False
        return result

    live.check_render_decision = marked
    try:
        seen = _store(conn)
        _quiet(seen, live_bit=False)
    finally:
        live.check_render_decision = original
    assert _rows(conn) == [GHOST]


def test_a_leaked_input_stays_off_the_row() -> None:
    original = live.check_render_decision
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "decision-secret"
        result["note"] = "decision-unstored"
        result["fits_policy"] = False
        result["user_override"] = False
        result["ghost"] = False
        result["ghost_available"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_render_decision = leaked
    try:
        created = _store(conn)
        other = _store(conn, **_ghost(shard_id="shard-2"))
    finally:
        live.check_render_decision = original
    assert created["kind"] == "render_decision"
    assert created["shard_id"] == "shard-1"
    assert created["live"] is True
    assert created["ghost_floor"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["shard_id"] == "shard-2"
    assert other["live"] is False
    assert other["stored"] is False
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "render_decision" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_render_decision SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_render_decision")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_fit_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_render_decision(  # type: ignore[call-arg]
            conn,
            shard_id="shard-1",
            fits_policy=True,
            live=True,
            ghost=False,
            body="decision-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_render_decision(conn, "shard-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_render_decision(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
