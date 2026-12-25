"""A skeleton intent is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_skeleton_intent as live  # noqa: E402
import sprawl_skeleton_intent as intent_check  # noqa: E402


class _ShardName(str):
    pass


class _KindName(str):
    pass


class _TierName(str):
    pass


class _NoteName(str):
    pass


COLUMNS = [
    "kind",
    "shard_id",
    "informational",
    "allocates",
    "readable",
]

PAIR = (
    "skeleton_intent",
    "shard-1",
    1,
    0,
    1,
)
BLANK = (
    "skeleton_intent",
    " ",
    1,
    0,
    1,
)
LEAD = (
    "skeleton_intent",
    " shard-1",
    1,
    0,
    1,
)
OTHER = (
    "skeleton_intent",
    "shard-2",
    1,
    0,
    1,
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "shard_id": "shard-1",
        "intended_quality_tier": "",
        "creator_notes": "",
        "parsed_for_budget": False,
        "allocates_resources": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-skeleton-intent-")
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
    return live.store_skeleton_intent(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, shard_id, informational, allocates, readable
            FROM live_skeleton_intent
            ORDER BY shard_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except intent_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], shard_id: str = "shard-1") -> None:
    assert result == {
        "kind": "skeleton_intent",
        "readable": True,
        "stored": False,
        "informational": True,
        "allocates": False,
        "shard_id": shard_id,
    }
    assert type(result["shard_id"]) is str
    assert type(result["informational"]) is bool
    assert type(result["allocates"]) is bool
    assert "intended_quality_tier" not in result
    assert "creator_notes" not in result
    assert "parsed_for_budget" not in result
    assert "allocates_resources" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "intent-secret" not in rendered
    assert "intent-unstored" not in rendered
    assert "intent-subclass-note" not in rendered


def _stays_off(dumped: str) -> None:
    assert "intent-secret" not in dumped
    assert "intent-unstored" not in dumped
    assert "intent-subclass-note" not in dumped
    assert "intended_quality_tier" not in dumped
    assert "creator_notes" not in dumped
    assert "parsed_for_budget" not in dumped
    assert "allocates_resources" not in dumped
    assert "experimental" not in dumped
    assert "production" not in dumped
    assert "cinematic" not in dumped
    assert "bad_tier" not in dumped
    assert "bad_notes" not in dumped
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
    _refuses(conn, "bad_tier", intended_quality_tier="draft")
    _refuses(conn, "bad_tier", intended_quality_tier="Experimental")
    _refuses(conn, "bad_tier", intended_quality_tier=" ")
    _refuses(conn, "bad_tier", intended_quality_tier="cinematic ")
    _refuses(conn, "bad_tier", intended_quality_tier=None)
    _refuses(conn, "bad_tier", intended_quality_tier=1)
    _refuses(conn, "bad_tier", intended_quality_tier=["production"])
    _refuses(conn, "bad_notes", creator_notes=None)
    _refuses(conn, "bad_notes", creator_notes=1)
    _refuses(conn, "bad_notes", creator_notes=["note"])
    _refuses(conn, "bad_notes", creator_notes=b"intent-secret")
    _refuses(conn, "parsed_for_budget", parsed_for_budget=True)
    _refuses(conn, "allocates_resources", allocates_resources=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(
        conn,
        "parsed_for_budget",
        parsed_for_budget=True,
        allocates_resources=True,
    )
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "dishonest_claim", parsed_for_budget=1)
    _refuses(conn, "dishonest_claim", parsed_for_budget=None)
    _refuses(conn, "dishonest_claim", parsed_for_budget="intent-secret")
    _refuses(conn, "dishonest_claim", allocates_resources=0)
    _refuses(conn, "dishonest_claim", allocates_resources="intent-unstored")
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", holds_sol="no")
    _refuses(conn, "dishonest_claim", writes_balance="yes")
    _refuses(conn, "dishonest_claim", routes_sol="intent-secret")
    _refuses(conn, "bad_shard", shard_id="", intended_quality_tier="draft")
    _refuses(conn, "bad_tier", intended_quality_tier="draft", creator_notes=None)
    _refuses(
        conn,
        "bad_notes",
        creator_notes=None,
        parsed_for_budget="intent-secret",
    )
    _refuses(
        conn,
        "dishonest_claim",
        parsed_for_budget="intent-unstored",
        allocates_resources=True,
    )
    _refuses(
        conn,
        "parsed_for_budget",
        parsed_for_budget=True,
        holds_sol=True,
    )


def test_an_intent_records_the_shard_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_skeleton_intent"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_skeleton_intent)")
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
        intended_quality_tier="",
        creator_notes="",
        parsed_for_budget=False,
        allocates_resources=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_skeleton_intent(conn, shard_id="shard-1")
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_tier_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn, intended_quality_tier="")
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    for tier in ("experimental", "production", "cinematic", ""):
        again = _store(conn, intended_quality_tier=tier)
        _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_notes_do_not_write_again() -> None:
    conn = _private()
    created = _store(conn, creator_notes="")
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    spaced = _store(conn, creator_notes=" ")
    _quiet(spaced)
    noted = _store(
        conn,
        creator_notes="intent-secret",
        intended_quality_tier="production",
    )
    _quiet(noted)
    other = _store(conn, creator_notes="intent-unstored")
    _quiet(other)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_false_flag_does_not_change_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        parsed_for_budget=False,
        allocates_resources=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_the_shards_are_different_rows() -> None:
    conn = _private()
    pair = _store(conn, intended_quality_tier="experimental")
    _quiet(pair)
    blank = _store(conn, shard_id=" ", creator_notes="intent-secret")
    _quiet(blank, shard_id=" ")
    lead = _store(conn, shard_id=" shard-1", intended_quality_tier="cinematic")
    _quiet(lead, shard_id=" shard-1")
    other = _store(conn, shard_id="shard-2", intended_quality_tier="production")
    _quiet(other, shard_id="shard-2")
    again = _store(conn, parsed_for_budget=False, holds_sol=False)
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
    original = live.check_skeleton_intent
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_skeleton_intent = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_intent = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_skeleton_intent_writes_nothing() -> None:
    original = live.check_skeleton_intent
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "skeleton_forbidden"
        return result

    live.check_skeleton_intent = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_intent = original
    assert created["kind"] == "skeleton_forbidden"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_skeleton_intent
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_skeleton_intent = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_intent = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_skeleton_intent
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_skeleton_intent = noisy
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_intent = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_skeleton_intent
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_skeleton_intent = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_intent = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_skeleton_intent
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_skeleton_intent = noisy
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_intent = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_skeleton_intent

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_skeleton_intent = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_skeleton_intent = original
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
        result["kind"] = _KindName("skeleton_intent")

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


def test_a_missing_informational_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["informational"]

    _swap(conn, missing)


def test_a_false_informational_bit_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["informational"] = False

    _swap(conn, marked)


def test_an_informational_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["informational"] = 1

    _swap(conn, noisy)


def test_a_missing_allocates_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["allocates"]

    _swap(conn, missing)


def test_a_true_allocates_bit_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["allocates"] = True

    _swap(conn, marked)


def test_an_allocates_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["allocates"] = 0

    _swap(conn, noisy)


def test_a_true_balance_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["balance"] = True

    _swap(conn, funded)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "intended_quality_tier",
        "creator_notes",
        "parsed_for_budget",
        "allocates_resources",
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
        result["parsed_for_budget"] = 0

    _swap(conn, noisy)


def test_a_quality_tier_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["intended_quality_tier"] = "production"

    _swap(conn, marked)


def test_notes_on_the_result_are_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["creator_notes"] = "intent-secret"

    _swap(conn, marked)


def test_a_missing_quality_tier_still_records_the_row() -> None:
    original = live.check_skeleton_intent
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("intended_quality_tier", None)
        return result

    live.check_skeleton_intent = missing
    try:
        created = _store(conn, intended_quality_tier="cinematic")
    finally:
        live.check_skeleton_intent = original
    assert "intended_quality_tier" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "cinematic" not in _dump(conn)


def test_missing_notes_still_record_the_row() -> None:
    original = live.check_skeleton_intent
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("creator_notes", None)
        return result

    live.check_skeleton_intent = missing
    try:
        created = _store(conn, shard_id="shard-2", creator_notes="intent-secret")
    finally:
        live.check_skeleton_intent = original
    assert "creator_notes" not in created
    _quiet(created, shard_id="shard-2")
    assert _rows(conn) == [OTHER]
    assert "intent-secret" not in _dump(conn)


def test_a_missing_parsed_budget_still_records_the_row() -> None:
    original = live.check_skeleton_intent
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("parsed_for_budget", None)
        return result

    live.check_skeleton_intent = missing
    try:
        created = _store(conn, parsed_for_budget=False)
    finally:
        live.check_skeleton_intent = original
    assert "parsed_for_budget" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "parsed_for_budget" not in _dump(conn)


def test_a_missing_allocation_still_records_the_row() -> None:
    original = live.check_skeleton_intent
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("allocates_resources", None)
        return result

    live.check_skeleton_intent = missing
    try:
        created = _store(
            conn,
            shard_id="shard-2",
            allocates_resources=False,
            intended_quality_tier="experimental",
        )
    finally:
        live.check_skeleton_intent = original
    assert "allocates_resources" not in created
    _quiet(created, shard_id="shard-2")
    assert _rows(conn) == [OTHER]
    assert "experimental" not in _dump(conn)
    assert "allocates_resources" not in _dump(conn)


def test_a_false_tier_on_the_result_still_records_the_row() -> None:
    original = live.check_skeleton_intent
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["intended_quality_tier"] = False
        result["creator_notes"] = False
        return result

    live.check_skeleton_intent = marked
    try:
        created = _store(conn, intended_quality_tier="production")
    finally:
        live.check_skeleton_intent = original
    assert created["intended_quality_tier"] is False
    assert created["creator_notes"] is False
    assert created["shard_id"] == "shard-1"
    assert created["informational"] is True
    assert created["allocates"] is False
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    assert "production" not in dumped
    assert "intended_quality_tier" not in dumped
    assert "creator_notes" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_skeleton_intent (
            kind, shard_id, informational, allocates, readable
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_intent_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PAIR)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, intended_quality_tier="cinematic")
    _quiet(again)
    omitted = live.store_skeleton_intent(conn, shard_id="shard-1")
    _quiet(omitted)
    explicit = _store(
        conn,
        creator_notes="intent-secret",
        parsed_for_budget=False,
        routes_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_planted_informational_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "skeleton_intent",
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


def test_a_planted_allocates_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "skeleton_intent",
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
        "skeleton_intent",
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


def test_a_whitespace_shard_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, shard_id=" ", creator_notes="intent-secret")
    _quiet(created, shard_id=" ")
    again = _store(conn, shard_id=" ", holds_sol=False)
    _quiet(again, shard_id=" ")
    assert _rows(conn) == [BLANK, PAIR]
    _stays_off(_dump(conn))


def test_a_spaced_shard_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, shard_id=" shard-1", intended_quality_tier="experimental")
    _quiet(created, shard_id=" shard-1")
    again = _store(conn, shard_id=" shard-1", routes_sol=False)
    _quiet(again, shard_id=" shard-1")
    assert _rows(conn) == [LEAD, PAIR]
    _stays_off(_dump(conn))


def test_a_different_shard_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(
        conn,
        shard_id="shard-2",
        intended_quality_tier="cinematic",
        creator_notes="intent-unstored",
    )
    _quiet(created, shard_id="shard-2")
    again = _store(
        conn,
        shard_id="shard-2",
        intended_quality_tier="production",
        allocates_resources=False,
    )
    _quiet(again, shard_id="shard-2")
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_returned_shard_is_the_row() -> None:
    original = live.check_skeleton_intent
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["shard_id"] = "shard-2"
        return result

    live.check_skeleton_intent = marked
    try:
        seen = _store(conn, intended_quality_tier="experimental")
        _quiet(seen, shard_id="shard-2")
    finally:
        live.check_skeleton_intent = original
    assert _rows(conn) == [OTHER]
    _stays_off(_dump(conn))


def test_a_subclass_tier_stays_off_the_row() -> None:
    conn = _private()
    created = _store(conn, intended_quality_tier=_TierName("production"))
    _quiet(created)
    again = _store(conn, intended_quality_tier=_TierName("cinematic"))
    _quiet(again)
    assert _rows(conn) == [PAIR]
    _stays_off(_dump(conn))


def test_subclass_notes_stay_off_the_row() -> None:
    conn = _private()
    created = _store(conn, creator_notes=_NoteName("intent-subclass-note"))
    _quiet(created)
    again = _store(conn, creator_notes=_NoteName("intent-secret"))
    _quiet(again)
    assert _rows(conn) == [PAIR]
    _stays_off(_dump(conn))


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_skeleton_intent
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "intent-secret"
        result["note"] = "intent-unstored"
        result["intended_quality_tier"] = False
        result["creator_notes"] = False
        result["parsed_for_budget"] = False
        result["allocates_resources"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_skeleton_intent = leaked
    try:
        created = _store(conn, intended_quality_tier="cinematic")
        other = _store(conn, shard_id="shard-2", creator_notes="intent-secret")
    finally:
        live.check_skeleton_intent = original
    assert created["kind"] == "skeleton_intent"
    assert created["shard_id"] == "shard-1"
    assert created["informational"] is True
    assert created["allocates"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["shard_id"] == "shard-2"
    assert other["stored"] is False
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "skeleton_intent" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_skeleton_intent SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_skeleton_intent")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_note_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_skeleton_intent(  # type: ignore[call-arg]
            conn,
            shard_id="shard-1",
            body="intent-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_skeleton_intent(conn, "shard-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_skeleton_intent(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
