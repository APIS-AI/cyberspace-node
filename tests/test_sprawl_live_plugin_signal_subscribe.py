"""A plugin-signal-subscribe claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_signal_subscribe as live  # noqa: E402
import sprawl_plugin_signal_subscribe as subscribe_check  # noqa: E402


COLUMNS = [
    "kind",
    "delivers",
    "fidelity",
    "buffered",
    "at_least_once",
    "folded",
    "direct_handle",
    "readable",
]

ROW = (
    "plugin_signal_subscribe",
    "room.on_message",
    "recover",
    1,
    1,
    0,
    0,
    1,
)
LATEST = (
    "plugin_signal_subscribe",
    "object.on_position_change",
    "latest",
    1,
    0,
    1,
    0,
    1,
)

_CATALOG = (
    "room.on_join_request",
    "room.on_policy_change",
    "room.on_join",
    "object.on_state_change",
    "permission.on_revoked",
    "plugin.on_disable",
    "plugin.on_permission_revoked",
    "plugin.on_subscription_terminated",
    "plugin.on_sandbox_warning",
)

_SCOPES = (
    {"room_id": "scope-secret"},
    {"object_id": "object-secret"},
    {"node_id": "node-secret"},
    {"plugin_id": "plugin-secret"},
)

_INPUT = {
    "signal": "room.on_message",
    "scope": {"room_id": "scope-secret"},
    "direct_handle": False,
    "raw_stream": False,
    "unrestricted": False,
    "broad": False,
    "unauthorized": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-signal-subscribe-")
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
    fields = dict(_INPUT)
    fields.update(overrides)
    return live.store_plugin_signal_subscribe(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, delivers, fidelity, buffered, at_least_once, folded,
                   direct_handle, readable
            FROM live_plugin_signal_subscribe
            ORDER BY delivers
            """
        )
    ]


