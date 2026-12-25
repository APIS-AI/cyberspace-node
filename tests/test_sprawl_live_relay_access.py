"""A relay-access claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_relay_access as access_check  # noqa: E402
import sprawl_live_relay_access as live  # noqa: E402


COLUMNS = [
    "kind",
    "mode",
    "direct_default",
    "readable",
]

DIRECT = ("relay_access", "direct", 1, 1)
RELAY = ("relay_access", "relay", 1, 1)

_INPUT = {
    "mode": "direct",
    "direct_warned": True,
    "protocol_billing": False,
    "plugin_relay_required": False,
    "universal_pipe": False,
    "redesigns_client": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-relay-access-")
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
    return live.store_relay_access(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, mode, direct_default, readable
            FROM live_relay_access
            ORDER BY kind, mode
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except access_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], mode: str) -> None:
    assert result == {
        "kind": "relay_access",
        "readable": True,
        "stored": False,
        "direct_default": True,
        "mode": mode,
    }
    assert "direct_warned" not in result
    assert "protocol_billing" not in result
    assert "plugin_relay_required" not in result
    assert "universal_pipe" not in result
    assert "redesigns_client" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "relay-access-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "direct_warned" not in dumped
    assert "protocol_billing" not in dumped
    assert "plugin_relay_required" not in dumped
    assert "universal_pipe" not in dumped
    assert "redesigns_client" not in dumped
    assert "relay-access-secret" not in dumped
    assert "direct_unwarned" not in dumped
    assert "protocol_requirement" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "live_streaming_boundary" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_mode", mode="")
    _refuses(conn, "bad_mode", mode=None)
    _refuses(conn, "bad_mode", mode=1)
    _refuses(conn, "bad_mode", mode="both")
    _refuses(conn, "bad_mode", mode="DIRECT")
    _refuses(conn, "bad_mode", mode="relay-access-secret")
    _refuses(conn, "direct_unwarned", direct_warned=False)
    _refuses(conn, "direct_unwarned", mode="direct", direct_warned=False)
    _refuses(conn, "protocol_billing", protocol_billing=True)
    _refuses(conn, "protocol_requirement", plugin_relay_required=True)
    _refuses(conn, "universal_pipe", universal_pipe=True)
    _refuses(conn, "redesign", redesigns_client=True)
    _refuses(
        conn,
        "protocol_billing",
        mode="relay",
        direct_warned=False,
        protocol_billing=True,
    )
    _refuses(conn, "dishonest_claim", direct_warned=1)
    _refuses(conn, "dishonest_claim", protocol_billing=None)
    _refuses(conn, "dishonest_claim", plugin_relay_required="yes")
    _refuses(conn, "dishonest_claim", universal_pipe=0)
    _refuses(conn, "dishonest_claim", redesigns_client=None)
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance=None)
    _refuses(conn, "dishonest_claim", routes_sol="yes")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created, "direct")
    assert _tables(conn) == ["live_relay_access"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_relay_access)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "warned" not in lowered
        assert "billing" not in lowered
        assert "plugin" not in lowered
        assert "pipe" not in lowered
        assert "redesign" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert "sol" not in lowered
        assert "private" not in lowered
        assert "key" not in lowered
    assert _rows(conn) == [DIRECT]
    direct_dump = _dump(conn)
    direct_changes = conn.total_changes
    again = _store(conn)
    _quiet(again, "direct")
    assert _dump(conn) == direct_dump
    assert conn.total_changes == direct_changes
    relay = _store(conn, mode="relay", direct_warned=False)
    _quiet(relay, "relay")
    assert _rows(conn) == [DIRECT, RELAY]
    before = _dump(conn)
    changes = conn.total_changes
    warned = _store(conn, mode="relay", direct_warned=True)
    _quiet(warned, "relay")
    quiet = _store(conn, mode="relay", direct_warned=False)
    _quiet(quiet, "relay")
    direct_again = _store(conn)
    _quiet(direct_again, "direct")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [DIRECT, RELAY]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_relay_access" in dumped
    assert "relay_access" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_mode", mode="relay-access-secret")
    _refuses(conn, "direct_unwarned", direct_warned=False)
    _refuses(conn, "protocol_billing", protocol_billing=True)
    _refuses(conn, "protocol_requirement", plugin_relay_required=True)
    _refuses(conn, "universal_pipe", universal_pipe=True)
    _refuses(conn, "redesign", redesigns_client=True)
    _refuses(conn, "dishonest_claim", direct_warned=1)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_relay_access").fetchone()[0]
    assert count == 0
    assert "relay-access-secret" not in before
    assert "direct_warned" not in before


def test_a_result_that_is_not_a_relay_access_writes_nothing() -> None:
    original = live.check_relay_access
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "access"
        return result

    live.check_relay_access = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_relay_access = original
    assert created["kind"] == "access"
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_relay_access

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_relay_access = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_access = original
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


def test_a_direct_default_that_is_not_true_is_history_rewrite() -> None:
    conn = _private()

    def quiet(result: dict[str, object]) -> None:
        result["direct_default"] = False

    _swap(conn, quiet)


def test_a_missing_direct_default_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["direct_default"]

    _swap(conn, missing)


def test_a_direct_default_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["direct_default"] = 1

    _swap(conn, noisy)


def test_a_missing_mode_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["mode"]

    _swap(conn, missing)


def test_a_mode_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (1, True, None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["mode"] = value

        _swap(conn, noisy)


def test_a_mode_outside_the_pair_is_history_rewrite() -> None:
    for bad in ("", "both", "DIRECT", "direct ", "relay-access-secret"):
        conn = _private()

        def outside(result: dict[str, object], value: str = bad) -> None:
            result["mode"] = value

        _swap(conn, outside)


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_relay_access
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_relay_access = noisy
    try:
        created = _store(conn)
    finally:
        live.check_relay_access = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_relay_access
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_relay_access = noisy
    try:
        created = _store(conn)
    finally:
        live.check_relay_access = original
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
        ("direct_warned", True),
        ("protocol_billing", True),
        ("plugin_relay_required", True),
        ("universal_pipe", True),
        ("redesigns_client", True),
    )
    for name, value in leaked:
        conn = _private()

        def shown(result: dict[str, object], flag: str = name, bit: object = value) -> None:
            result[flag] = bit

        _swap(conn, shown)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["direct_warned"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_relay_access (
            kind, mode, direct_default, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, DIRECT)
    _plant(conn, RELAY)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again, "direct")
    relay = _store(conn, mode="relay", direct_warned=False)
    _quiet(relay, "relay")
    warned = _store(conn, mode="relay", direct_warned=True)
    _quiet(warned, "relay")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [DIRECT, RELAY]


def test_a_different_direct_default_is_history_rewrite() -> None:
    conn = _private()
    planted = ("relay_access", "direct", 0, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("relay_access", "direct", 1, 0)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_mode_is_another_row() -> None:
    conn = _private()
    _plant(conn, RELAY)
    created = _store(conn)
    _quiet(created, "direct")
    assert _rows(conn) == [DIRECT, RELAY]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "relay_access" in dumped


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_relay_access
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "relay-access-secret"
        result["direct_warned"] = False
        result["protocol_billing"] = False
        result["plugin_relay_required"] = False
        result["universal_pipe"] = False
        result["redesigns_client"] = False
        result["holds_sol"] = False
        return result

    live.check_relay_access = leaked
    try:
        created = _store(conn)
        relay = _store(conn, mode="relay", direct_warned=True)
    finally:
        live.check_relay_access = original
    assert created["kind"] == "relay_access"
    assert created["mode"] == "direct"
    assert created["direct_default"] is True
    assert created["readable"] is True
    assert created["stored"] is False
    assert relay["mode"] == "relay"
    assert relay["stored"] is False
    assert _rows(conn) == [DIRECT, RELAY]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "relay_access" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_relay_access SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_relay_access")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [DIRECT]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_relay_access(  # type: ignore[misc]
            conn,
            "direct",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_relay_access(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
