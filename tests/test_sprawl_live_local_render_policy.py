"""A local render policy is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_local_render_policy as policy_check  # noqa: E402
import sprawl_live_local_render_policy as live  # noqa: E402


class _ClientName(str):
    pass


class _KindName(str):
    pass


class _PrintName(str):
    pass


class _AllowList(list):
    pass


class _Millis(float):
    pass


class _Count(int):
    pass


COLUMNS = [
    "kind",
    "client_id",
    "protocol_enforced",
    "readable",
]

PAIR = (
    "local_render_policy",
    "client-1",
    0,
    1,
)
BLANK = (
    "local_render_policy",
    " ",
    0,
    1,
)
LEAD = (
    "local_render_policy",
    " client-1",
    0,
    1,
)
OTHER = (
    "local_render_policy",
    "client-2",
    0,
    1,
)
CASE = (
    "local_render_policy",
    "CLIENT-1",
    0,
    1,
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "client_id": "client-1",
        "max_shard_inference_ms": 7.5,
        "max_shard_vram_mb": 128,
        "max_concurrent_shards": 3,
        "max_total_vram_mb": 2048,
        "quantization_allowlist": ["fp16", "int8", "1-bit"],
        "trusted_creators": ["creator-a"],
        "user_editable": True,
        "protocol_numbers": False,
        "ghost_always": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-local-render-policy-")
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
    return live.store_local_render_policy(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, client_id, protocol_enforced, readable
            FROM live_local_render_policy
            ORDER BY client_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except policy_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], client_id: str = "client-1") -> None:
    assert result == {
        "kind": "local_render_policy",
        "readable": True,
        "stored": False,
        "protocol_enforced": False,
        "client_id": client_id,
    }
    assert type(result["client_id"]) is str
    assert type(result["protocol_enforced"]) is bool
    assert result["protocol_enforced"] is False
    assert "max_shard_inference_ms" not in result
    assert "max_shard_vram_mb" not in result
    assert "max_concurrent_shards" not in result
    assert "max_total_vram_mb" not in result
    assert "quantization_allowlist" not in result
    assert "trusted_creators" not in result
    assert "user_editable" not in result
    assert "protocol_numbers" not in result
    assert "ghost_always" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "policy-secret" not in rendered
    assert "policy-unstored" not in rendered
    assert "policy-subclass-print" not in rendered
    assert "creator-a" not in rendered
    assert "fp16" not in rendered


def _stays_off(dumped: str) -> None:
    assert "policy-secret" not in dumped
    assert "policy-unstored" not in dumped
    assert "policy-subclass-print" not in dumped
    assert "creator-a" not in dumped
    assert "creator-b" not in dumped
    assert "alpha" not in dumped
    assert "beta" not in dumped
    assert "fp16" not in dumped
    assert "fp32" not in dumped
    assert "bf16" not in dumped
    assert "int8" not in dumped
    assert "int4" not in dumped
    assert "ternary" not in dumped
    assert "1-bit" not in dumped
    assert "mixed" not in dumped
    assert "7.5" not in dumped
    assert "2048" not in dumped
    assert "256.5" not in dumped
    assert "max_shard_inference_ms" not in dumped
    assert "max_shard_vram_mb" not in dumped
    assert "max_concurrent_shards" not in dumped
    assert "max_total_vram_mb" not in dumped
    assert "quantization_allowlist" not in dumped
    assert "trusted_creators" not in dumped
    assert "user_editable" not in dumped
    assert "protocol_numbers" not in dumped
    assert "ghost_always" not in dumped
    assert "bad_client" not in dumped
    assert "bad_threshold" not in dumped
    assert "bad_allowlist" not in dumped
    assert "bad_creator" not in dumped
    assert "locked_policy" not in dumped
    assert "no_floor" not in dumped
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
    _refuses(conn, "bad_client", client_id="")
    _refuses(conn, "bad_client", client_id=None)
    _refuses(conn, "bad_client", client_id=1)
    _refuses(conn, "bad_client", client_id=True)
    _refuses(conn, "bad_client", client_id=False)
    _refuses(conn, "bad_client", client_id=b"client-1")
    _refuses(conn, "bad_client", client_id=_ClientName(""))
    _refuses(conn, "bad_threshold", max_shard_inference_ms=0)
    _refuses(conn, "bad_threshold", max_shard_inference_ms=-1.5)
    _refuses(conn, "bad_threshold", max_shard_inference_ms=True)
    _refuses(conn, "bad_threshold", max_shard_inference_ms="7.5")
    _refuses(conn, "bad_threshold", max_shard_vram_mb=0)
    _refuses(conn, "bad_threshold", max_shard_vram_mb=False)
    _refuses(conn, "bad_threshold", max_shard_vram_mb="128")
    _refuses(conn, "bad_threshold", max_total_vram_mb=-0.1)
    _refuses(conn, "bad_threshold", max_total_vram_mb=True)
    _refuses(conn, "bad_threshold", max_total_vram_mb=None)
    _refuses(conn, "bad_threshold", max_concurrent_shards=0)
    _refuses(conn, "bad_threshold", max_concurrent_shards=-3)
    _refuses(conn, "bad_threshold", max_concurrent_shards=3.0)
    _refuses(conn, "bad_threshold", max_concurrent_shards=True)
    _refuses(conn, "bad_threshold", max_concurrent_shards="3")
    _refuses(conn, "bad_allowlist", quantization_allowlist=("fp16",))
    _refuses(conn, "bad_allowlist", quantization_allowlist=["FP16"])
    _refuses(conn, "bad_allowlist", quantization_allowlist=["1bit"])
    _refuses(conn, "bad_allowlist", quantization_allowlist=["fp16", "fp16"])
    _refuses(conn, "bad_allowlist", quantization_allowlist=["fp32", "nope"])
    _refuses(conn, "bad_allowlist", quantization_allowlist=None)
    _refuses(conn, "bad_creator", trusted_creators="creator-a")
    _refuses(conn, "bad_creator", trusted_creators=[""])
    _refuses(conn, "bad_creator", trusted_creators=["a", "a"])
    _refuses(conn, "bad_creator", trusted_creators=[None])
    _refuses(conn, "bad_creator", trusted_creators=["ok", 1])
    _refuses(conn, "dishonest_claim", user_editable=1)
    _refuses(conn, "dishonest_claim", protocol_numbers="no")
    _refuses(conn, "dishonest_claim", ghost_always=None)
    _refuses(conn, "dishonest_claim", holds_sol=0)
    _refuses(conn, "dishonest_claim", writes_balance="false")
    _refuses(conn, "dishonest_claim", routes_sol=[])
    _refuses(conn, "locked_policy", user_editable=False)
    _refuses(conn, "no_floor", ghost_always=False)
    _refuses(conn, "protocol_numbers", protocol_numbers=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "bad_client", client_id="", holds_sol=True)
    _refuses(conn, "bad_threshold", max_shard_inference_ms=0, quantization_allowlist=None)
    _refuses(conn, "dishonest_claim", user_editable="policy-secret")
    _refuses(conn, "locked_policy", user_editable=False, ghost_always=False)


def test_a_policy_records_the_client_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_local_render_policy"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_local_render_policy)")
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
        max_shard_inference_ms=9,
        max_shard_vram_mb=256.5,
        max_concurrent_shards=40,
        max_total_vram_mb=1024.0,
        user_editable=True,
        protocol_numbers=False,
        ghost_always=True,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_local_render_policy(
        conn,
        client_id="client-1",
        max_shard_inference_ms=7.5,
        max_shard_vram_mb=128,
        max_concurrent_shards=3,
        max_total_vram_mb=2048,
        quantization_allowlist=["fp16", "int8", "1-bit"],
        trusted_creators=["creator-a"],
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_threshold_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    for inference, vram, concurrent, total in (
        (7.5, 128, 3, 2048),
        (9, 256.5, 40, 1024.0),
        (1, 1, 1, 1),
        (4.0, 512, 40, 8192),
    ):
        again = _store(
            conn,
            max_shard_inference_ms=inference,
            max_shard_vram_mb=vram,
            max_concurrent_shards=concurrent,
            max_total_vram_mb=total,
        )
        _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_an_allowlist_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn, quantization_allowlist=["fp16", "int8", "1-bit"])
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    full = [
        "fp32",
        "fp16",
        "bf16",
        "int8",
        "int4",
        "ternary",
        "1-bit",
        "mixed",
    ]
    for allow in ([], ["fp16"], full, ["int4", "ternary"]):
        again = _store(conn, quantization_allowlist=allow)
        _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_creator_list_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn, trusted_creators=["creator-a"])
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    for creators in (
        ["creator-a"],
        [],
        ["alpha", "beta"],
        [" "],
        ["policy-secret"],
        ["policy-unstored"],
    ):
        again = _store(conn, trusted_creators=creators)
        _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_an_empty_allowlist_and_empty_creators_still_record_only_the_client() -> None:
    conn = _private()
    created = _store(
        conn,
        quantization_allowlist=[],
        trusted_creators=[],
        max_shard_inference_ms=9,
    )
    _quiet(created)
    assert _rows(conn) == [PAIR]
    _stays_off(_dump(conn))


def test_a_false_protocol_numbers_bit_does_not_change_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        protocol_numbers=False,
        user_editable=True,
        ghost_always=True,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_the_clients_are_different_rows() -> None:
    conn = _private()
    pair = _store(conn, trusted_creators=["creator-b"])
    _quiet(pair)
    blank = _store(conn, client_id=" ", trusted_creators=["policy-secret"])
    _quiet(blank, client_id=" ")
    lead = _store(
        conn,
        client_id=" client-1",
        quantization_allowlist=["bf16", "mixed"],
    )
    _quiet(lead, client_id=" client-1")
    other = _store(
        conn,
        client_id="client-2",
        max_concurrent_shards=40,
        trusted_creators=["alpha"],
    )
    _quiet(other, client_id="client-2")
    marked = _store(conn, client_id="CLIENT-1", max_shard_vram_mb=256.5)
    _quiet(marked, client_id="CLIENT-1")
    again = _store(conn, protocol_numbers=False, holds_sol=False)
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
    original = live.check_local_render_policy
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_local_render_policy = other
    try:
        created = _store(conn)
    finally:
        live.check_local_render_policy = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_local_render_policy_writes_nothing() -> None:
    original = live.check_local_render_policy
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "render_decision"
        return result

    live.check_local_render_policy = other
    try:
        created = _store(conn)
    finally:
        live.check_local_render_policy = original
    assert created["kind"] == "render_decision"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_local_render_policy
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_local_render_policy = missing
    try:
        created = _store(conn)
    finally:
        live.check_local_render_policy = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_local_render_policy
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_local_render_policy = noisy
    try:
        created = _store(conn)
    finally:
        live.check_local_render_policy = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_local_render_policy
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_local_render_policy = missing
    try:
        created = _store(conn)
    finally:
        live.check_local_render_policy = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_local_render_policy
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_local_render_policy = noisy
    try:
        created = _store(conn)
    finally:
        live.check_local_render_policy = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_local_render_policy

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_local_render_policy = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_local_render_policy = original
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
        result["kind"] = _KindName("local_render_policy")

    _swap(conn, marked)


def test_a_missing_client_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["client_id"]

    _swap(conn, missing)


def test_an_empty_client_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["client_id"] = ""

    _swap(conn, empty)


def test_a_client_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["client_id"] = 1

    _swap(conn, marked)


def test_a_returned_client_subclass_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["client_id"] = _ClientName("client-1")

    _swap(conn, marked)


def test_a_string_subclass_client_is_history_rewrite() -> None:
    conn = _private()
    _refuses(conn, "history_rewrite", client_id=_ClientName("client-1"))
    assert _tables(conn) == []


def test_a_missing_protocol_enforced_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["protocol_enforced"]

    _swap(conn, missing)


def test_a_true_protocol_enforced_bit_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["protocol_enforced"] = True

    _swap(conn, marked)


def test_a_protocol_enforced_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["protocol_enforced"] = 0

    _swap(conn, noisy)


def test_a_true_balance_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["balance"] = True

    _swap(conn, funded)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "max_shard_inference_ms",
        "max_shard_vram_mb",
        "max_concurrent_shards",
        "max_total_vram_mb",
        "quantization_allowlist",
        "trusted_creators",
        "user_editable",
        "protocol_numbers",
        "ghost_always",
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
        result["max_shard_inference_ms"] = 0

    _swap(conn, noisy)


def test_a_threshold_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["max_shard_inference_ms"] = 7.5

    _swap(conn, marked)


def test_an_allowlist_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["quantization_allowlist"] = ["fp16"]

    _swap(conn, marked)


def test_a_creator_list_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["trusted_creators"] = ["policy-secret"]

    _swap(conn, marked)


def test_a_missing_inference_threshold_still_records_the_row() -> None:
    original = live.check_local_render_policy
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("max_shard_inference_ms", None)
        return result

    live.check_local_render_policy = missing
    try:
        created = _store(conn, max_shard_inference_ms=9)
    finally:
        live.check_local_render_policy = original
    assert "max_shard_inference_ms" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "7.5" not in _dump(conn)


def test_a_missing_vram_threshold_still_records_the_row() -> None:
    original = live.check_local_render_policy
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("max_shard_vram_mb", None)
        return result

    live.check_local_render_policy = missing
    try:
        created = _store(conn, max_shard_vram_mb=256.5)
    finally:
        live.check_local_render_policy = original
    assert "max_shard_vram_mb" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "256.5" not in _dump(conn)


def test_a_missing_concurrent_threshold_still_records_the_row() -> None:
    original = live.check_local_render_policy
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("max_concurrent_shards", None)
        return result

    live.check_local_render_policy = missing
    try:
        created = _store(conn, max_concurrent_shards=40)
    finally:
        live.check_local_render_policy = original
    assert "max_concurrent_shards" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]


def test_a_missing_total_threshold_still_records_the_row() -> None:
    original = live.check_local_render_policy
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("max_total_vram_mb", None)
        return result

    live.check_local_render_policy = missing
    try:
        created = _store(conn, max_total_vram_mb=8192)
    finally:
        live.check_local_render_policy = original
    assert "max_total_vram_mb" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "8192" not in _dump(conn)


def test_a_missing_allowlist_still_records_the_row() -> None:
    original = live.check_local_render_policy
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("quantization_allowlist", None)
        return result

    live.check_local_render_policy = missing
    try:
        created = _store(conn, quantization_allowlist=["fp32", "bf16"])
    finally:
        live.check_local_render_policy = original
    assert "quantization_allowlist" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "fp32" not in _dump(conn)


def test_a_missing_creator_list_still_records_the_row() -> None:
    original = live.check_local_render_policy
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("trusted_creators", None)
        return result

    live.check_local_render_policy = missing
    try:
        created = _store(conn, trusted_creators=["policy-secret"])
    finally:
        live.check_local_render_policy = original
    assert "trusted_creators" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "policy-secret" not in _dump(conn)


def test_a_missing_user_editable_bit_still_records_the_row() -> None:
    original = live.check_local_render_policy
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("user_editable", None)
        return result

    live.check_local_render_policy = missing
    try:
        created = _store(conn)
    finally:
        live.check_local_render_policy = original
    assert "user_editable" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]


def test_a_missing_protocol_numbers_bit_still_records_the_row() -> None:
    original = live.check_local_render_policy
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("protocol_numbers", None)
        return result

    live.check_local_render_policy = missing
    try:
        created = _store(conn, protocol_numbers=False)
    finally:
        live.check_local_render_policy = original
    assert "protocol_numbers" not in created
    _quiet(created)
    assert _rows(conn) == [PAIR]
    assert "protocol_numbers" not in _dump(conn)


def test_a_missing_ghost_always_bit_still_records_the_row() -> None:
    original = live.check_local_render_policy
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("ghost_always", None)
        return result

    live.check_local_render_policy = missing
    try:
        created = _store(conn, client_id="client-2", ghost_always=True)
    finally:
        live.check_local_render_policy = original
    assert "ghost_always" not in created
    _quiet(created, client_id="client-2")
    assert _rows(conn) == [OTHER]
    assert "ghost_always" not in _dump(conn)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_local_render_policy
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["max_shard_inference_ms"] = False
        result["max_shard_vram_mb"] = False
        result["max_concurrent_shards"] = False
        result["max_total_vram_mb"] = False
        result["quantization_allowlist"] = False
        result["trusted_creators"] = False
        result["user_editable"] = False
        result["protocol_numbers"] = False
        result["ghost_always"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_local_render_policy = marked
    try:
        created = _store(
            conn,
            trusted_creators=["policy-secret"],
            quantization_allowlist=["fp16", "int8"],
            max_shard_inference_ms=9,
        )
    finally:
        live.check_local_render_policy = original
    assert created["max_shard_inference_ms"] is False
    assert created["quantization_allowlist"] is False
    assert created["trusted_creators"] is False
    assert created["user_editable"] is False
    assert created["ghost_always"] is False
    assert created["client_id"] == "client-1"
    assert created["protocol_enforced"] is False
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    assert "policy-secret" not in dumped
    assert "fp16" not in dumped
    assert "max_shard_inference_ms" not in dumped
    assert "trusted_creators" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_local_render_policy (
            kind, client_id, protocol_enforced, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_policy_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PAIR)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, max_shard_inference_ms=9, trusted_creators=["policy-secret"])
    _quiet(again)
    omitted = live.store_local_render_policy(
        conn,
        client_id="client-1",
        max_shard_inference_ms=7.5,
        max_shard_vram_mb=128,
        max_concurrent_shards=3,
        max_total_vram_mb=2048,
        quantization_allowlist=[],
        trusted_creators=["policy-unstored"],
    )
    _quiet(omitted)
    explicit = _store(
        conn,
        quantization_allowlist=["mixed"],
        max_concurrent_shards=40,
        routes_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_planted_protocol_enforced_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "local_render_policy",
        "client-1",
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
        "local_render_policy",
        "client-1",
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


def test_a_whitespace_client_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, client_id=" ", trusted_creators=["policy-secret"])
    _quiet(created, client_id=" ")
    again = _store(conn, client_id=" ", holds_sol=False)
    _quiet(again, client_id=" ")
    assert _rows(conn) == [BLANK, PAIR]
    _stays_off(_dump(conn))


def test_a_spaced_client_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(
        conn,
        client_id=" client-1",
        quantization_allowlist=["int4"],
    )
    _quiet(created, client_id=" client-1")
    again = _store(conn, client_id=" client-1", routes_sol=False)
    _quiet(again, client_id=" client-1")
    assert _rows(conn) == [LEAD, PAIR]
    _stays_off(_dump(conn))


def test_a_different_client_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(
        conn,
        client_id="client-2",
        trusted_creators=["policy-unstored"],
        max_total_vram_mb=8192,
    )
    _quiet(created, client_id="client-2")
    again = _store(
        conn,
        client_id="client-2",
        quantization_allowlist=[],
        trusted_creators=[],
        max_shard_inference_ms=4.0,
    )
    _quiet(again, client_id="client-2")
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_case_different_client_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, client_id="CLIENT-1", max_shard_vram_mb=512)
    _quiet(created, client_id="CLIENT-1")
    again = _store(conn, client_id="CLIENT-1", protocol_numbers=False)
    _quiet(again, client_id="CLIENT-1")
    assert _rows(conn) == [CASE, PAIR]
    _stays_off(_dump(conn))


def test_a_returned_client_is_the_row() -> None:
    original = live.check_local_render_policy
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["client_id"] = "client-2"
        return result

    live.check_local_render_policy = marked
    try:
        seen = _store(conn, trusted_creators=["policy-secret"], max_shard_inference_ms=9)
        _quiet(seen, client_id="client-2")
    finally:
        live.check_local_render_policy = original
    assert _rows(conn) == [OTHER]
    _stays_off(_dump(conn))


def test_a_subclass_allowlist_stays_off_the_row() -> None:
    conn = _private()
    created = _store(
        conn,
        quantization_allowlist=_AllowList(["fp16", "int8", "1-bit"]),
    )
    _quiet(created)
    again = _store(conn, quantization_allowlist=_AllowList(["mixed"]))
    _quiet(again)
    assert _rows(conn) == [PAIR]
    _stays_off(_dump(conn))


def test_a_subclass_creator_stays_off_the_row() -> None:
    conn = _private()
    created = _store(conn, trusted_creators=[_PrintName("policy-subclass-print")])
    _quiet(created)
    again = _store(conn, trusted_creators=[_PrintName("policy-secret")])
    _quiet(again)
    assert _rows(conn) == [PAIR]
    _stays_off(_dump(conn))


def test_a_subclass_threshold_stays_off_the_row() -> None:
    conn = _private()
    created = _store(
        conn,
        max_shard_inference_ms=_Millis(7.5),
        max_shard_vram_mb=_Millis(256.5),
        max_concurrent_shards=_Count(40),
        max_total_vram_mb=_Millis(8192),
    )
    _quiet(created)
    again = _store(conn, max_shard_inference_ms=_Millis(4.0))
    _quiet(again)
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "8192" not in dumped
    assert "40" not in dumped


def test_a_leaked_threshold_stays_off_the_row() -> None:
    original = live.check_local_render_policy
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "policy-secret"
        result["note"] = "policy-unstored"
        result["max_shard_inference_ms"] = False
        result["max_shard_vram_mb"] = False
        result["max_concurrent_shards"] = False
        result["max_total_vram_mb"] = False
        result["quantization_allowlist"] = False
        result["trusted_creators"] = False
        result["user_editable"] = False
        result["protocol_numbers"] = False
        result["ghost_always"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_local_render_policy = leaked
    try:
        created = _store(conn, trusted_creators=["policy-subclass-print"])
        other = _store(
            conn,
            client_id="client-2",
            trusted_creators=["policy-secret"],
            quantization_allowlist=["fp32"],
        )
    finally:
        live.check_local_render_policy = original
    assert created["kind"] == "local_render_policy"
    assert created["client_id"] == "client-1"
    assert created["protocol_enforced"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["client_id"] == "client-2"
    assert other["stored"] is False
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "local_render_policy" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_local_render_policy SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_local_render_policy")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_threshold_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_local_render_policy(  # type: ignore[call-arg]
            conn,
            client_id="client-1",
            max_shard_inference_ms=7.5,
            max_shard_vram_mb=128,
            max_concurrent_shards=3,
            max_total_vram_mb=2048,
            quantization_allowlist=[],
            trusted_creators=[],
            body="policy-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_local_render_policy(conn, "client-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_local_render_policy(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
