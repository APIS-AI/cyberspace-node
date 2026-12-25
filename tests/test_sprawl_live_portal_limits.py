"""A portal limit is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_portal_limits as live  # noqa: E402
import sprawl_portal_limits as limits_check  # noqa: E402


class _PortalName(str):
    pass


class _CapacityName(str):
    pass


COLUMNS = [
    "kind",
    "portal_id",
    "effective_cooldown",
    "effective_capacity",
    "readable",
]

PAIR = (
    "portal_limits",
    "portal-1",
    "9",
    "single_file",
    1,
)
ZERO = (
    "portal_limits",
    "portal-1",
    "0",
    "unlimited",
    1,
)
FOUR = (
    "portal_limits",
    "portal-1",
    "4",
    "bounded_count",
    1,
)
BOUND = (
    "portal_limits",
    "portal-1",
    "9",
    "bounded_count",
    1,
)
OPEN = (
    "portal_limits",
    "portal-1",
    "9",
    "unlimited",
    1,
)
LARGE = (
    "portal_limits",
    "portal-1",
    str(2**80),
    "single_file",
    1,
)
BLANK = (
    "portal_limits",
    " ",
    "9",
    "single_file",
    1,
)
LEAD = (
    "portal_limits",
    " portal-1",
    "9",
    "single_file",
    1,
)
OTHER = (
    "portal_limits",
    "portal-2",
    "9",
    "single_file",
    1,
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "portal_id": "portal-1",
        "cooldown_a": 2,
        "cooldown_b": 9,
        "capacity_a": "unlimited",
        "capacity_b": "single_file",
        "effective_cooldown": 9,
        "effective_capacity": "single_file",
        "fee_on_sight": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-portal-limits-")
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
    return live.store_portal_limits(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, portal_id, effective_cooldown, effective_capacity,
                   readable
            FROM live_portal_limits
            ORDER BY portal_id, effective_cooldown, effective_capacity
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except limits_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    portal_id: str = "portal-1",
    effective_cooldown: int = 9,
    effective_capacity: str = "single_file",
) -> None:
    assert result == {
        "kind": "portal_limits",
        "readable": True,
        "stored": False,
        "balance": False,
        "portal_id": portal_id,
        "effective_cooldown": effective_cooldown,
        "effective_capacity": effective_capacity,
    }
    assert type(result["effective_cooldown"]) is int
    assert type(result["balance"]) is bool
    assert "cooldown_a" not in result
    assert "cooldown_b" not in result
    assert "capacity_a" not in result
    assert "capacity_b" not in result
    assert "fee_on_sight" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "limits-secret" not in rendered
    assert "limits-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "limits-secret" not in dumped
    assert "limits-unstored" not in dumped
    assert "cooldown_a" not in dumped
    assert "cooldown_b" not in dumped
    assert "capacity_a" not in dumped
    assert "capacity_b" not in dumped
    assert "fee_on_sight" not in dumped
    assert "shorter_cooldown" not in dumped
    assert "looser_capacity" not in dumped
    assert "bad_cooldown" not in dumped
    assert "bad_capacity" not in dumped
    assert "bad_portal" not in dumped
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
    _refuses(conn, "bad_portal", portal_id="")
    _refuses(conn, "bad_portal", portal_id=None)
    _refuses(conn, "bad_portal", portal_id=1)
    _refuses(conn, "bad_portal", portal_id=True)
    _refuses(conn, "bad_portal", portal_id=b"portal-1")
    _refuses(conn, "dishonest_claim", cooldown_a=True)
    _refuses(conn, "dishonest_claim", cooldown_b=False)
    _refuses(conn, "bad_cooldown", cooldown_a=-1)
    _refuses(conn, "bad_cooldown", cooldown_b=1.5)
    _refuses(conn, "bad_cooldown", cooldown_a=None)
    _refuses(conn, "bad_cooldown", cooldown_a="9")
    _refuses(conn, "bad_cooldown", cooldown_b=9.0)
    _refuses(conn, "bad_capacity", capacity_a="open")
    _refuses(conn, "bad_capacity", capacity_a="")
    _refuses(conn, "bad_capacity", capacity_a=None)
    _refuses(conn, "bad_capacity", capacity_a=1)
    _refuses(conn, "bad_capacity", capacity_b="Single_file")
    _refuses(conn, "bad_capacity", capacity_a="limits-secret")
    _refuses(conn, "shorter_cooldown", effective_cooldown=2)
    _refuses(conn, "shorter_cooldown", effective_cooldown=True)
    _refuses(conn, "shorter_cooldown", effective_cooldown=False)
    _refuses(conn, "shorter_cooldown", effective_cooldown=9.0)
    _refuses(conn, "shorter_cooldown", effective_cooldown=None)
    _refuses(conn, "shorter_cooldown", effective_cooldown="9")
    _refuses(conn, "shorter_cooldown", effective_cooldown=-1)
    _refuses(conn, "looser_capacity", effective_capacity="unlimited")
    _refuses(conn, "looser_capacity", effective_capacity="open")
    _refuses(conn, "looser_capacity", effective_capacity=None)
    _refuses(conn, "looser_capacity", effective_capacity=1)
    _refuses(conn, "looser_capacity", effective_capacity="")
    _refuses(conn, "fee_on_sight", fee_on_sight=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", fee_on_sight=1)
    _refuses(conn, "dishonest_claim", fee_on_sight=None)
    _refuses(conn, "dishonest_claim", fee_on_sight="limits-secret")
    _refuses(conn, "dishonest_claim", holds_sol=0)
    _refuses(conn, "dishonest_claim", writes_balance="no")
    _refuses(conn, "dishonest_claim", routes_sol="limits-unstored")
    _refuses(conn, "bad_portal", portal_id="", holds_sol=True)
    _refuses(conn, "bad_portal", portal_id="", cooldown_a=-1)
    _refuses(conn, "dishonest_claim", cooldown_a=True, capacity_a="open")
    _refuses(conn, "bad_cooldown", cooldown_a=-1, capacity_a="open")
    _refuses(
        conn,
        "bad_capacity",
        capacity_a="open",
        effective_cooldown=2,
    )
    _refuses(
        conn,
        "shorter_cooldown",
        effective_cooldown=2,
        effective_capacity="unlimited",
    )
    _refuses(
        conn,
        "looser_capacity",
        effective_capacity="unlimited",
        fee_on_sight=True,
    )
    _refuses(conn, "fee_on_sight", fee_on_sight=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(
        conn,
        "looser_capacity",
        capacity_a="unlimited",
        capacity_b="unlimited",
        effective_capacity="bounded_count",
    )
    _refuses(
        conn,
        "looser_capacity",
        capacity_a="bounded_count",
        capacity_b="unlimited",
        effective_capacity="unlimited",
    )
    _refuses(
        conn,
        "shorter_cooldown",
        cooldown_a=0,
        cooldown_b=1,
        effective_cooldown=0,
        capacity_a="unlimited",
        capacity_b="unlimited",
        effective_capacity="unlimited",
    )
    _refuses(conn, "history_rewrite", portal_id=_PortalName("portal-1"))
    _refuses(
        conn,
        "history_rewrite",
        effective_capacity=_CapacityName("single_file"),
    )


def test_a_claim_records_the_limit_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_portal_limits"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_portal_limits)")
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
        assert "sight" not in lowered
        assert "count" not in lowered
        assert "ids" not in lowered
        assert "home" not in lowered
        assert "presence" not in lowered
    assert _rows(conn) == [PAIR]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        fee_on_sight=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_portal_limits(
        conn,
        portal_id="portal-1",
        cooldown_a=2,
        cooldown_b=9,
        capacity_a="unlimited",
        capacity_b="single_file",
        effective_cooldown=9,
        effective_capacity="single_file",
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_swapped_ends_do_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    swapped_cooldown = _store(conn, cooldown_a=9, cooldown_b=2)
    _quiet(swapped_cooldown)
    swapped_capacity = _store(
        conn,
        capacity_a="single_file",
        capacity_b="unlimited",
    )
    _quiet(swapped_capacity)
    both = _store(
        conn,
        cooldown_a=9,
        cooldown_b=2,
        capacity_a="single_file",
        capacity_b="unlimited",
        fee_on_sight=False,
        holds_sol=False,
    )
    _quiet(both)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_zero_cooldown_records_the_cooldown_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(
        conn,
        cooldown_a=0,
        cooldown_b=0,
        capacity_a="unlimited",
        capacity_b="unlimited",
        effective_cooldown=0,
        effective_capacity="unlimited",
    )
    _quiet(created, effective_cooldown=0, effective_capacity="unlimited")
    assert type(created["effective_cooldown"]) is int
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        cooldown_a=0,
        cooldown_b=0,
        capacity_a="unlimited",
        capacity_b="unlimited",
        effective_cooldown=0,
        effective_capacity="unlimited",
        routes_sol=False,
    )
    _quiet(again, effective_cooldown=0, effective_capacity="unlimited")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ZERO]
    _stays_off(before)


def test_a_large_cooldown_stays_text_and_a_repeat_does_not_write() -> None:
    conn = _private()
    nonce = 2**80
    created = _store(
        conn,
        cooldown_a=nonce,
        cooldown_b=0,
        effective_cooldown=nonce,
    )
    _quiet(created, effective_cooldown=nonce)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        cooldown_a=0,
        cooldown_b=nonce,
        effective_cooldown=nonce,
        writes_balance=False,
    )
    _quiet(again, effective_cooldown=nonce)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [LARGE]
    _stays_off(before)


def test_a_false_fee_does_not_change_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, fee_on_sight=False, holds_sol=False)
    _quiet(again)
    assert "fee_on_sight" not in again
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_a_false_flag_does_not_change_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        fee_on_sight=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_the_portal_the_cooldown_and_the_capacity_are_different_rows() -> None:
    conn = _private()
    pair = _store(conn)
    _quiet(pair)
    zero = _store(
        conn,
        cooldown_a=0,
        cooldown_b=0,
        capacity_a="unlimited",
        capacity_b="unlimited",
        effective_cooldown=0,
        effective_capacity="unlimited",
    )
    _quiet(zero, effective_cooldown=0, effective_capacity="unlimited")
    four = _store(
        conn,
        cooldown_a=4,
        cooldown_b=4,
        capacity_a="bounded_count",
        capacity_b="bounded_count",
        effective_cooldown=4,
        effective_capacity="bounded_count",
    )
    _quiet(four, effective_cooldown=4, effective_capacity="bounded_count")
    bound = _store(
        conn,
        capacity_a="bounded_count",
        capacity_b="unlimited",
        effective_capacity="bounded_count",
    )
    _quiet(bound, effective_capacity="bounded_count")
    opened = _store(
        conn,
        capacity_a="unlimited",
        capacity_b="unlimited",
        effective_capacity="unlimited",
    )
    _quiet(opened, effective_capacity="unlimited")
    large_nonce = 2**80
    large = _store(
        conn,
        cooldown_a=large_nonce,
        cooldown_b=large_nonce,
        effective_cooldown=large_nonce,
    )
    _quiet(large, effective_cooldown=large_nonce)
    blank = _store(conn, portal_id=" ")
    _quiet(blank, portal_id=" ")
    lead = _store(conn, portal_id=" portal-1")
    _quiet(lead, portal_id=" portal-1")
    other = _store(conn, portal_id="portal-2")
    _quiet(other, portal_id="portal-2")
    again = _store(
        conn,
        cooldown_a=9,
        cooldown_b=2,
        capacity_a="single_file",
        capacity_b="unlimited",
        fee_on_sight=False,
        holds_sol=False,
    )
    _quiet(again)
    assert _rows(conn) == [
        BLANK,
        LEAD,
        ZERO,
        LARGE,
        FOUR,
        BOUND,
        PAIR,
        OPEN,
        OTHER,
    ]
    _stays_off(_dump(conn))


def test_a_bounded_swap_does_not_write_again() -> None:
    conn = _private()
    created = _store(
        conn,
        capacity_a="unlimited",
        capacity_b="bounded_count",
        effective_capacity="bounded_count",
    )
    _quiet(created, effective_capacity="bounded_count")
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        capacity_a="bounded_count",
        capacity_b="unlimited",
        effective_capacity="bounded_count",
        fee_on_sight=False,
    )
    _quiet(again, effective_capacity="bounded_count")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [BOUND]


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
    _stays_off(before)


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_portal_limits
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_portal_limits = missing
    try:
        created = _store(conn)
    finally:
        live.check_portal_limits = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_portal_limits
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_portal_limits = noisy
    try:
        created = _store(conn)
    finally:
        live.check_portal_limits = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_portal_limits_writes_nothing() -> None:
    original = live.check_portal_limits
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "portal_shape"
        return result

    live.check_portal_limits = other
    try:
        created = _store(conn)
    finally:
        live.check_portal_limits = original
    assert created["kind"] == "portal_shape"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_portal_limits
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_portal_limits = missing
    try:
        created = _store(conn)
    finally:
        live.check_portal_limits = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_portal_limits
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_portal_limits = noisy
    try:
        created = _store(conn)
    finally:
        live.check_portal_limits = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_portal_limits
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_portal_limits = missing
    try:
        created = _store(conn)
    finally:
        live.check_portal_limits = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_portal_limits
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_portal_limits = noisy
    try:
        created = _store(conn)
    finally:
        live.check_portal_limits = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_portal_limits

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_portal_limits = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_portal_limits = original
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


def test_a_missing_portal_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["portal_id"]

    _swap(conn, missing)


def test_an_empty_portal_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["portal_id"] = ""

    _swap(conn, empty)


def test_a_portal_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("portal-1",), b"portal-1", _PortalName("portal-1")):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["portal_id"] = value

        _swap(conn, noisy)


def test_a_missing_cooldown_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["effective_cooldown"]

    _swap(conn, missing)


def test_a_negative_cooldown_is_history_rewrite() -> None:
    conn = _private()

    def negative(result: dict[str, object]) -> None:
        result["effective_cooldown"] = -1

    _swap(conn, negative)


def test_a_cooldown_that_is_not_an_int_is_history_rewrite() -> None:
    for bad in (None, True, False, 9.0, "9", (9,), b"9"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["effective_cooldown"] = value

        _swap(conn, noisy)


def test_a_missing_capacity_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["effective_capacity"]

    _swap(conn, missing)


def test_a_capacity_that_is_not_a_member_is_history_rewrite() -> None:
    for bad in (None, 1, True, "", "open", "Single_file", b"single_file"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["effective_capacity"] = value

        _swap(conn, noisy)


def test_a_true_balance_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["balance"] = True

    _swap(conn, funded)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "cooldown_a",
        "cooldown_b",
        "capacity_a",
        "capacity_b",
        "fee_on_sight",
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
        result["fee_on_sight"] = 0

    _swap(conn, noisy)


def test_a_missing_balance_still_records_the_row() -> None:
    original = live.check_portal_limits
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["balance"]
        return result

    live.check_portal_limits = missing
    try:
        created = _store(conn)
    finally:
        live.check_portal_limits = original
    assert "balance" not in created
    assert created["kind"] == "portal_limits"
    assert created["effective_cooldown"] == 9
    assert created["effective_capacity"] == "single_file"
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    assert "balance" not in _dump(conn)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_portal_limits (
            kind, portal_id, effective_cooldown, effective_capacity, readable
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
    omitted = live.store_portal_limits(
        conn,
        portal_id="portal-1",
        cooldown_a=9,
        cooldown_b=2,
        capacity_a="single_file",
        capacity_b="unlimited",
        effective_cooldown=9,
        effective_capacity="single_file",
    )
    _quiet(omitted)
    explicit = _store(conn, fee_on_sight=False, holds_sol=False)
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    assert "limits-secret" not in before


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "portal_limits",
        "portal-1",
        "9",
        "single_file",
        0,
    )
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_whitespace_portal_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, portal_id=" ")
    _quiet(created, portal_id=" ")
    again = _store(conn, portal_id=" ", holds_sol=False)
    _quiet(again, portal_id=" ")
    assert _rows(conn) == [BLANK, PAIR]
    _stays_off(_dump(conn))


def test_a_spaced_portal_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, portal_id=" portal-1")
    _quiet(created, portal_id=" portal-1")
    again = _store(conn, portal_id=" portal-1", routes_sol=False)
    _quiet(again, portal_id=" portal-1")
    assert _rows(conn) == [LEAD, PAIR]
    _stays_off(_dump(conn))


def test_a_different_portal_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, portal_id="portal-2")
    _quiet(created, portal_id="portal-2")
    again = _store(
        conn,
        portal_id="portal-2",
        cooldown_a=9,
        cooldown_b=2,
        fee_on_sight=False,
    )
    _quiet(again, portal_id="portal-2")
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_different_cooldown_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(
        conn,
        cooldown_a=0,
        cooldown_b=0,
        capacity_a="unlimited",
        capacity_b="unlimited",
        effective_cooldown=0,
        effective_capacity="unlimited",
    )
    _quiet(created, effective_cooldown=0, effective_capacity="unlimited")
    again = _store(
        conn,
        cooldown_a=0,
        cooldown_b=0,
        capacity_a="unlimited",
        capacity_b="unlimited",
        effective_cooldown=0,
        effective_capacity="unlimited",
        writes_balance=False,
    )
    _quiet(again, effective_cooldown=0, effective_capacity="unlimited")
    assert _rows(conn) == [ZERO, PAIR]
    _stays_off(_dump(conn))


def test_a_different_capacity_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(
        conn,
        capacity_a="bounded_count",
        capacity_b="single_file",
        effective_capacity="bounded_count",
    )
    _quiet(created, effective_capacity="bounded_count")
    again = _store(
        conn,
        capacity_a="single_file",
        capacity_b="bounded_count",
        effective_capacity="bounded_count",
        holds_sol=False,
    )
    _quiet(again, effective_capacity="bounded_count")
    assert _rows(conn) == [BOUND, PAIR]
    _stays_off(_dump(conn))


def test_a_returned_portal_cooldown_and_capacity_are_the_row() -> None:
    original = live.check_portal_limits
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["portal_id"] = "portal-2"
        result["effective_cooldown"] = 0
        result["effective_capacity"] = "unlimited"
        return result

    live.check_portal_limits = marked
    try:
        seen = _store(conn)
        _quiet(
            seen,
            portal_id="portal-2",
            effective_cooldown=0,
            effective_capacity="unlimited",
        )
    finally:
        live.check_portal_limits = original
    assert _rows(conn) == [
        (
            "portal_limits",
            "portal-2",
            "0",
            "unlimited",
            1,
        )
    ]
    _stays_off(_dump(conn))


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_portal_limits
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "limits-secret"
        result["note"] = "limits-unstored"
        result["cooldown_a"] = False
        result["cooldown_b"] = False
        result["capacity_a"] = False
        result["capacity_b"] = False
        result["fee_on_sight"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_portal_limits = leaked
    try:
        created = _store(conn)
        other = _store(conn, portal_id="portal-2")
    finally:
        live.check_portal_limits = original
    assert created["kind"] == "portal_limits"
    assert created["portal_id"] == "portal-1"
    assert created["effective_cooldown"] == 9
    assert created["effective_capacity"] == "single_file"
    assert created["balance"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["portal_id"] == "portal-2"
    assert other["stored"] is False
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "portal_limits" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_portal_limits SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_portal_limits")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_note_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_portal_limits(  # type: ignore[call-arg]
            conn,
            portal_id="portal-1",
            cooldown_a=2,
            cooldown_b=9,
            capacity_a="unlimited",
            capacity_b="single_file",
            effective_cooldown=9,
            effective_capacity="single_file",
            body="limits-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_effective_capacity_is_type_error() -> None:
    conn = _private()
    try:
        live.store_portal_limits(  # type: ignore[call-arg]
            conn,
            portal_id="portal-1",
            cooldown_a=2,
            cooldown_b=9,
            capacity_a="unlimited",
            capacity_b="single_file",
            effective_cooldown=9,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("capacity")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_portal_limits(  # type: ignore[misc]
            conn,
            "portal-1",
            2,
            9,
            "unlimited",
            "single_file",
            9,
            "single_file",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_portal_limits(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