def _row(delivers: str) -> tuple[object, ...]:
    latest = delivers == "object.on_position_change"
    return (
        "plugin_signal_subscribe",
        delivers,
        "latest" if latest else "recover",
        1,
        0 if latest else 1,
        1 if latest else 0,
        0,
        1,
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except subscribe_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    delivers: str = "room.on_message",
) -> None:
    latest = delivers == "object.on_position_change"
    assert result == {
        "kind": "plugin_signal_subscribe",
        "readable": True,
        "stored": False,
        "delivers": delivers,
        "fidelity": "latest" if latest else "recover",
        "buffered": True,
        "at_least_once": not latest,
        "folded": latest,
        "direct_handle": False,
    }
    assert "scope" not in result
    assert "signal" not in result
    assert "raw_stream" not in result
    assert "unrestricted" not in result
    assert "broad" not in result
    assert "unauthorized" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "scope-secret" not in rendered
    assert "object-secret" not in rendered
    assert "node-secret" not in rendered
    assert "plugin-secret" not in rendered
    assert "signal-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "scope-secret" not in dumped
    assert "object-secret" not in dumped
    assert "node-secret" not in dumped
    assert "plugin-secret" not in dumped
    assert "signal-unstored" not in dumped
    assert "room_id" not in dumped
    assert "object_id" not in dumped
    assert "node_id" not in dumped
    assert "plugin_id" not in dumped
    assert "raw_stream" not in dumped
    assert "unrestricted" not in dumped
    assert "unauthorized" not in dumped
    assert "subscription_id" not in dumped
    assert "payload" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_signal", signal="")
    _refuses(conn, "bad_signal", signal=None)
    _refuses(conn, "bad_signal", signal=1)
    _refuses(conn, "bad_signal", signal="room.on_raw_stream")
    _refuses(conn, "bad_signal", signal="signal-unstored")
    _refuses(conn, "bad_signal", signal="Room.on_message")
    _refuses(conn, "bad_signal", signal="", scope={}, direct_handle=True)
    _refuses(conn, "bad_scope", scope={})
    _refuses(
        conn,
        "bad_scope",
        scope={"room_id": "room-1", "object_id": "object-1"},
    )
    _refuses(conn, "bad_scope", scope={"room_id": ""})
    _refuses(conn, "bad_scope", scope={"world": "all"})
    _refuses(conn, "bad_scope", scope="room-1")
    _refuses(conn, "bad_scope", scope=None)
    _refuses(conn, "bad_scope", scope=["room-1"])
    _refuses(conn, "bad_scope", scope={"room_id": 1})
    _refuses(conn, "bad_scope", scope={}, direct_handle=True)
    _refuses(conn, "direct_handle", direct_handle=True)
    _refuses(
        conn,
        "direct_handle",
        direct_handle=True,
        raw_stream=True,
        holds_sol=True,
    )
    _refuses(conn, "raw_stream", raw_stream=True)
    _refuses(conn, "raw_stream", raw_stream=True, unrestricted=True)
    _refuses(conn, "unrestricted", unrestricted=True)
    _refuses(conn, "unrestricted", unrestricted=True, broad=True)
    _refuses(conn, "broad", broad=True)
    _refuses(conn, "broad", broad=True, unauthorized=True)
    _refuses(conn, "unauthorized", unauthorized=True)
    _refuses(conn, "unauthorized", unauthorized=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", direct_handle="yes")
    _refuses(conn, "dishonest_claim", direct_handle=1)
    _refuses(conn, "dishonest_claim", raw_stream=1)
    _refuses(conn, "dishonest_claim", raw_stream=None)
    _refuses(conn, "dishonest_claim", unrestricted=None)
    _refuses(conn, "dishonest_claim", broad=0)
    _refuses(conn, "dishonest_claim", unauthorized="no")
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance=None)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "dishonest_claim", direct_handle="scope-secret")
    _refuses(conn, "dishonest_claim", raw_stream="signal-unstored")


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_plugin_signal_subscribe"]
    names = [
        row[1]
        for row in conn.execute(
            "PRAGMA table_info(live_plugin_signal_subscribe)"
        )
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert "sol" not in lowered
        assert "key" not in lowered
        assert "scope" not in lowered
        assert "payload" not in lowered
        assert "stream" not in lowered
        assert "subscription" not in lowered
        assert "room" not in lowered
        assert "object" not in lowered
        assert "node" not in lowered
        assert "plugin" not in lowered
        assert "signal" not in lowered
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        direct_handle=False,
        raw_stream=False,
        unrestricted=False,
        broad=False,
        unauthorized=False,
    )
    _quiet(explicit)
    for scope in _SCOPES:
        same = _store(conn, scope=scope)
        _quiet(same)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    latest = _store(conn, signal="object.on_position_change")
    _quiet(latest, "object.on_position_change")
    latest_before = _dump(conn)
    latest_changes = conn.total_changes
    latest_again = _store(
        conn,
        signal="object.on_position_change",
        scope={"object_id": "object-secret"},
    )
    _quiet(latest_again, "object.on_position_change")
    assert _dump(conn) == latest_before
    assert conn.total_changes == latest_changes
    for name in _CATALOG:
        seen = _store(conn, signal=name, scope={"plugin_id": "plugin-secret"})
        _quiet(seen, name)
        repeat = _store(conn, signal=name, scope={"node_id": "node-secret"})
        _quiet(repeat, name)
    _refuse_all(conn)
    expected = [LATEST, ROW]
    expected.extend(_row(name) for name in _CATALOG)
    expected.sort(key=lambda row: str(row[1]))
    assert _rows(conn) == expected
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_plugin_signal_subscribe" in dumped
    assert "plugin_signal_subscribe" in dumped
    assert "room.on_message" in dumped
    assert "object.on_position_change" in dumped
    assert "plugin.on_disable" in dumped
    assert "recover" in dumped
    assert "latest" in dumped
    assert "buffered" in dumped
    assert "at_least_once" in dumped
    assert "folded" in dumped
    assert "direct_handle" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_signal", signal="signal-unstored")
    _refuses(conn, "bad_scope", scope={})
    _refuses(conn, "direct_handle", direct_handle=True)
    _refuses(conn, "raw_stream", raw_stream=True)
    _refuses(conn, "unrestricted", unrestricted=True)
    _refuses(conn, "broad", broad=True)
    _refuses(conn, "unauthorized", unauthorized=True)
    _refuses(conn, "dishonest_claim", direct_handle="scope-secret")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_plugin_signal_subscribe"
    ).fetchone()[0]
    assert count == 0
    assert "scope-secret" not in before
    assert "signal-unstored" not in before
    assert "room.on_message" not in before


