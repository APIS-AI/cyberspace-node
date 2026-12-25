"""An ALH input scope is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_alh_input_scope as scope_check  # noqa: E402
import sprawl_live_alh_input_scope as live  # noqa: E402


class _BundleName(str):
    pass


class _SignalName(str):
    pass


COLUMNS = [
    "kind",
    "bundle_id",
    "signal",
    "explicit",
    "readable",
]

PAIR = (
    "alh_input_scope",
    "bundle-1",
    "on_collision",
    1,
    1,
)
BLANK = (
    "alh_input_scope",
    " ",
    "on_collision",
    1,
    1,
)
LEAD = (
    "alh_input_scope",
    " bundle-1",
    "on_collision",
    1,
    1,
)
OTHER = (
    "alh_input_scope",
    "bundle-2",
    "on_collision",
    1,
    1,
)
TICK = (
    "alh_input_scope",
    "bundle-1",
    "local_time_tick",
    1,
    1,
)
TAG = (
    "alh_input_scope",
    "bundle-1",
    "proximity_tag_match",
    1,
    1,
)
TRIGGER = (
    "alh_input_scope",
    "bundle-1",
    "proximity_trigger",
    1,
    1,
)
DELTA = (
    "alh_input_scope",
    "bundle-1",
    "state_delta_available",
    1,
    1,
)
THRESHOLD = (
    "alh_input_scope",
    "bundle-1",
    "telemetry_threshold_crossed",
    1,
    1,
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "bundle_id": "bundle-1",
        "signal": "on_collision",
        "granted": True,
        "room_graph": False,
        "participant_enum": False,
        "raw_identity": False,
        "object_query": False,
        "room_history": False,
        "governor_decides": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-alh-input-scope-")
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
    return live.store_alh_input_scope(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, bundle_id, signal, explicit, readable
            FROM live_alh_input_scope
            ORDER BY bundle_id, signal
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except scope_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    bundle_id: str = "bundle-1",
    signal: str = "on_collision",
) -> None:
    assert result == {
        "kind": "alh_input_scope",
        "readable": True,
        "stored": False,
        "explicit": True,
        "signal": signal,
        "bundle_id": bundle_id,
    }
    assert type(result["explicit"]) is bool
    assert "granted" not in result
    assert "room_graph" not in result
    assert "participant_enum" not in result
    assert "raw_identity" not in result
    assert "object_query" not in result
    assert "room_history" not in result
    assert "governor_decides" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "scope-secret" not in rendered
    assert "scope-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "scope-secret" not in dumped
    assert "scope-unstored" not in dumped
    assert "granted" not in dumped
    assert "room_graph" not in dumped
    assert "participant_enum" not in dumped
    assert "raw_identity" not in dumped
    assert "object_query" not in dumped
    assert "room_history" not in dumped
    assert "governor_decides" not in dumped
    assert "signal_denied" not in dumped
    assert "bundle_decides" not in dumped
    assert "bad_signal" not in dumped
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
    _refuses(conn, "bad_signal", signal="not_a_signal")
    _refuses(conn, "bad_signal", signal="")
    _refuses(conn, "bad_signal", signal=None)
    _refuses(conn, "bad_signal", signal=1)
    _refuses(conn, "bad_signal", signal=True)
    _refuses(conn, "bad_signal", signal=False)
    _refuses(conn, "bad_signal", signal=b"on_collision")
    _refuses(conn, "bad_signal", signal=_SignalName("not_a_signal"))
    _refuses(conn, "bad_signal", signal="On_collision")
    _refuses(conn, "bad_signal", signal="on-collision")
    _refuses(conn, "bad_signal", signal=" on_collision")
    _refuses(conn, "signal_denied", granted=False)
    _refuses(conn, "room_graph", room_graph=True)
    _refuses(conn, "participant_enum", participant_enum=True)
    _refuses(conn, "raw_identity", raw_identity=True)
    _refuses(conn, "object_query", object_query=True)
    _refuses(conn, "room_history", room_history=True)
    _refuses(conn, "bundle_decides", governor_decides=False)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", granted=1)
    _refuses(conn, "dishonest_claim", granted=None)
    _refuses(conn, "dishonest_claim", granted="scope-secret")
    _refuses(conn, "dishonest_claim", room_graph=0)
    _refuses(conn, "dishonest_claim", room_graph="no")
    _refuses(conn, "dishonest_claim", participant_enum="scope-unstored")
    _refuses(conn, "dishonest_claim", raw_identity=1)
    _refuses(conn, "dishonest_claim", raw_identity="scope-secret")
    _refuses(conn, "dishonest_claim", object_query=0)
    _refuses(conn, "dishonest_claim", room_history="yes")
    _refuses(conn, "dishonest_claim", governor_decides=1)
    _refuses(conn, "dishonest_claim", governor_decides="scope-secret")
    _refuses(conn, "dishonest_claim", holds_sol=0)
    _refuses(conn, "dishonest_claim", writes_balance="no")
    _refuses(conn, "dishonest_claim", routes_sol="scope-secret")
    _refuses(conn, "signal_denied", granted=False, room_graph=True)
    _refuses(conn, "room_graph", room_graph=True, participant_enum=True)
    _refuses(conn, "participant_enum", participant_enum=True, raw_identity=True)
    _refuses(conn, "raw_identity", raw_identity=True, object_query=True)
    _refuses(conn, "object_query", object_query=True, room_history=True)
    _refuses(conn, "room_history", room_history=True, governor_decides=False)
    _refuses(conn, "bundle_decides", governor_decides=False, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "history_rewrite", bundle_id=_BundleName("bundle-1"))
    _refuses(conn, "history_rewrite", signal=_SignalName("on_collision"))


def test_a_claim_records_the_scope_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_alh_input_scope"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_alh_input_scope)")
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
        assert "grant" not in lowered
        assert "graph" not in lowered
        assert "participant" not in lowered
        assert "identity" not in lowered
        assert "query" not in lowered
        assert "history" not in lowered
        assert "governor" not in lowered
        assert "room" not in lowered
        assert "enum" not in lowered
    assert _rows(conn) == [PAIR]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        granted=True,
        room_graph=False,
        participant_enum=False,
        raw_identity=False,
        object_query=False,
        room_history=False,
        governor_decides=True,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_alh_input_scope(
        conn,
        bundle_id="bundle-1",
        signal="on_collision",
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_granted_signal_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, granted=True)
    _quiet(again)
    assert "granted" not in again
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_false_room_graph_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, room_graph=False)
    _quiet(again)
    assert "room_graph" not in again
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_false_participant_list_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, participant_enum=False)
    _quiet(again)
    assert "participant_enum" not in again
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_false_raw_identity_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, raw_identity=False)
    _quiet(again)
    assert "raw_identity" not in again
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_false_object_query_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, object_query=False)
    _quiet(again)
    assert "object_query" not in again
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_false_room_history_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, room_history=False)
    _quiet(again)
    assert "room_history" not in again
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_the_governor_deciding_does_not_write_again() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, governor_decides=True)
    _quiet(again)
    assert "governor_decides" not in again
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
        granted=True,
        room_graph=False,
        participant_enum=False,
        raw_identity=False,
        object_query=False,
        room_history=False,
        governor_decides=True,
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
    other = _store(conn, bundle_id="bundle-2")
    _quiet(other, bundle_id="bundle-2")
    again = _store(conn, granted=True, holds_sol=False)
    _quiet(again)
    assert _rows(conn) == [BLANK, LEAD, PAIR, OTHER]
    _stays_off(_dump(conn))


def test_the_signals_are_different_rows() -> None:
    conn = _private()
    collision = _store(conn)
    _quiet(collision)
    trigger = _store(conn, signal="proximity_trigger")
    _quiet(trigger, signal="proximity_trigger")
    tag = _store(conn, signal="proximity_tag_match", granted=True)
    _quiet(tag, signal="proximity_tag_match")
    delta = _store(conn, signal="state_delta_available", room_graph=False)
    _quiet(delta, signal="state_delta_available")
    threshold = _store(conn, signal="telemetry_threshold_crossed")
    _quiet(threshold, signal="telemetry_threshold_crossed")
    tick = _store(conn, signal="local_time_tick", governor_decides=True)
    _quiet(tick, signal="local_time_tick")
    again = _store(conn, signal="proximity_trigger", holds_sol=False)
    _quiet(again, signal="proximity_trigger")
    assert _rows(conn) == [TICK, PAIR, TAG, TRIGGER, DELTA, THRESHOLD]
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
    original = live.check_alh_input_scope
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_alh_input_scope = other
    try:
        created = _store(conn)
    finally:
        live.check_alh_input_scope = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_alh_input_scope_writes_nothing() -> None:
    original = live.check_alh_input_scope
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "alh_signature"
        return result

    live.check_alh_input_scope = other
    try:
        created = _store(conn)
    finally:
        live.check_alh_input_scope = original
    assert created["kind"] == "alh_signature"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_alh_input_scope
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_alh_input_scope = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_input_scope = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_alh_input_scope
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_alh_input_scope = noisy
    try:
        created = _store(conn)
    finally:
        live.check_alh_input_scope = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_alh_input_scope
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_alh_input_scope = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_input_scope = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_alh_input_scope
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_alh_input_scope = noisy
    try:
        created = _store(conn)
    finally:
        live.check_alh_input_scope = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_alh_input_scope

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_alh_input_scope = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_alh_input_scope = original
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


def test_a_missing_signal_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["signal"]

    _swap(conn, missing)


def test_a_signal_that_is_not_one_of_the_six_is_history_rewrite() -> None:
    for bad in ("", "not_a_signal", "On_collision", " on_collision", "on_collision "):
        conn = _private()

        def other(result: dict[str, object], value: str = bad) -> None:
            result["signal"] = value

        _swap(conn, other)


def test_a_signal_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("on_collision",), b"on_collision", _SignalName("on_collision")):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["signal"] = value

        _swap(conn, noisy)


def test_a_missing_explicit_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["explicit"]

    _swap(conn, missing)


def test_an_explicit_bit_that_is_not_true_is_history_rewrite() -> None:
    conn = _private()

    def quiet(result: dict[str, object]) -> None:
        result["explicit"] = False

    _swap(conn, quiet)


def test_an_explicit_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["explicit"] = 1

    _swap(conn, noisy)


def test_a_true_balance_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["balance"] = True

    _swap(conn, funded)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "granted",
        "room_graph",
        "participant_enum",
        "raw_identity",
        "object_query",
        "room_history",
        "governor_decides",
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
        result["room_graph"] = 0

    _swap(conn, noisy)


def test_a_missing_granted_bit_still_records_the_row() -> None:
    original = live.check_alh_input_scope
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("granted", None)
        return result

    live.check_alh_input_scope = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_input_scope = original
    assert "granted" not in created
    assert created["kind"] == "alh_input_scope"
    assert created["bundle_id"] == "bundle-1"
    assert created["signal"] == "on_collision"
    assert created["explicit"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    assert "granted" not in _dump(conn)


def test_a_missing_room_graph_still_records_the_row() -> None:
    original = live.check_alh_input_scope
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("room_graph", None)
        return result

    live.check_alh_input_scope = missing
    try:
        created = _store(conn)
    finally:
        live.check_alh_input_scope = original
    assert "room_graph" not in created
    assert created["explicit"] is True
    assert created["signal"] == "on_collision"
    assert created["readable"] is True
    assert created["stored"] is False
    assert _rows(conn) == [PAIR]
    assert "room_graph" not in _dump(conn)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_alh_input_scope (
            kind, bundle_id, signal, explicit, readable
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
    omitted = live.store_alh_input_scope(
        conn,
        bundle_id="bundle-1",
        signal="on_collision",
    )
    _quiet(omitted)
    explicit = _store(
        conn,
        granted=True,
        room_graph=False,
        governor_decides=True,
        holds_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "alh_input_scope",
        "bundle-1",
        "on_collision",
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


def test_a_planted_explicit_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "alh_input_scope",
        "bundle-1",
        "on_collision",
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
    created = _store(conn, bundle_id="bundle-2", granted=True)
    _quiet(created, bundle_id="bundle-2")
    again = _store(
        conn,
        bundle_id="bundle-2",
        room_graph=False,
        governor_decides=True,
        holds_sol=False,
    )
    _quiet(again, bundle_id="bundle-2")
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_different_signal_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, signal="local_time_tick")
    _quiet(created, signal="local_time_tick")
    again = _store(conn, signal="local_time_tick", granted=True, routes_sol=False)
    _quiet(again, signal="local_time_tick")
    assert _rows(conn) == [TICK, PAIR]
    _stays_off(_dump(conn))


def test_a_returned_bundle_and_signal_are_the_row() -> None:
    original = live.check_alh_input_scope
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["bundle_id"] = "bundle-2"
        result["signal"] = "proximity_trigger"
        return result

    live.check_alh_input_scope = marked
    try:
        seen = _store(conn)
        _quiet(seen, bundle_id="bundle-2", signal="proximity_trigger")
    finally:
        live.check_alh_input_scope = original
    assert _rows(conn) == [(
        "alh_input_scope",
        "bundle-2",
        "proximity_trigger",
        1,
        1,
    )]
    _stays_off(_dump(conn))


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_alh_input_scope
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "scope-secret"
        result["note"] = "scope-unstored"
        result["granted"] = False
        result["room_graph"] = False
        result["participant_enum"] = False
        result["raw_identity"] = False
        result["object_query"] = False
        result["room_history"] = False
        result["governor_decides"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_alh_input_scope = leaked
    try:
        created = _store(conn)
        other = _store(conn, bundle_id="bundle-2")
    finally:
        live.check_alh_input_scope = original
    assert created["kind"] == "alh_input_scope"
    assert created["bundle_id"] == "bundle-1"
    assert created["signal"] == "on_collision"
    assert created["explicit"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["bundle_id"] == "bundle-2"
    assert other["stored"] is False
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "alh_input_scope" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_alh_input_scope SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_alh_input_scope")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_note_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_alh_input_scope(  # type: ignore[call-arg]
            conn,
            bundle_id="bundle-1",
            signal="on_collision",
            body="scope-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_signal_argument_is_type_error() -> None:
    conn = _private()
    try:
        live.store_alh_input_scope(  # type: ignore[call-arg]
            conn,
            bundle_id="bundle-1",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("signal")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_alh_input_scope(conn, "bundle-1", "on_collision")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_alh_input_scope(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
