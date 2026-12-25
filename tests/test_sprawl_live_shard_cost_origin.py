"""A shard cost origin is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_shard_cost_origin as live  # noqa: E402
import sprawl_shard_cost_origin as origin_check  # noqa: E402


class _ShardName(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "shard_id",
    "client_measures",
    "readable",
]

PAIR = (
    "shard_cost_origin",
    "shard-1",
    1,
    1,
)
BLANK = (
    "shard_cost_origin",
    " ",
    1,
    1,
)
LEAD = (
    "shard_cost_origin",
    " shard-1",
    1,
    1,
)
OTHER = (
    "shard_cost_origin",
    "shard-2",
    1,
    1,
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "shard_id": "shard-1",
        "measured_by_client": True,
        "creator_declared": False,
        "network_budget": False,
        "authoritative_cost": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-shard-cost-origin-")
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
    return live.store_shard_cost_origin(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, shard_id, client_measures, readable
            FROM live_shard_cost_origin
            ORDER BY shard_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except origin_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], shard_id: str = "shard-1") -> None:
    assert result == {
        "kind": "shard_cost_origin",
        "readable": True,
        "stored": False,
        "client_measures": True,
        "shard_id": shard_id,
    }
    assert type(result["shard_id"]) is str
    assert type(result["client_measures"]) is bool
    assert "measured_by_client" not in result
    assert "creator_declared" not in result
    assert "network_budget" not in result
    assert "authoritative_cost" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "origin-secret" not in rendered
    assert "origin-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "origin-secret" not in dumped
    assert "origin-unstored" not in dumped
    assert "measured_by_client" not in dumped
    assert "creator_declared" not in dumped
    assert "network_budget" not in dumped
    assert "authoritative_cost" not in dumped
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
    _refuses(conn, "creator_declared", measured_by_client=False)
    _refuses(conn, "creator_declared", creator_declared=True)
    _refuses(
        conn,
        "creator_declared",
        measured_by_client=False,
        creator_declared=True,
    )
    _refuses(conn, "network_budget", network_budget=True)
    _refuses(conn, "authoritative_cost", authoritative_cost=True)
    _refuses(
        conn,
        "network_budget",
        network_budget=True,
        authoritative_cost=True,
    )
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "dishonest_claim", measured_by_client=1)
    _refuses(conn, "dishonest_claim", measured_by_client=None)
    _refuses(conn, "dishonest_claim", measured_by_client="origin-secret")
    _refuses(conn, "dishonest_claim", creator_declared=0)
    _refuses(conn, "dishonest_claim", creator_declared="yes")
    _refuses(conn, "dishonest_claim", network_budget=1)
    _refuses(conn, "dishonest_claim", network_budget="origin-unstored")
    _refuses(conn, "dishonest_claim", authoritative_cost=1)
    _refuses(conn, "dishonest_claim", holds_sol=0)
    _refuses(conn, "dishonest_claim", holds_sol="no")
    _refuses(conn, "dishonest_claim", writes_balance="origin-unstored")
    _refuses(conn, "dishonest_claim", routes_sol="origin-secret")
    _refuses(conn, "bad_shard", shard_id="", holds_sol=True)
    _refuses(
        conn,
        "creator_declared",
        measured_by_client=False,
        holds_sol=True,
    )
    _refuses(
        conn,
        "dishonest_claim",
        network_budget="origin-secret",
        creator_declared=True,
    )
    _refuses(
        conn,
        "authoritative_cost",
        authoritative_cost=True,
        holds_sol=True,
    )


def test_an_origin_records_the_shard_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_shard_cost_origin"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_shard_cost_origin)")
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
        measured_by_client=True,
        creator_declared=False,
        network_budget=False,
        authoritative_cost=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_shard_cost_origin(conn, shard_id="shard-1")
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_client_measurement_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn, measured_by_client=True)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, measured_by_client=True, creator_declared=False)
    _quiet(again)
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
        creator_declared=False,
        network_budget=False,
        authoritative_cost=False,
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
    pair = _store(conn)
    _quiet(pair)
    blank = _store(conn, shard_id=" ")
    _quiet(blank, shard_id=" ")
    lead = _store(conn, shard_id=" shard-1")
    _quiet(lead, shard_id=" shard-1")
    other = _store(conn, shard_id="shard-2")
    _quiet(other, shard_id="shard-2")
    again = _store(conn, network_budget=False, holds_sol=False)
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
    original = live.check_shard_cost_origin
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_shard_cost_origin = other
    try:
        created = _store(conn)
    finally:
        live.check_shard_cost_origin = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_shard_cost_origin_writes_nothing() -> None:
    original = live.check_shard_cost_origin
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "alh_portability"
        return result

    live.check_shard_cost_origin = other
    try:
        created = _store(conn)
    finally:
        live.check_shard_cost_origin = original
    assert created["kind"] == "alh_portability"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_shard_cost_origin
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_shard_cost_origin = missing
    try:
        created = _store(conn)
    finally:
        live.check_shard_cost_origin = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_shard_cost_origin
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_shard_cost_origin = noisy
    try:
        created = _store(conn)
    finally:
        live.check_shard_cost_origin = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_shard_cost_origin
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_shard_cost_origin = missing
    try:
        created = _store(conn)
    finally:
        live.check_shard_cost_origin = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_shard_cost_origin
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_shard_cost_origin = noisy
    try:
        created = _store(conn)
    finally:
        live.check_shard_cost_origin = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_shard_cost_origin

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_shard_cost_origin = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_shard_cost_origin = original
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
        result["kind"] = _KindName("shard_cost_origin")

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


def test_a_missing_client_measures_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["client_measures"]

    _swap(conn, missing)


def test_a_false_client_measures_bit_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["client_measures"] = False

    _swap(conn, marked)


def test_a_client_measures_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["client_measures"] = 1

    _swap(conn, noisy)


def test_a_true_balance_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["balance"] = True

    _swap(conn, funded)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "measured_by_client",
        "creator_declared",
        "network_budget",
        "authoritative_cost",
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
        result["network_budget"] = 0

    _swap(conn, noisy)


def test_a_missing_client_measurement_input_still_records_the_row() -> None:
    original = live.check_shard_cost_origin
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("measured_by_client", None)
        return result

    live.check_shard_cost_origin = missing
    try:
        created = _store(conn)
    finally:
        live.check_shard_cost_origin = original
    assert "measured_by_client" not in created
    assert created["kind"] == "shard_cost_origin"
    assert created["shard_id"] == "shard-1"
    assert created["client_measures"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    assert "measured_by_client" not in _dump(conn)


def test_a_missing_network_budget_still_records_the_row() -> None:
    original = live.check_shard_cost_origin
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("network_budget", None)
        return result

    live.check_shard_cost_origin = missing
    try:
        created = _store(conn, shard_id="shard-2", network_budget=False)
    finally:
        live.check_shard_cost_origin = original
    assert "network_budget" not in created
    assert created["shard_id"] == "shard-2"
    assert created["client_measures"] is True
    assert created["stored"] is False
    assert _rows(conn) == [OTHER]
    assert "network_budget" not in _dump(conn)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_shard_cost_origin (
            kind, shard_id, client_measures, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_origin_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PAIR)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    omitted = live.store_shard_cost_origin(conn, shard_id="shard-1")
    _quiet(omitted)
    explicit = _store(
        conn,
        measured_by_client=True,
        network_budget=False,
        authoritative_cost=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_a_planted_client_measures_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "shard_cost_origin",
        "shard-1",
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
        "shard_cost_origin",
        "shard-1",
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
    created = _store(conn, shard_id=" shard-1")
    _quiet(created, shard_id=" shard-1")
    again = _store(conn, shard_id=" shard-1", routes_sol=False)
    _quiet(again, shard_id=" shard-1")
    assert _rows(conn) == [LEAD, PAIR]
    _stays_off(_dump(conn))


def test_a_different_shard_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, shard_id="shard-2", network_budget=False)
    _quiet(created, shard_id="shard-2")
    again = _store(
        conn,
        shard_id="shard-2",
        measured_by_client=True,
        routes_sol=False,
    )
    _quiet(again, shard_id="shard-2")
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_returned_shard_is_the_row() -> None:
    original = live.check_shard_cost_origin
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["shard_id"] = "shard-2"
        return result

    live.check_shard_cost_origin = marked
    try:
        seen = _store(conn)
        _quiet(seen, shard_id="shard-2")
    finally:
        live.check_shard_cost_origin = original
    assert _rows(conn) == [OTHER]
    _stays_off(_dump(conn))


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_shard_cost_origin
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "origin-secret"
        result["note"] = "origin-unstored"
        result["measured_by_client"] = False
        result["creator_declared"] = False
        result["network_budget"] = False
        result["authoritative_cost"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_shard_cost_origin = leaked
    try:
        created = _store(conn)
        other = _store(conn, shard_id="shard-2")
    finally:
        live.check_shard_cost_origin = original
    assert created["kind"] == "shard_cost_origin"
    assert created["shard_id"] == "shard-1"
    assert created["client_measures"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["shard_id"] == "shard-2"
    assert other["stored"] is False
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "shard_cost_origin" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_shard_cost_origin SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_shard_cost_origin")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_note_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_shard_cost_origin(  # type: ignore[call-arg]
            conn,
            shard_id="shard-1",
            body="origin-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_shard_cost_origin(conn, "shard-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_shard_cost_origin(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
