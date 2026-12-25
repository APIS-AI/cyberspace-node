"""A capability-badge claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_capability_badge as badge_check  # noqa: E402
import sprawl_live_capability_badge as live  # noqa: E402


COLUMNS = [
    "kind",
    "glyph",
    "worn",
    "grants",
    "balance",
    "calls_solana",
    "readable",
]

BEE = "\U0001f41d"
CROWN = "\U0001f451"
SHIELD = "\U0001f6e1"
STAR = "\u2b50"
FE0F = "\ufe0f"

ROW = (
    "capability_badge",
    "glyph-mark",
    1,
    0,
    0,
    0,
    1,
)
MARKED = (
    "capability_badge",
    "glyph-mark" + FE0F,
    1,
    0,
    0,
    0,
    1,
)
SPARK = (
    "capability_badge",
    "glyph-spark",
    1,
    0,
    0,
    0,
    1,
)
STORED = [ROW, MARKED, SPARK]


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "glyph": "glyph-mark",
        "leased": True,
        "installed": True,
        "wearer_pays": False,
        "grants_capability": False,
        "is_item": False,
        "is_balance": False,
        "coupon": False,
        "ad_bid": False,
        "ends_lease_on_uninstall": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "calls_solana": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-capability-badge-")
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
    return live.store_capability_badge(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, glyph, worn, grants, balance, calls_solana, readable
            FROM live_capability_badge
            ORDER BY glyph
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except badge_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], glyph: str = "glyph-mark") -> None:
    assert result == {
        "kind": "capability_badge",
        "readable": True,
        "stored": False,
        "worn": True,
        "grants": False,
        "balance": False,
        "calls_solana": False,
        "glyph": glyph,
    }
    assert "wearer_pays" not in result
    assert "grants_capability" not in result
    assert "is_item" not in result
    assert "is_balance" not in result
    assert "coupon" not in result
    assert "ad_bid" not in result
    assert "ends_lease_on_uninstall" not in result
    assert "leased" not in result
    assert "installed" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "session_id" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "badge-glyph-unstored" not in rendered
    assert "badge-flag-secret" not in rendered
    assert BEE not in rendered
    assert CROWN not in rendered
    assert SHIELD not in rendered
    assert STAR not in rendered


def _stays_off(dumped: str) -> None:
    assert "badge-glyph-unstored" not in dumped
    assert "badge-flag-secret" not in dumped
    assert BEE not in dumped
    assert CROWN not in dumped
    assert SHIELD not in dumped
    assert STAR not in dumped
    assert "wearer_pays" not in dumped
    assert "grants_capability" not in dumped
    assert "is_item" not in dumped
    assert "is_balance" not in dumped
    assert "coupon" not in dumped
    assert "ad_bid" not in dumped
    assert "ends_lease_on_uninstall" not in dumped
    assert "leased" not in dumped
    assert "installed" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "session_id" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_glyph", glyph="")
    _refuses(conn, "bad_glyph", glyph=FE0F)
    _refuses(conn, "bad_glyph", glyph=None)
    _refuses(conn, "bad_glyph", glyph=1)
    _refuses(conn, "bad_glyph", glyph=b"glyph-mark")
    _refuses(conn, "reserved", glyph=BEE)
    _refuses(conn, "reserved", glyph=BEE + FE0F)
    _refuses(conn, "reserved", glyph=CROWN)
    _refuses(conn, "reserved", glyph=CROWN + FE0F)
    _refuses(conn, "held_back", glyph=SHIELD)
    _refuses(conn, "held_back", glyph=SHIELD + FE0F)
    _refuses(conn, "held_back", glyph=STAR)
    _refuses(conn, "held_back", glyph=STAR + FE0F)
    _refuses(conn, "no_lease", leased=False)
    _refuses(conn, "not_installed", installed=False)
    _refuses(conn, "dishonest_claim", leased=1)
    _refuses(conn, "dishonest_claim", leased="badge-flag-secret")
    _refuses(conn, "dishonest_claim", installed=None)
    _refuses(conn, "dishonest_claim", installed=0)
    _refuses(conn, "dishonest_claim", wearer_pays=1)
    _refuses(conn, "dishonest_claim", wearer_pays="badge-glyph-unstored")
    _refuses(conn, "dishonest_claim", grants_capability="no")
    _refuses(conn, "dishonest_claim", is_item=None)
    _refuses(conn, "dishonest_claim", is_balance="yes")
    _refuses(conn, "dishonest_claim", coupon=1)
    _refuses(conn, "dishonest_claim", ad_bid=None)
    _refuses(conn, "dishonest_claim", ends_lease_on_uninstall="no")
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance="yes")
    _refuses(conn, "dishonest_claim", routes_sol=None)
    _refuses(conn, "dishonest_claim", calls_solana=1)
    _refuses(conn, "uninstall_keeps_lease", ends_lease_on_uninstall=True)
    _refuses(conn, "wearer_pays", wearer_pays=True)
    _refuses(conn, "not_a_grant", grants_capability=True)
    _refuses(conn, "not_an_item", is_item=True)
    _refuses(conn, "not_a_balance", is_balance=True)
    _refuses(conn, "coupon", coupon=True)
    _refuses(conn, "ad_bid", ad_bid=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "calls_solana", calls_solana=True)
    _refuses(conn, "reserved", glyph=BEE, leased=False, installed=False)
    _refuses(conn, "held_back", glyph=SHIELD, leased=1)
    _refuses(conn, "no_lease", leased=False, installed=False, wearer_pays=True)
    _refuses(conn, "not_installed", installed=False, wearer_pays=True)
    _refuses(
        conn,
        "uninstall_keeps_lease",
        ends_lease_on_uninstall=True,
        wearer_pays=True,
    )
    _refuses(conn, "wearer_pays", wearer_pays=True, holds_sol=True)
    _refuses(conn, "not_a_grant", grants_capability=True, is_item=True)
    _refuses(conn, "not_an_item", is_item=True, coupon=True)
    _refuses(conn, "not_a_balance", is_balance=True, ad_bid=True)
    _refuses(conn, "coupon", coupon=True, calls_solana=True)
    _refuses(conn, "ad_bid", ad_bid=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "routes_sol", routes_sol=True, calls_solana=True)


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_capability_badge"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_capability_badge)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "key" not in lowered
        assert "version" not in lowered
        assert "sandbox" not in lowered
        assert "session" not in lowered
        assert "path" not in lowered
        assert "dir" not in lowered
        assert "coupon" not in lowered
        assert "wearer" not in lowered
        assert "lease" not in lowered
        assert "item" not in lowered
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        wearer_pays=False,
        grants_capability=False,
        is_item=False,
        is_balance=False,
        coupon=False,
        ad_bid=False,
        ends_lease_on_uninstall=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
        calls_solana=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    marked = _store(conn, glyph="glyph-mark" + FE0F)
    _quiet(marked, "glyph-mark" + FE0F)
    spark = _store(conn, glyph="glyph-spark")
    _quiet(spark, "glyph-spark")
    spark_again = _store(
        conn,
        glyph="glyph-spark",
        wearer_pays=False,
        holds_sol=False,
        calls_solana=False,
    )
    _quiet(spark_again, "glyph-spark")
    _refuse_all(conn)
    assert _rows(conn) == STORED
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_capability_badge" in dumped
    assert "capability_badge" in dumped
    assert "glyph-mark" in dumped
    assert "glyph-spark" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_glyph", glyph="")
    _refuses(conn, "reserved", glyph=BEE)
    _refuses(conn, "held_back", glyph=SHIELD + FE0F)
    _refuses(conn, "no_lease", leased=False)
    _refuses(conn, "not_installed", installed=False)
    _refuses(conn, "uninstall_keeps_lease", ends_lease_on_uninstall=True)
    _refuses(conn, "wearer_pays", wearer_pays=True)
    _refuses(conn, "not_a_grant", grants_capability=True)
    _refuses(conn, "not_an_item", is_item=True)
    _refuses(conn, "not_a_balance", is_balance=True)
    _refuses(conn, "coupon", coupon=True)
    _refuses(conn, "ad_bid", ad_bid=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "calls_solana", calls_solana=True)
    _refuses(conn, "dishonest_claim", leased="badge-flag-secret")
    _refuses(conn, "dishonest_claim", wearer_pays="badge-glyph-unstored")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_capability_badge"
    ).fetchone()[0]
    assert count == 0
    assert "badge-glyph-unstored" not in before
    assert "badge-flag-secret" not in before
    assert BEE not in before
    assert SHIELD not in before


def test_a_result_that_is_not_a_badge_writes_nothing() -> None:
    original = live.check_capability_badge
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "badge"
        return result

    live.check_capability_badge = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_capability_badge = original
    assert created["kind"] == "badge"
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_capability_badge
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_capability_badge = missing
    try:
        created = _store(conn)
    finally:
        live.check_capability_badge = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_capability_badge
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_capability_badge = noisy
    try:
        created = _store(conn)
    finally:
        live.check_capability_badge = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_capability_badge
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_capability_badge = missing
    try:
        created = _store(conn)
    finally:
        live.check_capability_badge = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_capability_badge
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_capability_badge = noisy
    try:
        created = _store(conn)
    finally:
        live.check_capability_badge = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_capability_badge
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_capability_badge = missing
    try:
        created = _store(conn)
    finally:
        live.check_capability_badge = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_capability_badge
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_capability_badge = noisy
    try:
        created = _store(conn)
    finally:
        live.check_capability_badge = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_capability_badge

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_capability_badge = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_capability_badge = original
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


def test_a_missing_glyph_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["glyph"]

    _swap(conn, missing)


def test_an_empty_glyph_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["glyph"] = ""

    _swap(conn, empty)


def test_a_glyph_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("glyph-mark",)):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["glyph"] = value

        _swap(conn, noisy)


def test_a_missing_glyph_before_a_false_worn_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["glyph"]
        result["worn"] = False

    _swap(conn, missing)


def test_a_missing_worn_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["worn"]

    _swap(conn, missing)


def test_a_false_worn_bit_is_history_rewrite() -> None:
    conn = _private()

    def unworn(result: dict[str, object]) -> None:
        result["worn"] = False

    _swap(conn, unworn)


def test_a_worn_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["worn"] = value

        _swap(conn, noisy)


def test_a_missing_grants_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["grants"]

    _swap(conn, missing)


def test_a_true_grants_bit_is_history_rewrite() -> None:
    conn = _private()

    def granted(result: dict[str, object]) -> None:
        result["grants"] = True

    _swap(conn, granted)


def test_a_grants_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["grants"] = value

        _swap(conn, noisy)


def test_a_missing_balance_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["balance"]

    _swap(conn, missing)


def test_a_true_balance_bit_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["balance"] = True

    _swap(conn, funded)


def test_a_balance_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["balance"] = value

        _swap(conn, noisy)


def test_a_missing_calls_solana_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["calls_solana"]

    _swap(conn, missing)


def test_a_true_calls_solana_bit_is_history_rewrite() -> None:
    conn = _private()

    def calling(result: dict[str, object]) -> None:
        result["calls_solana"] = True

    _swap(conn, calling)


def test_a_calls_solana_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["calls_solana"] = value

        _swap(conn, noisy)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "wearer_pays",
        "grants_capability",
        "is_item",
        "is_balance",
        "coupon",
        "ad_bid",
        "ends_lease_on_uninstall",
        "leased",
        "installed",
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
        result["wearer_pays"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_capability_badge (
            kind, glyph, worn, grants, balance, calls_solana, readable
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, ROW)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        wearer_pays=False,
        grants_capability=False,
        is_item=False,
        is_balance=False,
        coupon=False,
        ad_bid=False,
        ends_lease_on_uninstall=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
        calls_solana=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    assert "badge-glyph-unstored" not in before
    assert "badge-flag-secret" not in before


def test_a_different_worn_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "capability_badge",
        "glyph-mark",
        0,
        0,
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


def test_a_different_grants_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "capability_badge",
        "glyph-mark",
        1,
        1,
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


def test_a_different_balance_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "capability_badge",
        "glyph-mark",
        1,
        0,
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


def test_a_different_calls_solana_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "capability_badge",
        "glyph-mark",
        1,
        0,
        0,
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


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "capability_badge",
        "glyph-mark",
        1,
        0,
        0,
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


def test_a_trailing_variation_selector_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    marked = _store(conn, glyph="glyph-mark" + FE0F)
    _quiet(marked, "glyph-mark" + FE0F)
    again = _store(conn, glyph="glyph-mark" + FE0F, calls_solana=False)
    _quiet(again, "glyph-mark" + FE0F)
    assert _rows(conn) == [ROW, MARKED]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_glyph_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    spark = _store(conn, glyph="glyph-spark")
    _quiet(spark, "glyph-spark")
    again = _store(conn, glyph="glyph-spark", wearer_pays=False)
    _quiet(again, "glyph-spark")
    assert _rows(conn) == [ROW, SPARK]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_whitespace_glyph_is_a_row() -> None:
    conn = _private()
    created = _store(conn, glyph=" ")
    _quiet(created, " ")
    again = _store(conn, glyph=" ", holds_sol=False, calls_solana=False)
    _quiet(again, " ")
    assert _rows(conn) == [
        (
            "capability_badge",
            " ",
            1,
            0,
            0,
            0,
            1,
        )
    ]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_glyph_is_the_row() -> None:
    original = live.check_capability_badge
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["glyph"] = "glyph-spark"
        return result

    live.check_capability_badge = marked
    try:
        seen = _store(conn)
        _quiet(seen, "glyph-spark")
    finally:
        live.check_capability_badge = original
    assert _rows(conn) == [SPARK]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_capability_badge
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "badge-flag-secret"
        result["note"] = "badge-glyph-unstored"
        result["wearer_pays"] = False
        result["grants_capability"] = False
        result["is_item"] = False
        result["is_balance"] = False
        result["coupon"] = False
        result["ad_bid"] = False
        result["ends_lease_on_uninstall"] = False
        result["leased"] = False
        result["installed"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_capability_badge = leaked
    try:
        created = _store(conn)
        other = _store(conn, glyph="glyph-spark")
    finally:
        live.check_capability_badge = original
    assert created["kind"] == "capability_badge"
    assert created["glyph"] == "glyph-mark"
    assert created["worn"] is True
    assert created["grants"] is False
    assert created["balance"] is False
    assert created["calls_solana"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["glyph"] == "glyph-spark"
    assert other["worn"] is True
    assert other["stored"] is False
    assert _rows(conn) == [ROW, SPARK]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "capability_badge" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_capability_badge SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_capability_badge")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_a_body_is_not_a_parameter() -> None:
    conn = _private()
    try:
        live.store_capability_badge(  # type: ignore[call-arg]
            conn,
            glyph="glyph-mark",
            leased=True,
            installed=True,
            body="badge-glyph-unstored",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_glyph_is_type_error() -> None:
    conn = _private()
    try:
        live.store_capability_badge(  # type: ignore[call-arg]
            conn,
            leased=True,
            installed=True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("glyph")
    assert _tables(conn) == []


def test_a_missing_lease_is_type_error() -> None:
    conn = _private()
    try:
        live.store_capability_badge(  # type: ignore[call-arg]
            conn,
            glyph="glyph-mark",
            installed=True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("leased")
    assert _tables(conn) == []


def test_a_missing_install_is_type_error() -> None:
    conn = _private()
    try:
        live.store_capability_badge(  # type: ignore[call-arg]
            conn,
            glyph="glyph-mark",
            leased=True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("installed")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_capability_badge(  # type: ignore[misc]
            conn,
            "glyph-mark",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_capability_badge(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
