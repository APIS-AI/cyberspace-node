"""A presence-heartbeat claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_presence_heartbeat as heartbeat_check  # noqa: E402
import sprawl_live_presence_heartbeat as live  # noqa: E402


COLUMNS = [
    "kind",
    "owner",
    "universal",
    "readable",
]

AGENT = ("presence_heartbeat", "agent", 0, 1)
CLI = ("presence_heartbeat", "cli", 0, 1)
HUMAN = ("presence_heartbeat", "human", 0, 1)

_INPUT = {
    "liveness_owner": "agent",
    "participant_controls": "visibility",
    "universal_heartbeat": False,
    "raw_timing": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-presence-heartbeat-")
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
    return live.store_presence_heartbeat(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, owner, universal, readable
            FROM live_presence_heartbeat
            ORDER BY kind, owner
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except heartbeat_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], owner: str) -> None:
    assert result == {
        "kind": "presence_heartbeat",
        "readable": True,
        "stored": False,
        "universal": False,
        "owner": owner,
    }
    assert "participant_controls" not in result
    assert "universal_heartbeat" not in result
    assert "raw_timing" not in result
    assert "liveness_owner" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "presence-heartbeat-secret" not in rendered
    assert "visibility" not in rendered


def _stays_off(dumped: str) -> None:
    assert "participant_controls" not in dumped
    assert "universal_heartbeat" not in dumped
    assert "raw_timing" not in dumped
    assert "liveness_owner" not in dumped
    assert "presence-heartbeat-secret" not in dumped
    assert "visibility" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "live_relay_access" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_owner", liveness_owner="")
    _refuses(conn, "bad_owner", liveness_owner=None)
    _refuses(conn, "bad_owner", liveness_owner=1)
    _refuses(conn, "bad_owner", liveness_owner="web")
    _refuses(conn, "bad_owner", liveness_owner="AGENT")
    _refuses(conn, "bad_owner", liveness_owner="agent ")
    _refuses(conn, "bad_owner", liveness_owner="presence-heartbeat-secret")
    _refuses(conn, "raw_timing", raw_timing=True)
    _refuses(conn, "raw_timing", participant_controls="timing")
    _refuses(conn, "raw_timing", participant_controls="")
    _refuses(conn, "raw_timing", participant_controls=None)
    _refuses(conn, "raw_timing", participant_controls="visibility ")
    _refuses(
        conn,
        "raw_timing",
        liveness_owner="cli",
        participant_controls="timing",
    )
    _refuses(conn, "universal_heartbeat", universal_heartbeat=True)
    _refuses(
        conn,
        "universal_heartbeat",
        liveness_owner="human",
        universal_heartbeat=True,
    )
    _refuses(conn, "dishonest_claim", universal_heartbeat=1)
    _refuses(conn, "dishonest_claim", raw_timing=None)
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance=None)
    _refuses(conn, "dishonest_claim", routes_sol="yes")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created, "agent")
    assert _tables(conn) == ["live_presence_heartbeat"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_presence_heartbeat)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "controls" not in lowered
        assert "timing" not in lowered
        assert "heartbeat" not in lowered
        assert "liveness" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
        assert "sol" not in lowered
        assert "private" not in lowered
        assert "key" not in lowered
    assert _rows(conn) == [AGENT]
    agent_dump = _dump(conn)
    agent_changes = conn.total_changes
    again = _store(conn)
    _quiet(again, "agent")
    assert _dump(conn) == agent_dump
    assert conn.total_changes == agent_changes
    cli = _store(conn, liveness_owner="cli")
    _quiet(cli, "cli")
    human = _store(conn, liveness_owner="human")
    _quiet(human, "human")
    assert _rows(conn) == [AGENT, CLI, HUMAN]
    before = _dump(conn)
    changes = conn.total_changes
    same_agent = _store(conn, participant_controls="visibility")
    _quiet(same_agent, "agent")
    same_cli = _store(conn, liveness_owner="cli", raw_timing=False)
    _quiet(same_cli, "cli")
    same_human = _store(conn, liveness_owner="human")
    _quiet(same_human, "human")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [AGENT, CLI, HUMAN]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_presence_heartbeat" in dumped
    assert "presence_heartbeat" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_owner", liveness_owner="presence-heartbeat-secret")
    _refuses(conn, "raw_timing", raw_timing=True)
    _refuses(conn, "raw_timing", participant_controls="timing")
    _refuses(conn, "universal_heartbeat", universal_heartbeat=True)
    _refuses(conn, "dishonest_claim", raw_timing=1)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_presence_heartbeat"
    ).fetchone()[0]
    assert count == 0
    assert "presence-heartbeat-secret" not in before
    assert "participant_controls" not in before
    assert "liveness_owner" not in before


def test_a_result_that_is_not_a_presence_heartbeat_writes_nothing() -> None:
    original = live.check_presence_heartbeat
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "heartbeat"
        return result

    live.check_presence_heartbeat = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_presence_heartbeat = original
    assert created["kind"] == "heartbeat"
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_presence_heartbeat

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_presence_heartbeat = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_presence_heartbeat = original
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


def test_a_universal_bit_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()

    def universal(result: dict[str, object]) -> None:
        result["universal"] = True

    _swap(conn, universal)


def test_a_missing_universal_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["universal"]

    _swap(conn, missing)


def test_a_universal_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["universal"] = 0

    _swap(conn, noisy)


def test_a_missing_owner_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["owner"]

    _swap(conn, missing)


def test_an_owner_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (1, True, None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["owner"] = value

        _swap(conn, noisy)


def test_an_owner_outside_the_set_is_history_rewrite() -> None:
    for bad in ("", "web", "AGENT", "agent ", "presence-heartbeat-secret"):
        conn = _private()

        def outside(result: dict[str, object], value: str = bad) -> None:
            result["owner"] = value

        _swap(conn, outside)


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_presence_heartbeat
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_presence_heartbeat = noisy
    try:
        created = _store(conn)
    finally:
        live.check_presence_heartbeat = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_presence_heartbeat
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_presence_heartbeat = noisy
    try:
        created = _store(conn)
    finally:
        live.check_presence_heartbeat = original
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
        ("participant_controls", "visibility"),
        ("universal_heartbeat", True),
        ("raw_timing", True),
        ("liveness_owner", "agent"),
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
        result["raw_timing"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_presence_heartbeat (
            kind, owner, universal, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, AGENT)
    _plant(conn, CLI)
    _plant(conn, HUMAN)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again, "agent")
    cli = _store(conn, liveness_owner="cli")
    _quiet(cli, "cli")
    human = _store(conn, liveness_owner="human", participant_controls="visibility")
    _quiet(human, "human")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [AGENT, CLI, HUMAN]


def test_a_different_universal_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("presence_heartbeat", "agent", 1, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = ("presence_heartbeat", "agent", 0, 0)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_owner_is_another_row() -> None:
    conn = _private()
    _plant(conn, CLI)
    created = _store(conn)
    _quiet(created, "agent")
    assert _rows(conn) == [AGENT, CLI]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "presence_heartbeat" in dumped


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_presence_heartbeat
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "presence-heartbeat-secret"
        result["participant_controls"] = False
        result["universal_heartbeat"] = False
        result["raw_timing"] = False
        result["liveness_owner"] = False
        result["holds_sol"] = False
        return result

    live.check_presence_heartbeat = leaked
    try:
        created = _store(conn)
        cli = _store(conn, liveness_owner="cli")
        human = _store(conn, liveness_owner="human")
    finally:
        live.check_presence_heartbeat = original
    assert created["kind"] == "presence_heartbeat"
    assert created["owner"] == "agent"
    assert created["universal"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert cli["owner"] == "cli"
    assert cli["stored"] is False
    assert human["owner"] == "human"
    assert human["stored"] is False
    assert _rows(conn) == [AGENT, CLI, HUMAN]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "presence_heartbeat" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_presence_heartbeat SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_presence_heartbeat")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [AGENT]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_presence_heartbeat(  # type: ignore[misc]
            conn,
            "agent",
            "visibility",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_presence_heartbeat(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
