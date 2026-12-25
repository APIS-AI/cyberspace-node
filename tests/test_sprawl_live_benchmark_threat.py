"""A benchmark threat is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_benchmark_threat as threat_check  # noqa: E402
import sprawl_live_benchmark_threat as live  # noqa: E402


class _HashName(str):
    pass


class _AttackName(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "shard_hash",
    "attack",
    "within_policy",
    "readable",
]

ATTACKS = (
    "crash",
    "measured",
    "swap",
    "swarm",
    "timeout",
    "vram_ceiling",
)


def _row(shard_hash: str = "shard-hash-1", attack: str = "timeout") -> tuple:
    return (
        "benchmark_threat",
        shard_hash,
        attack,
        1,
        1,
    )


PAIR = _row()
BLANK = _row(" ")
LEAD = _row(" shard-hash-1")
OTHER = _row("shard-hash-2")
CASE = _row("SHARD-HASH-1")
CRASH = _row(attack="crash")
SWAP = _row(attack="swap")


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "shard_hash": "shard-hash-1",
        "attack": "timeout",
        "ghost": True,
        "blacklist": False,
        "remeasure": False,
        "within_policy": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-benchmark-threat-")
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
    return live.store_benchmark_threat(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, shard_hash, attack, within_policy, readable
            FROM live_benchmark_threat
            ORDER BY shard_hash, attack
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except threat_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    shard_hash: str = "shard-hash-1",
    attack: str = "timeout",
) -> None:
    assert result == {
        "kind": "benchmark_threat",
        "readable": True,
        "stored": False,
        "within_policy": True,
        "attack": attack,
        "shard_hash": shard_hash,
    }
    assert type(result["shard_hash"]) is str
    assert type(result["attack"]) is str
    assert type(result["within_policy"]) is bool
    assert result["within_policy"] is True
    assert "ghost" not in result
    assert "blacklist" not in result
    assert "remeasure" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "threat-secret" not in rendered
    assert "threat-unstored" not in rendered
    assert "threat-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "threat-secret" not in dumped
    assert "threat-unstored" not in dumped
    assert "threat-subclass-print" not in dumped
    assert "ghost" not in dumped
    assert "blacklist" not in dumped
    assert "remeasure" not in dumped
    assert "bad_hash" not in dumped
    assert "bad_attack" not in dumped
    assert "forced_over_policy" not in dumped
    assert "no_ghost" not in dumped
    assert "not_blacklisted" not in dumped
    assert "bad_blacklist" not in dumped
    assert "same_hash" not in dumped
    assert "still_ghost" not in dumped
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
    _refuses(conn, "bad_hash", shard_hash=b"shard-hash-1")
    _refuses(conn, "bad_hash", shard_hash=_HashName(""))
    _refuses(conn, "bad_attack", attack="")
    _refuses(conn, "bad_attack", attack=None)
    _refuses(conn, "bad_attack", attack="Timeout")
    _refuses(conn, "bad_attack", attack="CRASH")
    _refuses(conn, "bad_attack", attack="sybil")
    _refuses(conn, "bad_attack", attack=1)
    _refuses(conn, "bad_attack", attack=True)
    _refuses(conn, "bad_attack", attack=_AttackName("sybil"))
    _refuses(conn, "history_rewrite", shard_hash=_HashName("shard-hash-1"))
    _refuses(conn, "history_rewrite", shard_hash=_HashName("threat-subclass-print"))
    _refuses(conn, "history_rewrite", attack=_AttackName("timeout"))
    _refuses(conn, "forced_over_policy", within_policy=False)
    _refuses(conn, "no_ghost", attack="timeout", ghost=False)
    _refuses(conn, "no_ghost", attack="vram_ceiling", ghost=False)
    _refuses(conn, "no_ghost", attack="swarm", ghost=False)
    _refuses(conn, "no_ghost", attack="crash", ghost=False, blacklist=True)
    _refuses(conn, "not_blacklisted", attack="crash", blacklist=False)
    _refuses(conn, "bad_blacklist", attack="timeout", blacklist=True)
    _refuses(conn, "bad_blacklist", attack="vram_ceiling", blacklist=True)
    _refuses(conn, "bad_blacklist", attack="swarm", blacklist=True)
    _refuses(
        conn,
        "bad_blacklist",
        attack="measured",
        ghost=False,
        blacklist=True,
    )
    _refuses(conn, "same_hash", attack="swap", remeasure=False)
    _refuses(conn, "same_hash", attack="measured", ghost=False, remeasure=True)
    _refuses(conn, "still_ghost", attack="measured", ghost=True)
    _refuses(conn, "dishonest_claim", ghost=1)
    _refuses(conn, "dishonest_claim", ghost=None)
    _refuses(conn, "dishonest_claim", ghost="threat-secret")
    _refuses(conn, "dishonest_claim", blacklist="yes")
    _refuses(conn, "dishonest_claim", remeasure=None)
    _refuses(conn, "dishonest_claim", remeasure="threat-unstored")
    _refuses(conn, "dishonest_claim", within_policy=0)
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance="yes")
    _refuses(conn, "dishonest_claim", routes_sol=None)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "bad_hash", shard_hash="", holds_sol=True)
    _refuses(conn, "bad_attack", attack="sybil", ghost=False)
    _refuses(conn, "forced_over_policy", within_policy=False, ghost=False)
    _refuses(conn, "no_ghost", attack="timeout", ghost=False, holds_sol=True)


def test_a_threat_records_the_hash_and_attack_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_benchmark_threat"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_benchmark_threat)")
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
        ghost=True,
        blacklist=False,
        remeasure=True,
        within_policy=True,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_benchmark_threat(
        conn,
        shard_hash="shard-hash-1",
        attack="timeout",
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_ghost_bit_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn, attack="swap", remeasure=True, ghost=True)
    _quiet(created, attack="swap")
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, attack="swap", remeasure=True, ghost=False)
    _quiet(again, attack="swap")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [SWAP]
    _stays_off(before)


def test_a_blacklist_bit_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn, attack="swap", remeasure=True, blacklist=False)
    _quiet(created, attack="swap")
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, attack="swap", remeasure=True, blacklist=True, ghost=False)
    _quiet(again, attack="swap")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [SWAP]
    _stays_off(before)


def test_a_remeasure_bit_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn, attack="timeout", remeasure=False)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, attack="crash", blacklist=True, remeasure=False)
    _quiet(again, attack="crash")
    crash_again = _store(conn, attack="crash", blacklist=True, remeasure=True)
    _quiet(crash_again, attack="crash")
    timeout_again = _store(conn, remeasure=True)
    _quiet(timeout_again)
    assert conn.total_changes == changes + 1
    assert _rows(conn) == [CRASH, PAIR]
    repeat = _dump(conn)
    quiet = conn.total_changes
    once_more = _store(conn, attack="crash", blacklist=True, remeasure=True)
    _quiet(once_more, attack="crash")
    assert _dump(conn) == repeat
    assert conn.total_changes == quiet
    _stays_off(repeat)


def test_the_attacks_are_different_rows() -> None:
    conn = _private()
    flags = {
        "timeout": {},
        "crash": {"blacklist": True},
        "vram_ceiling": {},
        "swap": {"remeasure": True},
        "swarm": {},
        "measured": {"ghost": False},
    }
    for attack in ATTACKS:
        created = _store(conn, attack=attack, **flags[attack])
        _quiet(created, attack=attack)
    before = _dump(conn)
    changes = conn.total_changes
    alts = {
        "timeout": {"remeasure": True},
        "crash": {"blacklist": True, "remeasure": True},
        "vram_ceiling": {"remeasure": True},
        "swap": {"remeasure": True, "ghost": False, "blacklist": True},
        "swarm": {"remeasure": True},
        "measured": {"ghost": False, "blacklist": False, "remeasure": False},
    }
    for attack in ATTACKS:
        again = _store(conn, attack=attack, **alts[attack])
        _quiet(again, attack=attack)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [_row(attack=attack) for attack in ATTACKS]
    _stays_off(before)


def test_the_hashes_are_different_rows() -> None:
    conn = _private()
    pair = _store(conn, remeasure=True)
    _quiet(pair)
    blank = _store(conn, shard_hash=" ", ghost=True)
    _quiet(blank, shard_hash=" ")
    lead = _store(conn, shard_hash=" shard-hash-1", remeasure=True)
    _quiet(lead, shard_hash=" shard-hash-1")
    other = _store(conn, shard_hash="shard-hash-2", attack="swap", remeasure=True)
    _quiet(other, shard_hash="shard-hash-2", attack="swap")
    marked = _store(conn, shard_hash="SHARD-HASH-1")
    _quiet(marked, shard_hash="SHARD-HASH-1")
    again = _store(conn, within_policy=True, holds_sol=False)
    _quiet(again)
    assert _rows(conn) == [
        BLANK,
        LEAD,
        CASE,
        PAIR,
        _row("shard-hash-2", "swap"),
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
    original = live.check_benchmark_threat
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_benchmark_threat = other
    try:
        created = _store(conn)
    finally:
        live.check_benchmark_threat = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_benchmark_threat_writes_nothing() -> None:
    original = live.check_benchmark_threat
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "room_prediction"
        return result

    live.check_benchmark_threat = other
    try:
        created = _store(conn)
    finally:
        live.check_benchmark_threat = original
    assert created["kind"] == "room_prediction"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_benchmark_threat
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_benchmark_threat = missing
    try:
        created = _store(conn)
    finally:
        live.check_benchmark_threat = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_benchmark_threat
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_benchmark_threat = noisy
    try:
        created = _store(conn)
    finally:
        live.check_benchmark_threat = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_benchmark_threat
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_benchmark_threat = missing
    try:
        created = _store(conn)
    finally:
        live.check_benchmark_threat = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_benchmark_threat
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_benchmark_threat = noisy
    try:
        created = _store(conn)
    finally:
        live.check_benchmark_threat = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_benchmark_threat

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_benchmark_threat = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_benchmark_threat = original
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
        result["kind"] = _KindName("benchmark_threat")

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
        result["shard_hash"] = _HashName("shard-hash-1")

    _swap(conn, marked)


def test_a_string_subclass_hash_is_history_rewrite() -> None:
    conn = _private()
    _refuses(conn, "history_rewrite", shard_hash=_HashName("shard-hash-1"))
    assert _tables(conn) == []


def test_a_missing_attack_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["attack"]

    _swap(conn, missing)


def test_an_empty_attack_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["attack"] = ""

    _swap(conn, empty)


def test_an_attack_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["attack"] = 1

    _swap(conn, marked)


def test_an_unknown_attack_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["attack"] = "sybil"

    _swap(conn, marked)


def test_a_returned_attack_subclass_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["attack"] = _AttackName("timeout")

    _swap(conn, marked)


def test_a_string_subclass_attack_is_history_rewrite() -> None:
    conn = _private()
    _refuses(conn, "history_rewrite", attack=_AttackName("timeout"))
    assert _tables(conn) == []


def test_a_missing_within_policy_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["within_policy"]

    _swap(conn, missing)


def test_a_false_within_policy_bit_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["within_policy"] = False

    _swap(conn, marked)


def test_a_within_policy_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["within_policy"] = 1

    _swap(conn, noisy)


def test_a_true_balance_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["balance"] = True

    _swap(conn, funded)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "ghost",
        "blacklist",
        "remeasure",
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
        result["ghost"] = 0

    _swap(conn, noisy)


def test_a_ghost_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["ghost"] = True

    _swap(conn, marked)


def test_a_blacklist_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["blacklist"] = "threat-secret"

    _swap(conn, marked)


def test_a_remeasure_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["remeasure"] = True

    _swap(conn, marked)


def test_a_missing_ghost_still_records_the_row() -> None:
    original = live.check_benchmark_threat
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("ghost", None)
        return result

    live.check_benchmark_threat = missing
    try:
        created = _store(conn, ghost=True, remeasure=True)
    finally:
        live.check_benchmark_threat = original
    assert "ghost" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "ghost" not in _dump(conn)


def test_a_missing_blacklist_still_records_the_row() -> None:
    original = live.check_benchmark_threat
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("blacklist", None)
        return result

    live.check_benchmark_threat = missing
    try:
        created = _store(conn, attack="crash", blacklist=True)
    finally:
        live.check_benchmark_threat = original
    assert "blacklist" not in created
    _quiet(created, attack="crash")
    assert _rows(conn) == [CRASH]
    assert "blacklist" not in _dump(conn)


def test_a_missing_remeasure_still_records_the_row() -> None:
    original = live.check_benchmark_threat
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("remeasure", None)
        return result

    live.check_benchmark_threat = missing
    try:
        created = _store(conn, attack="swap", remeasure=True, ghost=False)
    finally:
        live.check_benchmark_threat = original
    assert "remeasure" not in created
    _quiet(created, attack="swap")
    assert _rows(conn) == [SWAP]
    assert "remeasure" not in _dump(conn)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_benchmark_threat
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["ghost"] = False
        result["blacklist"] = False
        result["remeasure"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_benchmark_threat = marked
    try:
        created = _store(conn, remeasure=True)
    finally:
        live.check_benchmark_threat = original
    assert created["ghost"] is False
    assert created["blacklist"] is False
    assert created["remeasure"] is False
    assert created["shard_hash"] == "shard-hash-1"
    assert created["attack"] == "timeout"
    assert created["within_policy"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    assert "ghost" not in dumped
    assert "blacklist" not in dumped
    assert "remeasure" not in dumped
    assert "threat-secret" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_benchmark_threat (
            kind, shard_hash, attack, within_policy, readable
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_threat_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PAIR)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, remeasure=True)
    _quiet(again)
    omitted = live.store_benchmark_threat(
        conn,
        shard_hash="shard-hash-1",
        attack="timeout",
    )
    _quiet(omitted)
    explicit = _store(conn, ghost=True, blacklist=False, routes_sol=False)
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_planted_within_policy_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "benchmark_threat",
        "shard-hash-1",
        "timeout",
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
        "benchmark_threat",
        "shard-hash-1",
        "timeout",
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
    created = _store(conn, shard_hash=" ", remeasure=True)
    _quiet(created, shard_hash=" ")
    again = _store(conn, shard_hash=" ", holds_sol=False)
    _quiet(again, shard_hash=" ")
    assert _rows(conn) == [BLANK, PAIR]
    _stays_off(_dump(conn))


def test_a_spaced_hash_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, shard_hash=" shard-hash-1", remeasure=True)
    _quiet(created, shard_hash=" shard-hash-1")
    again = _store(conn, shard_hash=" shard-hash-1", routes_sol=False)
    _quiet(again, shard_hash=" shard-hash-1")
    assert _rows(conn) == [LEAD, PAIR]
    _stays_off(_dump(conn))


def test_a_different_hash_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, shard_hash="shard-hash-2", remeasure=True)
    _quiet(created, shard_hash="shard-hash-2")
    again = _store(conn, shard_hash="shard-hash-2", ghost=True, holds_sol=False)
    _quiet(again, shard_hash="shard-hash-2")
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_case_different_hash_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, shard_hash="SHARD-HASH-1")
    _quiet(created, shard_hash="SHARD-HASH-1")
    again = _store(conn, shard_hash="SHARD-HASH-1", within_policy=True)
    _quiet(again, shard_hash="SHARD-HASH-1")
    assert _rows(conn) == [CASE, PAIR]
    _stays_off(_dump(conn))


def test_a_different_attack_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, attack="crash", blacklist=True)
    _quiet(created, attack="crash")
    again = _store(conn, attack="crash", blacklist=True, remeasure=True)
    _quiet(again, attack="crash")
    assert _rows(conn) == [CRASH, PAIR]
    _stays_off(_dump(conn))


def test_a_returned_hash_is_the_row() -> None:
    original = live.check_benchmark_threat
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["shard_hash"] = "shard-hash-2"
        return result

    live.check_benchmark_threat = marked
    try:
        seen = _store(conn, remeasure=True)
        _quiet(seen, shard_hash="shard-hash-2")
    finally:
        live.check_benchmark_threat = original
    assert _rows(conn) == [OTHER]
    _stays_off(_dump(conn))


def test_a_returned_attack_is_the_row() -> None:
    original = live.check_benchmark_threat
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["attack"] = "swap"
        return result

    live.check_benchmark_threat = marked
    try:
        seen = _store(conn)
        _quiet(seen, attack="swap")
    finally:
        live.check_benchmark_threat = original
    assert _rows(conn) == [SWAP]
    _stays_off(_dump(conn))


def test_a_leaked_flag_stays_off_the_row() -> None:
    original = live.check_benchmark_threat
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "threat-secret"
        result["note"] = "threat-unstored"
        result["ghost"] = False
        result["blacklist"] = False
        result["remeasure"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_benchmark_threat = leaked
    try:
        created = _store(conn, attack="swap", remeasure=True, ghost=False)
        other = _store(
            conn,
            shard_hash="shard-hash-2",
            attack="measured",
            ghost=False,
        )
    finally:
        live.check_benchmark_threat = original
    assert created["kind"] == "benchmark_threat"
    assert created["shard_hash"] == "shard-hash-1"
    assert created["attack"] == "swap"
    assert created["within_policy"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["shard_hash"] == "shard-hash-2"
    assert other["attack"] == "measured"
    assert other["stored"] is False
    assert _rows(conn) == [
        SWAP,
        _row("shard-hash-2", "measured"),
    ]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "benchmark_threat" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_benchmark_threat SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_benchmark_threat")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_benchmark_threat(  # type: ignore[call-arg]
            conn,
            shard_hash="shard-hash-1",
            attack="timeout",
            body="threat-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_benchmark_threat(conn, "shard-hash-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_benchmark_threat(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
