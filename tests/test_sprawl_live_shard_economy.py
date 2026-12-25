"""A shard economy is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_shard_economy as live  # noqa: E402
import sprawl_shard_economy as economy_check  # noqa: E402


class _ShardName(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "shard_id",
    "emergent",
    "pays",
    "readable",
]


def _row(shard_id: str = "shard-a") -> tuple:
    return (
        "shard_economy",
        shard_id,
        1,
        0,
        1,
    )


PAIR = _row()
BLANK = _row(" ")
LEAD = _row(" shard-a")
OTHER = _row("shard-b")
CASE = _row("SHARD-A")


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "shard_id": "shard-a",
        "enforced": False,
        "pays_efficiency": False,
        "locks_out": False,
        "same_game_state": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-shard-economy-")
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
    return live.store_shard_economy(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, shard_id, emergent, pays, readable
            FROM live_shard_economy
            ORDER BY shard_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except economy_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], shard_id: str = "shard-a") -> None:
    assert result == {
        "kind": "shard_economy",
        "readable": True,
        "stored": False,
        "emergent": True,
        "pays": False,
        "shard_id": shard_id,
    }
    assert type(result["shard_id"]) is str
    assert type(result["emergent"]) is bool
    assert result["emergent"] is True
    assert type(result["pays"]) is bool
    assert result["pays"] is False
    assert "enforced" not in result
    assert "pays_efficiency" not in result
    assert "locks_out" not in result
    assert "same_game_state" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "economy-secret" not in rendered
    assert "economy-unstored" not in rendered
    assert "economy-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "economy-secret" not in dumped
    assert "economy-unstored" not in dumped
    assert "economy-subclass-print" not in dumped
    assert "enforced" not in dumped
    assert "pays_efficiency" not in dumped
    assert "locks_out" not in dumped
    assert "same_game_state" not in dumped
    assert "bad_shard" not in dumped
    assert "protocol_enforced" not in dumped
    assert "pays_creator" not in dumped
    assert "locked_out" not in dumped
    assert "state_changed" not in dumped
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
    _refuses(conn, "bad_shard", shard_id=b"shard-a")
    _refuses(conn, "bad_shard", shard_id=_ShardName(""))
    _refuses(conn, "history_rewrite", shard_id=_ShardName("shard-a"))
    _refuses(conn, "history_rewrite", shard_id=_ShardName("economy-subclass-print"))
    _refuses(conn, "protocol_enforced", enforced=True)
    _refuses(conn, "pays_creator", pays_efficiency=True)
    _refuses(conn, "locked_out", locks_out=True)
    _refuses(conn, "state_changed", same_game_state=False)
    _refuses(conn, "dishonest_claim", enforced=1)
    _refuses(conn, "dishonest_claim", enforced=None)
    _refuses(conn, "dishonest_claim", enforced="economy-secret")
    _refuses(conn, "dishonest_claim", pays_efficiency="yes")
    _refuses(conn, "dishonest_claim", locks_out=None)
    _refuses(conn, "dishonest_claim", locks_out="economy-unstored")
    _refuses(conn, "dishonest_claim", same_game_state=1)
    _refuses(conn, "dishonest_claim", same_game_state=None)
    _refuses(conn, "dishonest_claim", same_game_state="economy-secret")
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance="yes")
    _refuses(conn, "dishonest_claim", routes_sol=None)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "bad_shard", shard_id="", holds_sol=True)
    _refuses(conn, "protocol_enforced", enforced=True, holds_sol=True)
    _refuses(conn, "pays_creator", pays_efficiency=True, locks_out=True)
    _refuses(conn, "state_changed", same_game_state=False, holds_sol=True)


def test_an_economy_records_the_shard_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_shard_economy"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_shard_economy)")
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
        assert "public" not in lowered
    assert _rows(conn) == [PAIR]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        enforced=False,
        pays_efficiency=False,
        locks_out=False,
        same_game_state=True,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_shard_economy(conn, shard_id="shard-a")
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_the_shards_are_different_rows() -> None:
    conn = _private()
    pair = _store(conn)
    _quiet(pair)
    blank = _store(conn, shard_id=" ")
    _quiet(blank, shard_id=" ")
    lead = _store(conn, shard_id=" shard-a")
    _quiet(lead, shard_id=" shard-a")
    other = _store(conn, shard_id="shard-b", same_game_state=True)
    _quiet(other, shard_id="shard-b")
    marked = _store(conn, shard_id="SHARD-A")
    _quiet(marked, shard_id="SHARD-A")
    again = _store(conn, enforced=False, holds_sol=False)
    _quiet(again)
    assert _rows(conn) == [
        BLANK,
        LEAD,
        CASE,
        PAIR,
        OTHER,
    ]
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
    original = live.check_shard_economy
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_shard_economy = other
    try:
        created = _store(conn)
    finally:
        live.check_shard_economy = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_shard_economy_writes_nothing() -> None:
    original = live.check_shard_economy
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "benchmark_isolation"
        return result

    live.check_shard_economy = other
    try:
        created = _store(conn)
    finally:
        live.check_shard_economy = original
    assert created["kind"] == "benchmark_isolation"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_shard_economy
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_shard_economy = missing
    try:
        created = _store(conn)
    finally:
        live.check_shard_economy = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_shard_economy
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_shard_economy = noisy
    try:
        created = _store(conn)
    finally:
        live.check_shard_economy = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_shard_economy
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_shard_economy = missing
    try:
        created = _store(conn)
    finally:
        live.check_shard_economy = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_shard_economy
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_shard_economy = noisy
    try:
        created = _store(conn)
    finally:
        live.check_shard_economy = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_shard_economy

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_shard_economy = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_shard_economy = original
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
        result["kind"] = _KindName("shard_economy")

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
        result["shard_id"] = _ShardName("shard-a")

    _swap(conn, marked)


def test_a_string_subclass_shard_is_history_rewrite() -> None:
    conn = _private()
    _refuses(conn, "history_rewrite", shard_id=_ShardName("shard-a"))
    assert _tables(conn) == []


def test_a_missing_emergent_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["emergent"]

    _swap(conn, missing)


def test_a_false_emergent_bit_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["emergent"] = False

    _swap(conn, marked)


def test_an_emergent_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["emergent"] = 1

    _swap(conn, noisy)


def test_a_missing_pays_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["pays"]

    _swap(conn, missing)


def test_a_true_pays_bit_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["pays"] = True

    _swap(conn, marked)


def test_a_pays_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["pays"] = 0

    _swap(conn, noisy)


def test_a_true_balance_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["balance"] = True

    _swap(conn, funded)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "enforced",
        "pays_efficiency",
        "locks_out",
        "same_game_state",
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
        result["enforced"] = 0

    _swap(conn, noisy)


def test_an_enforced_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["enforced"] = True

    _swap(conn, marked)


def test_a_pays_efficiency_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["pays_efficiency"] = "economy-secret"

    _swap(conn, marked)


def test_a_locks_out_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["locks_out"] = True

    _swap(conn, marked)


def test_a_same_game_state_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["same_game_state"] = True

    _swap(conn, marked)


def test_a_missing_enforced_bit_still_records_the_row() -> None:
    original = live.check_shard_economy
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("enforced", None)
        return result

    live.check_shard_economy = missing
    try:
        created = _store(conn, enforced=False)
    finally:
        live.check_shard_economy = original
    assert "enforced" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "enforced" not in _dump(conn)


def test_a_missing_pays_efficiency_still_records_the_row() -> None:
    original = live.check_shard_economy
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("pays_efficiency", None)
        return result

    live.check_shard_economy = missing
    try:
        created = _store(conn, pays_efficiency=False)
    finally:
        live.check_shard_economy = original
    assert "pays_efficiency" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "pays_efficiency" not in _dump(conn)


def test_a_missing_locks_out_still_records_the_row() -> None:
    original = live.check_shard_economy
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("locks_out", None)
        return result

    live.check_shard_economy = missing
    try:
        created = _store(conn, locks_out=False)
    finally:
        live.check_shard_economy = original
    assert "locks_out" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "locks_out" not in _dump(conn)


def test_a_missing_same_game_state_still_records_the_row() -> None:
    original = live.check_shard_economy
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("same_game_state", None)
        return result

    live.check_shard_economy = missing
    try:
        created = _store(conn, same_game_state=True)
    finally:
        live.check_shard_economy = original
    assert "same_game_state" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "same_game_state" not in _dump(conn)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_shard_economy
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["enforced"] = False
        result["pays_efficiency"] = False
        result["locks_out"] = False
        result["same_game_state"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_shard_economy = marked
    try:
        created = _store(conn, same_game_state=True)
    finally:
        live.check_shard_economy = original
    assert created["enforced"] is False
    assert created["pays_efficiency"] is False
    assert created["locks_out"] is False
    assert created["same_game_state"] is False
    assert created["shard_id"] == "shard-a"
    assert created["emergent"] is True
    assert created["pays"] is False
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    assert "enforced" not in dumped
    assert "pays_efficiency" not in dumped
    assert "locks_out" not in dumped
    assert "same_game_state" not in dumped
    assert "economy-secret" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_shard_economy (
            kind, shard_id, emergent, pays, readable
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_economy_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PAIR)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, same_game_state=True)
    _quiet(again)
    omitted = live.store_shard_economy(conn, shard_id="shard-a")
    _quiet(omitted)
    explicit = _store(conn, enforced=False, locks_out=False, routes_sol=False)
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_planted_emergent_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "shard_economy",
        "shard-a",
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


def test_a_planted_pays_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "shard_economy",
        "shard-a",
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
        "shard_economy",
        "shard-a",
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
    created = _store(conn, shard_id=" shard-a")
    _quiet(created, shard_id=" shard-a")
    again = _store(conn, shard_id=" shard-a", routes_sol=False)
    _quiet(again, shard_id=" shard-a")
    assert _rows(conn) == [LEAD, PAIR]
    _stays_off(_dump(conn))


def test_a_different_shard_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, shard_id="shard-b")
    _quiet(created, shard_id="shard-b")
    again = _store(conn, shard_id="shard-b", enforced=False, holds_sol=False)
    _quiet(again, shard_id="shard-b")
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_case_different_shard_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, shard_id="SHARD-A")
    _quiet(created, shard_id="SHARD-A")
    again = _store(conn, shard_id="SHARD-A", same_game_state=True)
    _quiet(again, shard_id="SHARD-A")
    assert _rows(conn) == [CASE, PAIR]
    _stays_off(_dump(conn))


def test_a_returned_shard_is_the_row() -> None:
    original = live.check_shard_economy
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["shard_id"] = "shard-b"
        return result

    live.check_shard_economy = marked
    try:
        seen = _store(conn)
        _quiet(seen, shard_id="shard-b")
    finally:
        live.check_shard_economy = original
    assert _rows(conn) == [OTHER]
    _stays_off(_dump(conn))


def test_a_leaked_flag_stays_off_the_row() -> None:
    original = live.check_shard_economy
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "economy-secret"
        result["note"] = "economy-unstored"
        result["enforced"] = False
        result["pays_efficiency"] = False
        result["locks_out"] = False
        result["same_game_state"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_shard_economy = leaked
    try:
        created = _store(conn)
        other = _store(conn, shard_id="shard-b")
    finally:
        live.check_shard_economy = original
    assert created["kind"] == "shard_economy"
    assert created["shard_id"] == "shard-a"
    assert created["emergent"] is True
    assert created["pays"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["shard_id"] == "shard-b"
    assert other["stored"] is False
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "shard_economy" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_shard_economy SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_shard_economy")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_shard_economy(  # type: ignore[call-arg]
            conn,
            shard_id="shard-a",
            body="economy-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_shard_economy(conn, "shard-a")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_shard_economy(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