def test_a_result_that_is_not_a_subscription_writes_nothing() -> None:
    original = live.check_plugin_signal_subscribe
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "signal_subscribe"
        return result

    live.check_plugin_signal_subscribe = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_plugin_signal_subscribe = original
    assert created["kind"] == "signal_subscribe"
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_plugin_signal_subscribe
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_plugin_signal_subscribe = missing
    try:
        created = _store(conn)
    finally:
        live.check_plugin_signal_subscribe = original
    assert "kind" not in created
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_plugin_signal_subscribe

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_plugin_signal_subscribe = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_plugin_signal_subscribe = original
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


def test_a_missing_signal_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["delivers"]

    _swap(conn, missing)


def test_a_signal_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("room.on_message",)):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["delivers"] = value

        _swap(conn, noisy)


def test_an_empty_signal_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["delivers"] = ""

    _swap(conn, empty)


def test_a_signal_outside_the_catalog_is_history_rewrite() -> None:
    conn = _private()

    def outside(result: dict[str, object]) -> None:
        result["delivers"] = "signal-unstored"

    _swap(conn, outside)


def test_a_missing_fidelity_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["fidelity"]

    _swap(conn, missing)


def test_a_fidelity_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("recover",)):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["fidelity"] = value

        _swap(conn, noisy)


def test_a_recover_signal_marked_latest_is_history_rewrite() -> None:
    conn = _private()

    def latest(result: dict[str, object]) -> None:
        result["fidelity"] = "latest"
        result["at_least_once"] = False
        result["folded"] = True

    _swap(conn, latest)


