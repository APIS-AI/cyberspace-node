"""A plugin-host-action claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_host_action as live  # noqa: E402
import sprawl_plugin_host_action as action_check  # noqa: E402


COLUMNS = [
    "kind",
    "action_id",
    "target_room_id",
    "executed",
    "final",
    "readable",
]

ROW = (
    "plugin_host_action",
    "room.allow_join",
    "room-action-hall",
    0,
    0,
    1,
)
GARDEN = (
    "plugin_host_action",
    "room.allow_join",
    "room-action-garden",
    0,
    0,
    1,
)
DENY = (
    "plugin_host_action",
    "room.deny_join",
    "room-action-hall",
    0,
    0,
    1,
)

_INPUT = {
    "action_id": "room.allow_join",
    "target_room_id": "room-action-hall",
    "assumes_final": False,
    "hidden_call": False,
    "bypasses_permission": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-host-action-")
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
    return live.store_plugin_host_action(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, action_id, target_room_id, executed, final, readable
            FROM live_plugin_host_action
            ORDER BY action_id, target_room_id
            """
        )
    ]


def _row(
    action_id: str = "room.allow_join",
    target_room_id: str = "room-action-hall",
) -> tuple[object, ...]:
    return (
        "plugin_host_action",
        action_id,
        target_room_id,
        0,
        0,
        1,
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except action_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    action_id: str = "room.allow_join",
    *,
    target_room_id: str = "room-action-hall",
) -> None:
    assert result == {
        "kind": "plugin_host_action",
        "readable": True,
        "stored": False,
        "executed": False,
        "final": False,
        "action_id": action_id,
        "target_room_id": target_room_id,
    }
    assert "assumes_final" not in result
    assert "hidden_call" not in result
    assert "bypasses_permission" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    rendered = repr(result)
    assert "action-unstored" not in rendered
    assert "action-hidden-secret" not in rendered
    assert "action-final-secret" not in rendered
    assert "action-bypass-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "action-unstored" not in dumped
    assert "action-hidden-secret" not in dumped
    assert "action-final-secret" not in dumped
    assert "action-bypass-secret" not in dumped
    assert "assumes_final" not in dumped
    assert "hidden_call" not in dumped
    assert "bypasses_permission" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "not_cataloged", action_id="")
    _refuses(conn, "not_cataloged", action_id=None)
    _refuses(conn, "not_cataloged", action_id=1)
    _refuses(conn, "not_cataloged", action_id="room.kick")
    _refuses(conn, "not_cataloged", action_id="action-unstored")
    _refuses(conn, "not_cataloged", action_id="room.allow_join ")
    _refuses(conn, "not_cataloged", action_id="ROOM.ALLOW_JOIN")
    _refuses(
        conn,
        "not_cataloged",
        action_id="",
        target_room_id="",
        assumes_final=True,
        hidden_call=True,
        holds_sol=True,
    )
    _refuses(conn, "bad_target", target_room_id="")
    _refuses(conn, "bad_target", target_room_id=None)
    _refuses(conn, "bad_target", target_room_id=1)
    _refuses(conn, "bad_target", action_id="room.deny_join", target_room_id="")
    _refuses(conn, "not_final", assumes_final=True)
    _refuses(
        conn,
        "not_final",
        action_id="room.deny_join",
        assumes_final=True,
        hidden_call=True,
        holds_sol=True,
    )
    _refuses(conn, "hidden_call", hidden_call=True)
    _refuses(
        conn,
        "hidden_call",
        hidden_call=True,
        bypasses_permission=True,
        holds_sol=True,
    )
    _refuses(conn, "permission_bypass", bypasses_permission=True)
    _refuses(
        conn,
        "permission_bypass",
        bypasses_permission=True,
        holds_sol=True,
    )
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", assumes_final=1)
    _refuses(conn, "dishonest_claim", assumes_final=None)
    _refuses(conn, "dishonest_claim", assumes_final="action-final-secret")
    _refuses(conn, "dishonest_claim", hidden_call="action-hidden-secret")
    _refuses(conn, "dishonest_claim", hidden_call=0)
    _refuses(conn, "dishonest_claim", hidden_call=None)
    _refuses(conn, "dishonest_claim", bypasses_permission="action-bypass-secret")
    _refuses(conn, "dishonest_claim", bypasses_permission=None)
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol=None)
    _refuses(conn, "dishonest_claim", assumes_final=1, holds_sol=True)


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_plugin_host_action"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_plugin_host_action)")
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
        assert "assume" not in lowered
        assert "hidden" not in lowered
        assert "bypass" not in lowered
        assert "permission" not in lowered
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        assumes_final=False,
        hidden_call=False,
        bypasses_permission=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    denied = _store(conn, action_id="room.deny_join")
    _quiet(denied, "room.deny_join")
    denied_again = _store(
        conn,
        action_id="room.deny_join",
        assumes_final=False,
        hidden_call=False,
    )
    _quiet(denied_again, "room.deny_join")
    garden = _store(conn, target_room_id="room-action-garden")
    _quiet(garden, target_room_id="room-action-garden")
    garden_again = _store(
        conn,
        target_room_id="room-action-garden",
        bypasses_permission=False,
    )
    _quiet(garden_again, target_room_id="room-action-garden")
    _refuse_all(conn)
    assert _rows(conn) == [GARDEN, ROW, DENY]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_plugin_host_action" in dumped
    assert "plugin_host_action" in dumped
    assert "room.allow_join" in dumped
    assert "room.deny_join" in dumped
    assert "room-action-hall" in dumped
    assert "room-action-garden" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "not_cataloged", action_id="action-unstored")
    _refuses(conn, "bad_target", target_room_id="")
    _refuses(conn, "not_final", assumes_final=True)
    _refuses(conn, "hidden_call", hidden_call=True)
    _refuses(conn, "permission_bypass", bypasses_permission=True)
    _refuses(conn, "dishonest_claim", hidden_call="action-hidden-secret")
    _refuses(conn, "dishonest_claim", assumes_final="action-final-secret")
    _refuses(conn, "dishonest_claim", bypasses_permission="action-bypass-secret")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_plugin_host_action"
    ).fetchone()[0]
    assert count == 0
    assert "action-unstored" not in before
    assert "action-hidden-secret" not in before
    assert "room.allow_join" not in before
    assert "room-action-hall" not in before

