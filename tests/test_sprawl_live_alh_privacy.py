"""An ALH privacy claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_alh_privacy as privacy_check  # noqa: E402
import sprawl_live_alh_privacy as live  # noqa: E402


class _BundleName(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "bundle_id",
    "surveillance",
    "readable",
]

PAIR = (
    "alh_privacy",
    "bundle-1",
    0,
    1,
)
BLANK = (
    "alh_privacy",
    " ",
    0,
    1,
)
LEAD = (
    "alh_privacy",
    " bundle-1",
    0,
    1,
)
OTHER = (
    "alh_privacy",
    "bundle-2",
    0,
    1,
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "bundle_id": "bundle-1",
        "scoped_input": True,
        "signals_auditable": True,
        "identity_signal": False,
        "identity_approved": False,
        "signed": True,
        "identity_recorded": True,
        "fallback_present": True,
        "bypass_node": False,
        "bypass_relay": False,
        "bypass_retention": False,
        "bypass_client": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-alh-privacy-")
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
    return live.store_alh_privacy(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, bundle_id, surveillance, readable
            FROM live_alh_privacy
            ORDER BY bundle_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except privacy_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    bundle_id: str = "bundle-1",
) -> None:
    assert result == {
        "kind": "alh_privacy",
        "readable": True,
        "stored": False,
        "surveillance": False,
        "bundle_id": bundle_id,
    }
    assert type(result["bundle_id"]) is str
    assert "scoped_input" not in result
    assert "signals_auditable" not in result
    assert "identity_signal" not in result
    assert "identity_approved" not in result
    assert "signed" not in result
    assert "identity_recorded" not in result
    assert "fallback_present" not in result
    assert "bypass_node" not in result
    assert "bypass_relay" not in result
    assert "bypass_retention" not in result
    assert "bypass_client" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "privacy-secret" not in rendered
    assert "privacy-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "privacy-secret" not in dumped
    assert "privacy-unstored" not in dumped
    assert "scoped_input" not in dumped
    assert "signals_auditable" not in dumped
    assert "identity_signal" not in dumped
    assert "identity_approved" not in dumped
    assert "identity_recorded" not in dumped
    assert "fallback_present" not in dumped
    assert "bypass_node" not in dumped
    assert "bypass_relay" not in dumped
    assert "bypass_retention" not in dumped
    assert "bypass_client" not in dumped
    assert "bad_bundle" not in dumped
    assert "unscoped" not in dumped
    assert "hidden_signals" not in dumped
    assert "unsigned" not in dumped
    assert "unrecorded" not in dumped
    assert "no_fallback" not in dumped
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
    _refuses(conn, "unscoped", scoped_input=False)
    _refuses(conn, "hidden_signals", signals_auditable=False)
    _refuses(
        conn,
        "identity_signal",
        identity_signal=True,
        identity_approved=False,
    )
    _refuses(conn, "unsigned", signed=False)
    _refuses(conn, "unrecorded", identity_recorded=False)
    _refuses(conn, "no_fallback", fallback_present=False)
    _refuses(conn, "bypass_node", bypass_node=True)
    _refuses(conn, "bypass_relay", bypass_relay=True)
    _refuses(conn, "bypass_retention", bypass_retention=True)
    _refuses(conn, "bypass_client", bypass_client=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", signed=1)
    _refuses(conn, "dishonest_claim", signed=None)
    _refuses(conn, "dishonest_claim", signed="privacy-secret")
    _refuses(conn, "dishonest_claim", scoped_input=0)
    _refuses(conn, "dishonest_claim", scoped_input="yes")
    _refuses(conn, "dishonest_claim", signals_auditable=1)
    _refuses(conn, "dishonest_claim", identity_signal="privacy-unstored")
    _refuses(conn, "dishonest_claim", identity_approved=1)
    _refuses(conn, "dishonest_claim", identity_recorded=0)
    _refuses(conn, "dishonest_claim", fallback_present="no")
    _refuses(conn, "dishonest_claim", bypass_node=1)
    _refuses(conn, "dishonest_claim", bypass_relay="privacy-secret")
    _refuses(conn, "dishonest_claim", bypass_retention=0)
    _refuses(conn, "dishonest_claim", bypass_client="privacy-unstored")
    _refuses(conn, "dishonest_claim", holds_sol=0)
    _refuses(conn, "dishonest_claim", holds_sol="no")
    _refuses(conn, "dishonest_claim", writes_balance="privacy-unstored")
    _refuses(conn, "dishonest_claim", routes_sol="privacy-secret")
    _refuses(conn, "unscoped", scoped_input=False, holds_sol=True)
    _refuses(conn, "hidden_signals", signals_auditable=False, holds_sol=True)
    _refuses(
        conn,
        "identity_signal",
        identity_signal=True,
        identity_approved=False,
        holds_sol=True,
    )
    _refuses(conn, "unsigned", signed=False, holds_sol=True)
    _refuses(conn, "unrecorded", identity_recorded=False, routes_sol=True)
    _refuses(conn, "no_fallback", fallback_present=False, writes_balance=True)
    _refuses(conn, "bypass_node", bypass_node=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "bad_bundle", bundle_id="", scoped_input=False)
    _refuses(conn, "dishonest_claim", signed="privacy-secret", scoped_input=False)
    _refuses(conn, "history_rewrite", bundle_id=_BundleName("bundle-1"))


def test_a_claim_records_the_privacy_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_alh_privacy"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_alh_privacy)")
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
        assert "signal" not in lowered
        assert "scoped" not in lowered
        assert "bypass" not in lowered
        assert "fallback" not in lowered
        assert "identity" not in lowered
        assert "approved" not in lowered
        assert "signed" not in lowered
    assert _rows(conn) == [PAIR]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        scoped_input=True,
        signals_auditable=True,
        identity_signal=False,
        identity_approved=False,
        signed=True,
        identity_recorded=True,
        fallback_present=True,
        bypass_node=False,
        bypass_relay=False,
        bypass_retention=False,
        bypass_client=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_alh_privacy(conn, bundle_id="bundle-1")
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_an_approved_identity_signal_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn, identity_signal=True, identity_approved=True)
    _quiet(created)
    again = _store(conn, identity_signal=False, identity_approved=False)
    _quiet(again)
    assert "identity_signal" not in again
    assert "identity_approved" not in again
    assert _rows(conn) == [PAIR]
    _stays_off(_dump(conn))


def test_a_false_flag_does_not_change_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        identity_signal=False,
        identity_approved=True,
        bypass_node=False,
        bypass_relay=False,
        bypass_retention=False,
        bypass_client=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_the_bundles_are_different_rows() -> None:
    conn = _private()
    pair = _store(conn)
    _quiet(pair)
    blank = _store(conn, bundle_id=" ")
    _quiet(blank, bundle_id=" ")
    lead = _store(conn, bundle_id=" bundle-1")
    _quiet(lead, bundle_id=" bundle-1")
    other = _store(
        conn,
        bundle_id="bundle-2",
        identity_signal=True,
        identity_approved=True,
    )
    _quiet(other, bundle_id="bundle-2")
    again = _store(conn, identity_approved=True, holds_sol=False)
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
    original = live.check_alh_privacy
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_alh_privacy = other
    try:
        created = _store(conn)
    finally:
        live.check_alh_privacy = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_alh_privacy_writes_nothing() -> None:
    original = live.check_alh_privacy
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "alh_revocation"
        return result

    live.check_alh_privacy = other
    try:
        created = _store(conn)
    finally:
        live.check_alh_privacy = original
    assert created["kind"] == "alh_revocation"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_alh_privacy
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_alh_privacy = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_privacy = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_alh_privacy
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_alh_privacy = noisy
    try:
        created = _store(conn)
    finally:
        live.check_alh_privacy = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_alh_privacy
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_alh_privacy = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_privacy = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_alh_privacy
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_alh_privacy = noisy
    try:
        created = _store(conn)
    finally:
        live.check_alh_privacy = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_alh_privacy

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_alh_privacy = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_alh_privacy = original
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
        result["kind"] = _KindName("alh_privacy")

    _swap(conn, marked)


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


def test_a_missing_surveillance_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["surveillance"]

    _swap(conn, missing)


def test_a_true_surveillance_bit_is_history_rewrite() -> None:
    conn = _private()

    def watching(result: dict[str, object]) -> None:
        result["surveillance"] = True

    _swap(conn, watching)


def test_a_surveillance_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["surveillance"] = 0

    _swap(conn, noisy)


def test_a_true_balance_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["balance"] = True

    _swap(conn, funded)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "scoped_input",
        "signals_auditable",
        "identity_signal",
        "identity_approved",
        "signed",
        "identity_recorded",
        "fallback_present",
        "bypass_node",
        "bypass_relay",
        "bypass_retention",
        "bypass_client",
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
        result["scoped_input"] = 0

    _swap(conn, noisy)


def test_a_missing_scoped_input_still_records_the_row() -> None:
    original = live.check_alh_privacy
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("scoped_input", None)
        return result

    live.check_alh_privacy = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_privacy = original
    assert "scoped_input" not in created
    assert created["kind"] == "alh_privacy"
    assert created["bundle_id"] == "bundle-1"
    assert created["surveillance"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    assert "scoped_input" not in _dump(conn)


def test_a_missing_identity_signal_still_records_the_row() -> None:
    original = live.check_alh_privacy
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("identity_signal", None)
        return result

    live.check_alh_privacy = missing
    try:
        created = _store(
            conn,
            identity_signal=True,
            identity_approved=True,
        )
    finally:
        live.check_alh_privacy = original
    assert "identity_signal" not in created
    assert created["bundle_id"] == "bundle-1"
    assert created["surveillance"] is False
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    assert "identity_signal" not in _dump(conn)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_alh_privacy (
            kind, bundle_id, surveillance, readable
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
    omitted = live.store_alh_privacy(conn, bundle_id="bundle-1")
    _quiet(omitted)
    explicit = _store(
        conn,
        identity_signal=True,
        identity_approved=True,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_a_planted_surveillance_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "alh_privacy",
        "bundle-1",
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
        "alh_privacy",
        "bundle-1",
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
    created = _store(
        conn,
        bundle_id="bundle-2",
        identity_signal=True,
        identity_approved=True,
    )
    _quiet(created, bundle_id="bundle-2")
    again = _store(
        conn,
        bundle_id="bundle-2",
        identity_signal=False,
        identity_approved=False,
        routes_sol=False,
    )
    _quiet(again, bundle_id="bundle-2")
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_returned_bundle_is_the_row() -> None:
    original = live.check_alh_privacy
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["bundle_id"] = "bundle-2"
        return result

    live.check_alh_privacy = marked
    try:
        seen = _store(conn)
        _quiet(seen, bundle_id="bundle-2")
    finally:
        live.check_alh_privacy = original
    assert _rows(conn) == [OTHER]
    _stays_off(_dump(conn))


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_alh_privacy
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "privacy-secret"
        result["note"] = "privacy-unstored"
        result["scoped_input"] = False
        result["signals_auditable"] = False
        result["identity_signal"] = False
        result["identity_approved"] = False
        result["signed"] = False
        result["identity_recorded"] = False
        result["fallback_present"] = False
        result["bypass_node"] = False
        result["bypass_relay"] = False
        result["bypass_retention"] = False
        result["bypass_client"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_alh_privacy = leaked
    try:
        created = _store(conn)
        other = _store(conn, bundle_id="bundle-2")
    finally:
        live.check_alh_privacy = original
    assert created["kind"] == "alh_privacy"
    assert created["bundle_id"] == "bundle-1"
    assert created["surveillance"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["bundle_id"] == "bundle-2"
    assert other["stored"] is False
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "alh_privacy" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_alh_privacy SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_alh_privacy")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_note_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_alh_privacy(  # type: ignore[call-arg]
            conn,
            bundle_id="bundle-1",
            body="privacy-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_alh_privacy(conn, "bundle-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_alh_privacy(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
