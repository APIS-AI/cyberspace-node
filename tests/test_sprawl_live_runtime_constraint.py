"""A runtime constraint claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_runtime_constraint as live  # noqa: E402
import sprawl_runtime_constraint as runtime_constraint  # noqa: E402


class _Text(str):
    pass


class _KindName(str):
    pass


class _Bit(int):
    pass


COLUMNS = [
    "kind",
    "claim",
    "accepted",
    "readable",
]

STANDALONE = (
    "runtime_constraint",
    "standalone",
    1,
    1,
)

CLAIMS = (
    "headless",
    "independent_of_klaw",
    "mismatch_stops",
    "presence_gates_delivery",
    "sqlite",
    "standalone",
    "witness_does_not_block",
)

ROWS = tuple(
    ("runtime_constraint", claim, 1, 1)
    for claim in CLAIMS
)

DEFERRED = (
    "websocket",
    "heartbeat_disconnect",
    "ping_pong",
    "cross_node_relay",
    "full_dm_e2e",
    "room_acl",
    "interpreted_physics",
)

REFUSALS = (
    ("witness_blocks_delivery", "witness_not_gate"),
    ("mismatch_ignored", "mismatch_consumed"),
    ("app_logic", "push_to_plugin"),
    ("klaw_required", "not_independent"),
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-runtime-constraint-")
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


def _fields(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "claim": "standalone",
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_runtime_constraint(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, claim, accepted, readable
            FROM live_runtime_constraint
            ORDER BY claim
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except runtime_constraint.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(result: dict[str, object], claim: str = "standalone") -> None:
    assert result["accepted"] is True
    assert result["claim"] == claim
    assert type(result["claim"]) is str
    assert type(result["accepted"]) is bool
    assert "kind" not in result
    assert "readable" not in result
    assert "stored" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "internal_economy" not in result
    assert "plugin_object_semantics" not in result
    assert "fee" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "constraint-secret" not in rendered
    assert "constraint-unstored" not in rendered
    assert "constraint-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "constraint-secret" not in dumped
    assert "constraint-unstored" not in dumped
    assert "constraint-subclass-print" not in dumped
    assert "claim_missing" not in dumped
    assert "claim_unknown" not in dumped
    assert "deferred" not in dumped
    assert "witness_not_gate" not in dumped
    assert "mismatch_consumed" not in dumped
    assert "push_to_plugin" not in dumped
    assert "not_independent" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "fee" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "stored" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "claim_missing", claim="")
    _refuses(conn, "claim_missing", claim=_Text(""))
    _refuses(conn, "claim_missing", claim=None)
    _refuses(conn, "claim_missing", claim=0)
    _refuses(conn, "claim_missing", claim=True)
    _refuses(conn, "claim_missing", claim=b"standalone")
    _refuses(conn, "history_rewrite", claim=_Text("standalone"))
    _refuses(conn, "history_rewrite", claim=_Text("sqlite"))
    _refuses(conn, "deferred", claim=_Text("websocket"))
    _refuses(conn, "witness_not_gate", claim=_Text("witness_blocks_delivery"))
    _refuses(conn, "claim_unknown", claim=_Text("create_room"))
    for claim, code in REFUSALS:
        _refuses(conn, code, claim=claim)
    for claim in DEFERRED:
        _refuses(conn, "deferred", claim=claim)
    _refuses(conn, "claim_unknown", claim="Standalone")
    _refuses(conn, "claim_unknown", claim="standalone ")
    _refuses(conn, "claim_unknown", claim=" ")
    _refuses(conn, "claim_unknown", claim="runtime_constraint")


def test_a_claim_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _rows(conn) == [STANDALONE]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [STANDALONE]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_runtime_constraint)")
    ]
    assert columns == COLUMNS
    _stays_off(before)
    assert _tables(conn) == ["live_runtime_constraint"]


def test_seven_claims_are_seven_rows() -> None:
    conn = _private()
    for claim in CLAIMS:
        created = _store(conn, claim=claim)
        _claim(created, claim)
    assert _rows(conn) == list(ROWS)
    before = _dump(conn)
    changes = conn.total_changes
    for claim in CLAIMS:
        again = _store(conn, claim=claim)
        _claim(again, claim)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == list(ROWS)


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []


def test_a_string_subclass_of_an_accepted_claim_is_history_rewrite() -> None:
    conn = _private()
    _refuses(conn, "history_rewrite", claim=_Text("standalone"))
    assert _tables(conn) == []


def test_each_claim_subclass_is_history_rewrite() -> None:
    conn = _private()
    for claim in CLAIMS:
        _refuses(conn, "history_rewrite", claim=_Text(claim))
    assert _tables(conn) == []


def test_a_refusal_is_not_deferred() -> None:
    conn = _private()
    _refuses(conn, "witness_not_gate", claim="witness_blocks_delivery")
    assert _tables(conn) == []


def test_a_deferred_claim_is_not_unknown() -> None:
    conn = _private()
    _refuses(conn, "deferred", claim="websocket")
    assert _tables(conn) == []


def test_a_kind_that_is_not_runtime_constraint_writes_nothing() -> None:
    original = live.check_runtime_constraint
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "runtime_login"
        return result

    live.check_runtime_constraint = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_constraint = original
    assert created["kind"] == "runtime_login"
    assert created["claim"] == "standalone"
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_runtime_constraint
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 7
        return result

    live.check_runtime_constraint = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_constraint = original
    assert created["kind"] == 7
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(conn) == [STANDALONE]


def test_a_plain_kind_on_the_result_is_the_same_row() -> None:
    original = live.check_runtime_constraint
    conn = _private()

    def named(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "runtime_constraint"
        return result

    live.check_runtime_constraint = named
    try:
        created = _store(conn)
        again = _store(conn)
    finally:
        live.check_runtime_constraint = original
    assert created["kind"] == "runtime_constraint"
    assert type(created["kind"]) is str
    assert created["claim"] == "standalone"
    assert created["accepted"] is True
    assert again["claim"] == "standalone"
    assert _rows(conn) == [STANDALONE]


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_runtime_constraint

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_runtime_constraint = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_runtime_constraint = original
    assert _tables(conn) == []


def test_a_kind_subclass_of_runtime_constraint_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _KindName("runtime_constraint")

    _swap(conn, named)


def test_a_kind_subclass_of_another_word_writes_nothing() -> None:
    original = live.check_runtime_constraint
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("runtime_login")
        return result

    live.check_runtime_constraint = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_constraint = original
    assert created["kind"] == "runtime_login"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_runtime_constraint
    conn = _private()

    def unmarked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_runtime_constraint = unmarked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_constraint = original
    assert "stored" not in created
    assert _rows(conn) == [STANDALONE]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_runtime_constraint)")
    ]
    assert "stored" not in columns


def test_a_stored_bit_that_is_false_still_records_the_row() -> None:
    original = live.check_runtime_constraint
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = False
        return result

    live.check_runtime_constraint = marked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_constraint = original
    assert created["stored"] is False
    assert created["claim"] == "standalone"
    assert _rows(conn) == [STANDALONE]
    assert "stored" not in _dump(conn)


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_runtime_constraint
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_runtime_constraint = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_constraint = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def test_a_readable_bit_subclass_writes_nothing() -> None:
    original = live.check_runtime_constraint
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = _Bit(1)
        return result

    live.check_runtime_constraint = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_constraint = original
    assert type(created["readable"]) is not bool
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_runtime_constraint
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_runtime_constraint = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_constraint = original
    assert created["stored"] == 0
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


def test_a_missing_claim_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("claim", None)

    _swap(conn, missing)


def test_an_empty_claim_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["claim"] = ""

    _swap(conn, empty)


def test_a_claim_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["claim"] = 1

    _swap(conn, other)


def test_a_returned_claim_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["claim"] = _Text("standalone")

    _swap(conn, named)


def test_a_returned_claim_outside_the_seven_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["claim"] = "websocket"

    _swap(conn, other)


def test_changing_the_claim_to_runtime_constraint_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["claim"] = "runtime_constraint"

    _swap(conn, other)


def test_a_missing_accepted_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("accepted")

    _swap(conn, missing)


def test_an_accepted_bit_that_is_false_is_history_rewrite() -> None:
    conn = _private()

    def denied(result: dict[str, object]) -> None:
        result["accepted"] = False

    _swap(conn, denied)


def test_an_accepted_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["accepted"] = 1

    _swap(conn, noisy)


def test_an_accepted_bit_subclass_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["accepted"] = _Bit(1)

    _swap(conn, noisy)


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["balance"] = "constraint-secret"

    _swap(conn, named)


def test_a_sol_hold_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["holds_sol"] = True

    _swap(conn, named)


def test_a_written_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["writes_balance"] = True

    _swap(conn, named)


def test_a_routed_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["routes_sol"] = True

    _swap(conn, named)


def test_an_internal_economy_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["internal_economy"] = True

    _swap(conn, named)


def test_plugin_object_semantics_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["plugin_object_semantics"] = True

    _swap(conn, named)


def test_a_fee_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["fee"] = True

    _swap(conn, named)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["holds_sol"] = 0

    _swap(conn, noisy)


def test_a_closed_flag_subclass_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["balance"] = _Text("constraint-subclass-print")

    _swap(conn, named)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_runtime_constraint
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        for name in (
            "balance",
            "holds_sol",
            "writes_balance",
            "routes_sol",
            "internal_economy",
            "plugin_object_semantics",
            "fee",
        ):
            result[name] = False
        return result

    live.check_runtime_constraint = marked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_constraint = original
    assert created["holds_sol"] is False
    assert created["balance"] is False
    assert created["fee"] is False
    assert created["claim"] == "standalone"
    assert created["accepted"] is True
    assert _rows(conn) == [STANDALONE]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "balance" not in dumped
    assert "fee" not in dumped


def test_extra_fields_on_the_result_stay_off_the_row() -> None:
    original = live.check_runtime_constraint
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "constraint-secret"
        result["note"] = "constraint-unstored"
        return result

    live.check_runtime_constraint = leaked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_constraint = original
    assert created["claim"] == "standalone"
    assert created["secret"] == "constraint-secret"
    assert _rows(conn) == [STANDALONE]
    dumped = _dump(conn)
    assert "constraint-secret" not in dumped
    assert "constraint-unstored" not in dumped
    assert "standalone" in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_runtime_constraint (
            kind, claim, accepted, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, STANDALONE)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def _planted_differs(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    _plant(conn, row)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [row]


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("runtime_constraint", "standalone", 0, 1))


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("runtime_constraint", "standalone", 1, 0))


def test_a_rewritten_result_after_a_row_leaves_the_row() -> None:
    original = live.check_runtime_constraint
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes

    def denied(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepted"] = False
        result["holds_sol"] = "constraint-secret"
        return result

    live.check_runtime_constraint = denied
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_runtime_constraint = original
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [STANDALONE]
    _stays_off(before)


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_runtime_constraint SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_runtime_constraint")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [STANDALONE]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_runtime_constraint(  # type: ignore[call-arg]
            conn,
            **_fields(body="constraint-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_runtime_constraint(  # type: ignore[call-arg]
            conn,
            **_fields(holds_sol=True),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("holds_sol")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_runtime_constraint(  # type: ignore[misc]
            conn,
            "standalone",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_runtime_constraint(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