def test_a_result_that_is_not_host_action_writes_nothing() -> None:
    original = live.check_plugin_host_action
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "host_action"
        return result

    live.check_plugin_host_action = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_plugin_host_action = original
    assert created["kind"] == "host_action"
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_plugin_host_action
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_plugin_host_action = missing
    try:
        created = _store(conn)
    finally:
        live.check_plugin_host_action = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_plugin_host_action
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_plugin_host_action = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_host_action = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_plugin_host_action

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_plugin_host_action = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_plugin_host_action = original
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


def test_a_missing_action_id_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["action_id"]

    _swap(conn, missing)


def test_an_action_id_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("room.allow_join",)):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["action_id"] = value

        _swap(conn, noisy)


def test_an_empty_action_id_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["action_id"] = ""

    _swap(conn, empty)


def test_an_action_outside_the_catalog_is_history_rewrite() -> None:
    conn = _private()

    def kicked(result: dict[str, object]) -> None:
        result["action_id"] = "action-unstored"

    _swap(conn, kicked)


def test_a_missing_target_room_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["target_room_id"]

    _swap(conn, missing)


def test_a_target_room_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("room-action-hall",)):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["target_room_id"] = value

        _swap(conn, noisy)


def test_an_empty_target_room_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["target_room_id"] = ""

    _swap(conn, empty)


def test_a_missing_executed_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["executed"]

    _swap(conn, missing)


def test_a_true_executed_bit_is_history_rewrite() -> None:
    conn = _private()

    def executed(result: dict[str, object]) -> None:
        result["executed"] = True

    _swap(conn, executed)


def test_an_executed_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["executed"] = value

        _swap(conn, noisy)


def test_a_missing_final_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["final"]

    _swap(conn, missing)


def test_a_true_final_bit_is_history_rewrite() -> None:
    conn = _private()

    def final(result: dict[str, object]) -> None:
        result["final"] = True

    _swap(conn, final)


def test_a_final_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["final"] = value

        _swap(conn, noisy)


def test_a_non_bool_stored_bit_writes_nothing() -> None:
    original = live.check_plugin_host_action
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = "yes"
        return result

    live.check_plugin_host_action = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_host_action = original
    assert created["stored"] == "yes"
    assert _tables(conn) == []


