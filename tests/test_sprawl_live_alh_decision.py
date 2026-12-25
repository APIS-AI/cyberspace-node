"""An ALH decision is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_alh_decision as decision_check  # noqa: E402
import sprawl_live_alh_decision as live  # noqa: E402


class _BundleName(str):
    pass


class _StateName(str):
    pass


COLUMNS = [
    "kind",
    "bundle_id",
    "state",
    "readable",
]

STATES = (
    "accepted_native",
    "accepted_translated",
    "accepted_portable_fallback",
    "accepted_declared_fallback",
    "rejected_revoked",
    "rejected_untrusted",
    "rejected_input_scope",
    "rejected_budget",
    "rejected_backend_invalid",
    "rejected_policy",
)

PAIR = (
    "alh_decision",
    "bundle-1",
    "accepted_native",
    1,
)
BLANK = (
    "alh_decision",
    " ",
    "accepted_native",
    1,
)
LEAD = (
    "alh_decision",
    " bundle-1",
    "accepted_native",
    1,
)
OTHER = (
    "alh_decision",
    "bundle-2",
    "accepted_native",
    1,
)
TRANSLATED = (
    "alh_decision",
    "bundle-1",
    "accepted_translated",
    1,
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "bundle_id": "bundle-1",
        "state": "accepted_native",
        "observable": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-alh-decision-")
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
    return live.store_alh_decision(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, bundle_id, state, readable
            FROM live_alh_decision
            ORDER BY bundle_id, state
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


def _quiet(result: dict[str, object], bundle_id: str = "bundle-1", state: str = "accepted_native") -> None:
    assert result == {
        "kind": "alh_decision",
        "readable": True,
        "stored": False,
        "state": state,
        "bundle_id": bundle_id,
    }
    assert type(result["state"]) is str
    assert "observable" not in result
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
    assert "observable" not in dumped
    assert "hidden_decision" not in dumped
    assert "bad_state" not in dumped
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
    _refuses(conn, "bad_state", state="not_a_state")
    _refuses(conn, "bad_state", state="")
    _refuses(conn, "bad_state", state=None)
    _refuses(conn, "bad_state", state=1)
    _refuses(conn, "bad_state", state=True)
    _refuses(conn, "bad_state", state=False)
    _refuses(conn, "bad_state", state=b"accepted_native")
    _refuses(conn, "bad_state", state=_StateName("not_a_state"))
    _refuses(conn, "bad_state", state="Accepted_native")
    _refuses(conn, "bad_state", state=" accepted_native")
    _refuses(conn, "bad_state", state="accepted_native ")
    _refuses(conn, "hidden_decision", observable=False)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", observable=1)
    _refuses(conn, "dishonest_claim", observable=None)
    _refuses(conn, "dishonest_claim", observable="decision-secret")
    _refuses(conn, "dishonest_claim", holds_sol=0)
    _refuses(conn, "dishonest_claim", holds_sol="no")
    _refuses(conn, "dishonest_claim", writes_balance="decision-unstored")
    _refuses(conn, "dishonest_claim", routes_sol="decision-secret")
    _refuses(conn, "hidden_decision", observable=False, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "bad_state", state="not_a_state", observable=False)
    _refuses(conn, "bad_bundle", bundle_id="", state="not_a_state")
    _refuses(conn, "history_rewrite", bundle_id=_BundleName("bundle-1"))
    _refuses(conn, "history_rewrite", state=_StateName("accepted_native"))


def test_a_claim_records_the_decision_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_alh_decision"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_alh_decision)")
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
        assert "observable" not in lowered
    assert _rows(conn) == [PAIR]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        observable=True,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_alh_decision(
        conn,
        bundle_id="bundle-1",
        state="accepted_native",
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_an_observable_decision_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, observable=True)
    _quiet(again)
    assert "observable" not in again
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
        observable=True,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_each_state_is_its_own_row() -> None:
    conn = _private()
    seen = []
    for state in STATES:
        created = _store(conn, state=state)
        _quiet(created, state=state)
        seen.append(
            (
                "alh_decision",
                "bundle-1",
                state,
                1,
            )
        )
        again = _store(conn, state=state, observable=True, holds_sol=False)
        _quiet(again, state=state)
    assert _rows(conn) == sorted(seen, key=lambda row: (row[1], row[2]))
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
    again = _store(conn, observable=True, holds_sol=False)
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
    original = live.check_alh_decision
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_alh_decision = other
    try:
        created = _store(conn)
    finally:
        live.check_alh_decision = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_alh_decision_writes_nothing() -> None:
    original = live.check_alh_decision
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "alh_budget"
        return result

    live.check_alh_decision = other
    try:
        created = _store(conn)
    finally:
        live.check_alh_decision = original
    assert created["kind"] == "alh_budget"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_alh_decision
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_alh_decision = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_decision = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_alh_decision
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_alh_decision = noisy
    try:
        created = _store(conn)
    finally:
        live.check_alh_decision = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_alh_decision
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_alh_decision = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_decision = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_alh_decision
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_alh_decision = noisy
    try:
        created = _store(conn)
    finally:
        live.check_alh_decision = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_alh_decision

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_alh_decision = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_alh_decision = original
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


def test_a_missing_state_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["state"]

    _swap(conn, missing)


def test_a_state_that_is_not_a_member_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["state"] = "not_a_state"

    _swap(conn, other)


def test_an_empty_state_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["state"] = ""

    _swap(conn, empty)


def test_a_state_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("accepted_native",), b"accepted_native", _StateName("accepted_native")):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["state"] = value

        _swap(conn, noisy)


def test_a_true_balance_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["balance"] = True

    _swap(conn, funded)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "observable",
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
        result["observable"] = 0

    _swap(conn, noisy)


def test_a_missing_observable_bit_still_records_the_row() -> None:
    original = live.check_alh_decision
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("observable", None)
        return result

    live.check_alh_decision = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_decision = original
    assert "observable" not in created
    assert created["kind"] == "alh_decision"
    assert created["bundle_id"] == "bundle-1"
    assert created["state"] == "accepted_native"
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    assert "observable" not in _dump(conn)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_alh_decision (
            kind, bundle_id, state, readable
        ) VALUES (?, ?, ?, ?)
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
    omitted = live.store_alh_decision(
        conn,
        bundle_id="bundle-1",
        state="accepted_native",
    )
    _quiet(omitted)
    explicit = _store(
        conn,
        observable=True,
        holds_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "alh_decision",
        "bundle-1",
        "accepted_native",
        0,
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
    created = _store(conn, bundle_id="bundle-2", observable=True)
    _quiet(created, bundle_id="bundle-2")
    again = _store(
        conn,
        bundle_id="bundle-2",
        holds_sol=False,
        routes_sol=False,
    )
    _quiet(again, bundle_id="bundle-2")
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_different_state_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, state="accepted_translated")
    _quiet(created, state="accepted_translated")
    again = _store(conn, state="accepted_translated", observable=True)
    _quiet(again, state="accepted_translated")
    assert _rows(conn) == [PAIR, TRANSLATED]
    _stays_off(_dump(conn))


def test_a_returned_state_is_the_row() -> None:
    original = live.check_alh_decision
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["state"] = "accepted_translated"
        return result

    live.check_alh_decision = marked
    try:
        seen = _store(conn)
        _quiet(seen, state="accepted_translated")
    finally:
        live.check_alh_decision = original
    assert _rows(conn) == [TRANSLATED]
    _stays_off(_dump(conn))


def test_a_returned_bundle_is_the_row() -> None:
    original = live.check_alh_decision
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["bundle_id"] = "bundle-2"
        return result

    live.check_alh_decision = marked
    try:
        seen = _store(conn)
        _quiet(seen, bundle_id="bundle-2")
    finally:
        live.check_alh_decision = original
    assert _rows(conn) == [OTHER]
    _stays_off(_dump(conn))


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_alh_decision
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "decision-secret"
        result["note"] = "decision-unstored"
        result["observable"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_alh_decision = leaked
    try:
        created = _store(conn)
        other = _store(conn, bundle_id="bundle-2")
    finally:
        live.check_alh_decision = original
    assert created["kind"] == "alh_decision"
    assert created["bundle_id"] == "bundle-1"
    assert created["state"] == "accepted_native"
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["bundle_id"] == "bundle-2"
    assert other["stored"] is False
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "alh_decision" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_alh_decision SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_alh_decision")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_note_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_alh_decision(  # type: ignore[call-arg]
            conn,
            bundle_id="bundle-1",
            state="accepted_native",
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
        live.store_alh_decision(conn, "bundle-1", "accepted_native")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_alh_decision(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
