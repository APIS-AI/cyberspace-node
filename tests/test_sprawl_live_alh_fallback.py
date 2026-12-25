"""An ALH fallback is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_alh_fallback as fallback_check  # noqa: E402
import sprawl_live_alh_fallback as live  # noqa: E402


class _BundleName(str):
    pass


class _ModeName(str):
    pass


class _ReasonName(str):
    pass


COLUMNS = [
    "kind",
    "bundle_id",
    "fallback_mode",
    "reason",
    "deterministic",
    "readable",
]

PAIR = (
    "alh_fallback",
    "bundle-1",
    "noop",
    "no_backend",
    1,
    1,
)
BLANK = (
    "alh_fallback",
    " ",
    "noop",
    "no_backend",
    1,
    1,
)
LEAD = (
    "alh_fallback",
    " bundle-1",
    "noop",
    "no_backend",
    1,
    1,
)
OTHER = (
    "alh_fallback",
    "bundle-2",
    "noop",
    "no_backend",
    1,
    1,
)
GREY = (
    "alh_fallback",
    "bundle-1",
    "greybox",
    "no_backend",
    1,
    1,
)
REVOKED = (
    "alh_fallback",
    "bundle-1",
    "noop",
    "revoked",
    1,
    1,
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "bundle_id": "bundle-1",
        "fallback_mode": "noop",
        "reason": "no_backend",
        "declared": True,
        "improvised": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-alh-fallback-")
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
    return live.store_alh_fallback(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, bundle_id, fallback_mode, reason, deterministic, readable
            FROM live_alh_fallback
            ORDER BY bundle_id, fallback_mode, reason
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except fallback_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    bundle_id: str = "bundle-1",
    fallback_mode: str = "noop",
    reason: str = "no_backend",
) -> None:
    assert result == {
        "kind": "alh_fallback",
        "readable": True,
        "stored": False,
        "deterministic": True,
        "fallback_mode": fallback_mode,
        "reason": reason,
        "bundle_id": bundle_id,
    }
    assert type(result["deterministic"]) is bool
    assert "declared" not in result
    assert "improvised" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "fallback-secret" not in rendered
    assert "fallback-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "fallback-secret" not in dumped
    assert "fallback-unstored" not in dumped
    assert "declared" not in dumped
    assert "improvised" not in dumped
    assert "bad_fallback" not in dumped
    assert "bad_reason" not in dumped
    assert "undeclared" not in dumped
    assert "bad_bundle" not in dumped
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
    _refuses(conn, "bad_bundle", bundle_id="")
    _refuses(conn, "bad_bundle", bundle_id=None)
    _refuses(conn, "bad_bundle", bundle_id=1)
    _refuses(conn, "bad_bundle", bundle_id=True)
    _refuses(conn, "bad_bundle", bundle_id=False)
    _refuses(conn, "bad_bundle", bundle_id=b"bundle-1")
    _refuses(conn, "bad_bundle", bundle_id=_BundleName(""))
    _refuses(conn, "bad_fallback", fallback_mode="rendered")
    _refuses(conn, "bad_fallback", fallback_mode="")
    _refuses(conn, "bad_fallback", fallback_mode=None)
    _refuses(conn, "bad_fallback", fallback_mode=1)
    _refuses(conn, "bad_fallback", fallback_mode=True)
    _refuses(conn, "bad_fallback", fallback_mode=False)
    _refuses(conn, "bad_fallback", fallback_mode=b"noop")
    _refuses(conn, "bad_fallback", fallback_mode=_ModeName("rendered"))
    _refuses(conn, "bad_fallback", fallback_mode="Noop")
    _refuses(conn, "bad_fallback", fallback_mode=" noop")
    _refuses(conn, "bad_reason", reason="unknown")
    _refuses(conn, "bad_reason", reason="")
    _refuses(conn, "bad_reason", reason=None)
    _refuses(conn, "bad_reason", reason=1)
    _refuses(conn, "bad_reason", reason=True)
    _refuses(conn, "bad_reason", reason=False)
    _refuses(conn, "bad_reason", reason=b"no_backend")
    _refuses(conn, "bad_reason", reason=_ReasonName("unknown"))
    _refuses(conn, "bad_reason", reason="No_backend")
    _refuses(conn, "bad_reason", reason=" no_backend")
    _refuses(conn, "undeclared", declared=False)
    _refuses(conn, "improvised", improvised=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", declared=1)
    _refuses(conn, "dishonest_claim", declared=None)
    _refuses(conn, "dishonest_claim", declared="fallback-secret")
    _refuses(conn, "dishonest_claim", improvised=0)
    _refuses(conn, "dishonest_claim", improvised="no")
    _refuses(conn, "dishonest_claim", improvised="fallback-unstored")
    _refuses(conn, "dishonest_claim", holds_sol=0)
    _refuses(conn, "dishonest_claim", writes_balance="no")
    _refuses(conn, "dishonest_claim", routes_sol="fallback-secret")
    _refuses(conn, "undeclared", declared=False, improvised=True)
    _refuses(conn, "improvised", improvised=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "bad_fallback", fallback_mode="rendered", reason="unknown")
    _refuses(conn, "history_rewrite", bundle_id=_BundleName("bundle-1"))
    _refuses(conn, "history_rewrite", fallback_mode=_ModeName("noop"))
    _refuses(conn, "history_rewrite", reason=_ReasonName("no_backend"))


def test_a_claim_records_the_fallback_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_alh_fallback"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_alh_fallback)")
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
        assert "declare" not in lowered
        assert "improvis" not in lowered
    assert _rows(conn) == [PAIR]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        declared=True,
        improvised=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_alh_fallback(
        conn,
        bundle_id="bundle-1",
        fallback_mode="noop",
        reason="no_backend",
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_declared_fallback_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, declared=True)
    _quiet(again)
    assert "declared" not in again
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_false_improvised_bit_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, improvised=False)
    _quiet(again)
    assert "improvised" not in again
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
        declared=True,
        improvised=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_each_mode_is_its_own_row() -> None:
    conn = _private()
    for mode in ("greybox", "static_skin", "reduced", "noop", "public_safe"):
        created = _store(conn, fallback_mode=mode)
        _quiet(created, fallback_mode=mode)
        again = _store(conn, fallback_mode=mode, declared=True, improvised=False)
        _quiet(again, fallback_mode=mode)
    assert _rows(conn) == [
        (
            "alh_fallback",
            "bundle-1",
            "greybox",
            "no_backend",
            1,
            1,
        ),
        (
            "alh_fallback",
            "bundle-1",
            "noop",
            "no_backend",
            1,
            1,
        ),
        (
            "alh_fallback",
            "bundle-1",
            "public_safe",
            "no_backend",
            1,
            1,
        ),
        (
            "alh_fallback",
            "bundle-1",
            "reduced",
            "no_backend",
            1,
            1,
        ),
        (
            "alh_fallback",
            "bundle-1",
            "static_skin",
            "no_backend",
            1,
            1,
        ),
    ]
    _stays_off(_dump(conn))


def test_each_reason_is_its_own_row() -> None:
    conn = _private()
    for reason in (
        "no_backend",
        "revoked",
        "budget",
        "verification",
        "policy",
        "lower_trust",
    ):
        created = _store(conn, reason=reason)
        _quiet(created, reason=reason)
        again = _store(conn, reason=reason, holds_sol=False, routes_sol=False)
        _quiet(again, reason=reason)
    assert _rows(conn) == [
        (
            "alh_fallback",
            "bundle-1",
            "noop",
            "budget",
            1,
            1,
        ),
        (
            "alh_fallback",
            "bundle-1",
            "noop",
            "lower_trust",
            1,
            1,
        ),
        (
            "alh_fallback",
            "bundle-1",
            "noop",
            "no_backend",
            1,
            1,
        ),
        (
            "alh_fallback",
            "bundle-1",
            "noop",
            "policy",
            1,
            1,
        ),
        (
            "alh_fallback",
            "bundle-1",
            "noop",
            "revoked",
            1,
            1,
        ),
        (
            "alh_fallback",
            "bundle-1",
            "noop",
            "verification",
            1,
            1,
        ),
    ]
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
    again = _store(conn, declared=True, improvised=False, holds_sol=False)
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
    original = live.check_alh_fallback
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_alh_fallback = other
    try:
        created = _store(conn)
    finally:
        live.check_alh_fallback = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_alh_fallback_writes_nothing() -> None:
    original = live.check_alh_fallback
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "alh_input_scope"
        return result

    live.check_alh_fallback = other
    try:
        created = _store(conn)
    finally:
        live.check_alh_fallback = original
    assert created["kind"] == "alh_input_scope"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_alh_fallback
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_alh_fallback = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_fallback = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_alh_fallback
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_alh_fallback = noisy
    try:
        created = _store(conn)
    finally:
        live.check_alh_fallback = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_alh_fallback
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_alh_fallback = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_fallback = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_alh_fallback
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_alh_fallback = noisy
    try:
        created = _store(conn)
    finally:
        live.check_alh_fallback = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_alh_fallback

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_alh_fallback = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_alh_fallback = original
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


def test_a_missing_mode_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["fallback_mode"]

    _swap(conn, missing)


def test_a_mode_that_is_not_a_member_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["fallback_mode"] = "rendered"

    _swap(conn, other)


def test_a_mode_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("noop",), b"noop", _ModeName("noop")):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["fallback_mode"] = value

        _swap(conn, noisy)


def test_a_missing_reason_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["reason"]

    _swap(conn, missing)


def test_a_reason_that_is_not_a_member_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["reason"] = "unknown"

    _swap(conn, other)


def test_a_reason_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("no_backend",), b"no_backend", _ReasonName("no_backend")):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["reason"] = value

        _swap(conn, noisy)


def test_a_missing_deterministic_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["deterministic"]

    _swap(conn, missing)


def test_a_deterministic_bit_that_is_false_is_history_rewrite() -> None:
    conn = _private()

    def quiet(result: dict[str, object]) -> None:
        result["deterministic"] = False

    _swap(conn, quiet)


def test_a_deterministic_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["deterministic"] = 1

    _swap(conn, noisy)


def test_a_true_balance_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["balance"] = True

    _swap(conn, funded)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "declared",
        "improvised",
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
        result["improvised"] = 0

    _swap(conn, noisy)


def test_a_missing_declaration_still_records_the_row() -> None:
    original = live.check_alh_fallback
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("declared", None)
        return result

    live.check_alh_fallback = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_fallback = original
    assert "declared" not in created
    assert created["kind"] == "alh_fallback"
    assert created["bundle_id"] == "bundle-1"
    assert created["fallback_mode"] == "noop"
    assert created["reason"] == "no_backend"
    assert created["deterministic"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    assert "declared" not in _dump(conn)


def test_a_missing_improvised_bit_still_records_the_row() -> None:
    original = live.check_alh_fallback
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("improvised", None)
        return result

    live.check_alh_fallback = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_fallback = original
    assert "improvised" not in created
    assert created["deterministic"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    assert "improvised" not in _dump(conn)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_alh_fallback (
            kind, bundle_id, fallback_mode, reason, deterministic, readable
        ) VALUES (?, ?, ?, ?, ?, ?)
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
    omitted = live.store_alh_fallback(
        conn,
        bundle_id="bundle-1",
        fallback_mode="noop",
        reason="no_backend",
    )
    _quiet(omitted)
    explicit = _store(conn, declared=True, improvised=False, holds_sol=False)
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "alh_fallback",
        "bundle-1",
        "noop",
        "no_backend",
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


def test_a_planted_deterministic_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "alh_fallback",
        "bundle-1",
        "noop",
        "no_backend",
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
    created = _store(conn, bundle_id="bundle-2", declared=True)
    _quiet(created, bundle_id="bundle-2")
    again = _store(
        conn,
        bundle_id="bundle-2",
        improvised=False,
        holds_sol=False,
    )
    _quiet(again, bundle_id="bundle-2")
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_different_mode_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, fallback_mode="greybox")
    _quiet(created, fallback_mode="greybox")
    again = _store(conn, fallback_mode="greybox", declared=True, improvised=False)
    _quiet(again, fallback_mode="greybox")
    assert _rows(conn) == [GREY, PAIR]
    _stays_off(_dump(conn))


def test_a_different_reason_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, reason="revoked")
    _quiet(created, reason="revoked")
    again = _store(conn, reason="revoked", holds_sol=False, routes_sol=False)
    _quiet(again, reason="revoked")
    assert _rows(conn) == [PAIR, REVOKED]
    _stays_off(_dump(conn))


def test_a_returned_mode_is_the_row() -> None:
    original = live.check_alh_fallback
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["fallback_mode"] = "greybox"
        return result

    live.check_alh_fallback = marked
    try:
        seen = _store(conn)
        _quiet(seen, fallback_mode="greybox")
    finally:
        live.check_alh_fallback = original
    assert _rows(conn) == [GREY]
    _stays_off(_dump(conn))


def test_a_returned_reason_is_the_row() -> None:
    original = live.check_alh_fallback
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["reason"] = "revoked"
        return result

    live.check_alh_fallback = marked
    try:
        seen = _store(conn)
        _quiet(seen, reason="revoked")
    finally:
        live.check_alh_fallback = original
    assert _rows(conn) == [REVOKED]
    _stays_off(_dump(conn))


def test_a_returned_bundle_is_the_row() -> None:
    original = live.check_alh_fallback
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["bundle_id"] = "bundle-2"
        return result

    live.check_alh_fallback = marked
    try:
        seen = _store(conn)
        _quiet(seen, bundle_id="bundle-2")
    finally:
        live.check_alh_fallback = original
    assert _rows(conn) == [OTHER]
    _stays_off(_dump(conn))


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_alh_fallback
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "fallback-secret"
        result["note"] = "fallback-unstored"
        result["declared"] = False
        result["improvised"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_alh_fallback = leaked
    try:
        created = _store(conn)
        other = _store(conn, bundle_id="bundle-2")
    finally:
        live.check_alh_fallback = original
    assert created["kind"] == "alh_fallback"
    assert created["bundle_id"] == "bundle-1"
    assert created["fallback_mode"] == "noop"
    assert created["reason"] == "no_backend"
    assert created["deterministic"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["bundle_id"] == "bundle-2"
    assert other["stored"] is False
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "alh_fallback" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_alh_fallback SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_alh_fallback")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_note_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_alh_fallback(  # type: ignore[call-arg]
            conn,
            bundle_id="bundle-1",
            fallback_mode="noop",
            reason="no_backend",
            body="fallback-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_alh_fallback(conn, "bundle-1", "noop", "no_backend")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_alh_fallback(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