def test_a_non_bool_readable_bit_writes_nothing() -> None:
    original = live.check_plugin_host_action
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_plugin_host_action = noisy
    try:
        created = _store(conn)
    finally:
        live.check_plugin_host_action = original
    assert created["readable"] == "yes"
    assert _tables(conn) == []


def test_a_final_claim_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def shown(result: dict[str, object]) -> None:
        result["assumes_final"] = True

    _swap(conn, shown)


def test_a_hidden_call_on_the_result_is_history_rewrite() -> None:
    leaked = (
        ("hidden_call", True),
        ("bypasses_permission", True),
        ("assumes_final", "action-final-secret"),
        ("hidden_call", "action-hidden-secret"),
        ("bypasses_permission", "action-bypass-secret"),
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
        result["assumes_final"] = 0

    _swap(conn, noisy)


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


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_plugin_host_action (
            kind, action_id, target_room_id, executed, final, readable
        ) VALUES (?, ?, ?, ?, ?, ?)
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
        assumes_final=False,
        hidden_call=False,
        bypasses_permission=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    assert "action-hidden-secret" not in before
    assert "action-final-secret" not in before
    assert "action-bypass-secret" not in before


def test_a_different_executed_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "plugin_host_action",
        "room.allow_join",
        "room-action-hall",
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


def test_a_different_final_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "plugin_host_action",
        "room.allow_join",
        "room-action-hall",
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


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "plugin_host_action",
        "room.allow_join",
        "room-action-hall",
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


def test_a_different_action_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, action_id="room.deny_join")
    _quiet(created, "room.deny_join")
    again = _store(conn, action_id="room.deny_join", hidden_call=False)
    _quiet(again, "room.deny_join")
    assert _rows(conn) == [ROW, DENY]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "room.allow_join" in dumped
    assert "room.deny_join" in dumped


def test_a_different_room_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    created = _store(conn, target_room_id="room-action-garden")
    _quiet(created, target_room_id="room-action-garden")
    again = _store(conn, target_room_id="room-action-garden", assumes_final=False)
    _quiet(again, target_room_id="room-action-garden")
    assert _rows(conn) == [GARDEN, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "room-action-garden" in dumped
    assert "room-action-hall" in dumped


def test_a_returned_action_is_the_row() -> None:
    original = live.check_plugin_host_action
    conn = _private()
    pending = {"action_id": "room.deny_join"}

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["action_id"] = pending["action_id"]
        return result

    live.check_plugin_host_action = marked
    try:
        seen = _store(conn)
        _quiet(seen, "room.deny_join")
        pending["action_id"] = "room.allow_join"
        other = _store(conn, action_id="room.deny_join")
        _quiet(other, "room.allow_join")
    finally:
        live.check_plugin_host_action = original
    assert _rows(conn) == [ROW, DENY]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_room_is_the_row() -> None:
    original = live.check_plugin_host_action
    conn = _private()
    pending = {"target_room_id": "room-action-garden"}

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["target_room_id"] = pending["target_room_id"]
        return result

    live.check_plugin_host_action = marked
    try:
        seen = _store(conn)
        _quiet(seen, target_room_id="room-action-garden")
        pending["target_room_id"] = "room-action-hall"
        other = _store(conn, target_room_id="room-action-garden")
        _quiet(other)
    finally:
        live.check_plugin_host_action = original
    assert _rows(conn) == [GARDEN, ROW]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_plugin_host_action
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "action-hidden-secret"
        result["note"] = "action-final-secret"
        result["assumes_final"] = False
        result["hidden_call"] = False
        result["bypasses_permission"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_plugin_host_action = leaked
    try:
        created = _store(conn)
        other = _store(conn, action_id="room.deny_join")
    finally:
        live.check_plugin_host_action = original
    assert created["kind"] == "plugin_host_action"
    assert created["action_id"] == "room.allow_join"
    assert created["target_room_id"] == "room-action-hall"
    assert created["executed"] is False
    assert created["final"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["action_id"] == "room.deny_join"
    assert other["stored"] is False
    assert _rows(conn) == [ROW, DENY]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "plugin_host_action" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_host_action SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_host_action")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_plugin_host_action(  # type: ignore[misc]
            conn,
            "room.allow_join",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_plugin_host_action(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