def test_a_position_signal_marked_recover_is_history_rewrite() -> None:
    original = live.check_plugin_signal_subscribe
    conn = _private()

    def recover(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["delivers"] = "object.on_position_change"
        return result

    live.check_plugin_signal_subscribe = recover
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_plugin_signal_subscribe = original
    assert _tables(conn) == []


def test_a_missing_buffered_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["buffered"]

    _swap(conn, missing)


def test_a_false_buffered_bit_is_history_rewrite() -> None:
    conn = _private()

    def closed(result: dict[str, object]) -> None:
        result["buffered"] = False

    _swap(conn, closed)


def test_a_buffered_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["buffered"] = value

        _swap(conn, noisy)


def test_a_missing_at_least_once_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["at_least_once"]

    _swap(conn, missing)


def test_a_recover_signal_that_is_not_at_least_once_is_history_rewrite() -> None:
    conn = _private()

    def once(result: dict[str, object]) -> None:
        result["at_least_once"] = False

    _swap(conn, once)


def test_an_at_least_once_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["at_least_once"] = value

        _swap(conn, noisy)


def test_a_missing_folded_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["folded"]

    _swap(conn, missing)


def test_a_recover_signal_that_is_folded_is_history_rewrite() -> None:
    conn = _private()

    def folded(result: dict[str, object]) -> None:
        result["folded"] = True

    _swap(conn, folded)


def test_a_folded_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["folded"] = value

        _swap(conn, noisy)


def test_a_missing_direct_handle_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["direct_handle"]

    _swap(conn, missing)


def test_a_true_direct_handle_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def handle(result: dict[str, object]) -> None:
        result["direct_handle"] = True

    _swap(conn, handle)


def test_a_direct_handle_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["direct_handle"] = value

        _swap(conn, noisy)


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_plugin_signal_subscribe
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_plugin_signal_subscribe = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_signal_subscribe = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_plugin_signal_subscribe
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_plugin_signal_subscribe = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_signal_subscribe = original
    assert created["readable"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def funded(result: dict[str, object]) -> None:
        result["holds_sol"] = True

    _swap(conn, funded)


def test_a_written_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def written(result: dict[str, object]) -> None:
        result["writes_balance"] = True

    _swap(conn, written)


def test_a_routed_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def routed(result: dict[str, object]) -> None:
        result["routes_sol"] = True

    _swap(conn, routed)


def test_a_named_fact_on_the_result_is_history_rewrite() -> None:
    leaked = (
        ("scope", {"room_id": "scope-secret"}),
        ("signal", "room.on_message"),
        ("raw_stream", True),
        ("unrestricted", True),
        ("broad", True),
        ("unauthorized", True),
    )
    for name, value in leaked:
        conn = _private()

        def shown(
            result: dict[str, object],
            flag: str = name,
            bit: object = value,
        ) -> None:
            result[flag] = bit

        _swap(conn, shown)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["raw_stream"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_plugin_signal_subscribe (
            kind, delivers, fidelity, buffered, at_least_once, folded,
            direct_handle, readable
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, ROW)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        direct_handle=False,
        raw_stream=False,
        scope={"object_id": "object-secret"},
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    assert "scope-secret" not in before
    assert "object-secret" not in before
    assert "raw_stream" not in before


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "plugin_signal_subscribe",
        "room.on_message",
        "recover",
        1,
        1,
        0,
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


def test_a_different_fidelity_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "plugin_signal_subscribe",
        "room.on_message",
        "latest",
        1,
        0,
        1,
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


def test_a_different_buffered_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "plugin_signal_subscribe",
        "room.on_message",
        "recover",
        0,
        1,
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


def test_a_different_at_least_once_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "plugin_signal_subscribe",
        "room.on_message",
        "recover",
        1,
        0,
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


def test_a_different_folded_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "plugin_signal_subscribe",
        "room.on_message",
        "recover",
        1,
        1,
        1,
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


def test_a_different_direct_handle_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "plugin_signal_subscribe",
        "room.on_message",
        "recover",
        1,
        1,
        0,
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


def test_a_position_signal_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(
        conn,
        signal="object.on_position_change",
        scope={"object_id": "object-secret"},
    )
    _quiet(created, "object.on_position_change")
    again = _store(conn, signal="object.on_position_change")
    _quiet(again, "object.on_position_change")
    assert _rows(conn) == [LATEST, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "latest" in dumped
    assert "recover" in dumped
    assert "object_id" not in dumped


def test_a_different_signal_is_another_row() -> None:
    conn = _private()
    planted = (
        "plugin_signal_subscribe",
        "room.on_join",
        "recover",
        1,
        1,
        0,
        0,
        1,
    )
    _plant(conn, planted)
    created = _store(conn)
    _quiet(created)
    assert _rows(conn) == [planted, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "room.on_join" in dumped
    assert "scope-secret" not in dumped


def test_a_returned_signal_is_the_row() -> None:
    original = live.check_plugin_signal_subscribe
    conn = _private()
    pending = {"delivers": "room.on_join"}

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["delivers"] = pending["delivers"]
        return result

    live.check_plugin_signal_subscribe = marked
    try:
        for name in ("room.on_join", "plugin.on_disable"):
            pending["delivers"] = name
            seen = _store(conn)
            _quiet(seen, name)
    finally:
        live.check_plugin_signal_subscribe = original
    assert _rows(conn) == [_row("plugin.on_disable"), _row("room.on_join")]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "room.on_message" not in dumped


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_plugin_signal_subscribe
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "scope-secret"
        result["note"] = "signal-unstored"
        result["scope"] = False
        result["signal"] = False
        result["raw_stream"] = False
        result["unrestricted"] = False
        result["broad"] = False
        result["unauthorized"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_plugin_signal_subscribe = leaked
    try:
        created = _store(conn)
        other = _store(conn, signal="plugin.on_disable")
    finally:
        live.check_plugin_signal_subscribe = original
    assert created["kind"] == "plugin_signal_subscribe"
    assert created["delivers"] == "room.on_message"
    assert created["fidelity"] == "recover"
    assert created["buffered"] is True
    assert created["at_least_once"] is True
    assert created["folded"] is False
    assert created["direct_handle"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["delivers"] == "plugin.on_disable"
    assert other["stored"] is False
    assert _rows(conn) == [_row("plugin.on_disable"), ROW]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "plugin_signal_subscribe" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute(
            "UPDATE live_plugin_signal_subscribe SET readable = 0"
        )
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_signal_subscribe")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_plugin_signal_subscribe(  # type: ignore[misc]
            conn,
            "room.on_message",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_plugin_signal_subscribe(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
