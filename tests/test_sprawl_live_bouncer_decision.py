"""A bouncer decision is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_bouncer_decision as bouncer  # noqa: E402
import sprawl_live_bouncer_decision as live  # noqa: E402


COLUMNS = [
    "kind",
    "identity_id",
    "room_id",
    "decision",
    "reason",
    "executed",
    "final",
    "readable",
]

ROW = (
    "bouncer_decision",
    "ada",
    "room-hall",
    "deny",
    "default_deny",
    0,
    0,
    1,
)
BLANK_IDENTITY = (
    "bouncer_decision",
    " ",
    "room-hall",
    "deny",
    "default_deny",
    0,
    0,
    1,
)
BLANK_ROOM = (
    "bouncer_decision",
    "ada",
    " ",
    "deny",
    "default_deny",
    0,
    0,
    1,
)
YARD = (
    "bouncer_decision",
    "ada",
    "room-yard",
    "deny",
    "capacity_limit_reached",
    0,
    0,
    1,
)
ALLOW = (
    "bouncer_decision",
    "bea",
    "room-hall",
    "allow",
    "allowlist_match",
    0,
    0,
    1,
)
DEFAULT_ALLOW = (
    "bouncer_decision",
    "cy",
    "room-hall",
    "allow",
    "default_allow",
    0,
    0,
    1,
)
DENYLIST = (
    "bouncer_decision",
    "dee",
    "room-hall",
    "deny",
    "denylist_match",
    0,
    0,
    1,
)
NO_SANDBOX = (
    "bouncer_decision",
    "eve",
    "room-hall",
    "deny",
    "plugin_unavailable",
    0,
    0,
    1,
)
NO_PERMISSION = (
    "bouncer_decision",
    "fay",
    "room-hall",
    "deny",
    "permission_unavailable",
    0,
    0,
    1,
)
STORED = [
    BLANK_IDENTITY,
    BLANK_ROOM,
    ROW,
    YARD,
    ALLOW,
    DEFAULT_ALLOW,
    DENYLIST,
    NO_SANDBOX,
    NO_PERMISSION,
]


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "identity_id": "ada",
        "room_id": "room-hall",
        "on_denylist": False,
        "on_allowlist": False,
        "over_capacity": False,
        "default_mode": "deny",
        "sandbox_ready": True,
        "permission_ready": True,
        "raw_traffic": False,
        "outside_storage": False,
        "assumes_final": False,
        "cross_node": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-bouncer-decision-")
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
    return live.store_bouncer_decision(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, identity_id, room_id, decision, reason, executed,
                   final, readable
            FROM live_bouncer_decision
            ORDER BY identity_id, room_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except bouncer.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    identity_id: str = "ada",
    room_id: str = "room-hall",
    decision: str = "deny",
    reason: str = "default_deny",
) -> None:
    assert result == {
        "kind": "bouncer_decision",
        "readable": True,
        "stored": False,
        "executed": False,
        "final": False,
        "decision": decision,
        "reason": reason,
        "identity_id": identity_id,
        "room_id": room_id,
    }
    assert "on_denylist" not in result
    assert "on_allowlist" not in result
    assert "over_capacity" not in result
    assert "sandbox_ready" not in result
    assert "permission_ready" not in result
    assert "default_mode" not in result
    assert "raw_traffic" not in result
    assert "outside_storage" not in result
    assert "assumes_final" not in result
    assert "cross_node" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "session_id" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "bouncer-identity-secret" not in rendered
    assert "bouncer-room-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "bouncer-identity-secret" not in dumped
    assert "bouncer-room-unstored" not in dumped
    assert "on_denylist" not in dumped
    assert "on_allowlist" not in dumped
    assert "over_capacity" not in dumped
    assert "sandbox_ready" not in dumped
    assert "permission_ready" not in dumped
    assert "default_mode" not in dumped
    assert "raw_traffic" not in dumped
    assert "outside_storage" not in dumped
    assert "assumes_final" not in dumped
    assert "cross_node" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "session_id" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_identity", identity_id="", room_id="", on_denylist=1)
    _refuses(conn, "bad_identity", identity_id=None)
    _refuses(conn, "bad_identity", identity_id=1)
    _refuses(conn, "bad_room", room_id="")
    _refuses(conn, "bad_room", room_id=None)
    _refuses(conn, "dishonest_claim", on_denylist=1)
    _refuses(conn, "dishonest_claim", on_denylist="bouncer-identity-secret")
    _refuses(conn, "dishonest_claim", on_allowlist="yes")
    _refuses(conn, "dishonest_claim", over_capacity=None)
    _refuses(conn, "dishonest_claim", sandbox_ready=0)
    _refuses(conn, "dishonest_claim", permission_ready="no")
    _refuses(conn, "bad_mode", default_mode="maybe", raw_traffic=True)
    _refuses(conn, "bad_mode", default_mode="")
    _refuses(conn, "bad_mode", default_mode="bouncer-room-unstored")
    _refuses(conn, "bad_mode", default_mode=None)
    _refuses(conn, "raw_traffic", raw_traffic=True, outside_storage=True)
    _refuses(conn, "outside_storage", outside_storage=True, assumes_final=True)
    _refuses(conn, "not_final", assumes_final=True, cross_node=True)
    _refuses(conn, "deferred", cross_node=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def _record_each(conn: sqlite3.Connection) -> None:
    blank_identity = _store(conn, identity_id=" ")
    _quiet(blank_identity, " ")
    blank_room = _store(conn, room_id=" ")
    _quiet(blank_room, room_id=" ")
    yard = _store(
        conn,
        room_id="room-yard",
        over_capacity=True,
        default_mode="allow",
    )
    _quiet(yard, room_id="room-yard", reason="capacity_limit_reached")
    allowed = _store(
        conn,
        identity_id="bea",
        on_allowlist=True,
        over_capacity=True,
        default_mode="deny",
    )
    _quiet(
        allowed,
        "bea",
        decision="allow",
        reason="allowlist_match",
    )
    opened = _store(conn, identity_id="cy", default_mode="allow")
    _quiet(opened, "cy", decision="allow", reason="default_allow")
    listed = _store(
        conn,
        identity_id="dee",
        on_denylist=True,
        on_allowlist=True,
        over_capacity=True,
        default_mode="allow",
    )
    _quiet(listed, "dee", reason="denylist_match")
    closed = _store(
        conn,
        identity_id="eve",
        sandbox_ready=False,
        on_denylist=True,
        on_allowlist=True,
        default_mode="allow",
    )
    _quiet(closed, "eve", reason="plugin_unavailable")
    blocked = _store(
        conn,
        identity_id="fay",
        permission_ready=False,
        on_denylist=True,
        default_mode="allow",
    )
    _quiet(blocked, "fay", reason="permission_unavailable")


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_bouncer_decision"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_bouncer_decision)")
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
        assert "sandbox" not in lowered
        assert "session" not in lowered
        assert "mode" not in lowered
        assert "list" not in lowered
        assert "traffic" not in lowered
        assert "storage" not in lowered
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        on_denylist=False,
        on_allowlist=False,
        over_capacity=False,
        sandbox_ready=True,
        permission_ready=True,
        raw_traffic=False,
        outside_storage=False,
        assumes_final=False,
        cross_node=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _record_each(conn)
    repeat = _store(
        conn,
        identity_id="bea",
        on_allowlist=True,
        holds_sol=False,
        routes_sol=False,
    )
    _quiet(repeat, "bea", decision="allow", reason="allowlist_match")
    blank_again = _store(conn, identity_id=" ", raw_traffic=False)
    _quiet(blank_again, " ")
    room_again = _store(conn, room_id=" ", outside_storage=False)
    _quiet(room_again, room_id=" ")
    changed = _dump(conn)
    changed_count = conn.total_changes
    _refuses(
        conn,
        "history_rewrite",
        on_allowlist=True,
        over_capacity=True,
        default_mode="deny",
    )
    assert _dump(conn) == changed
    assert conn.total_changes == changed_count
    _refuse_all(conn)
    assert _rows(conn) == STORED
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_bouncer_decision" in dumped
    assert "bouncer_decision" in dumped
    assert "default_deny" in dumped
    assert "allowlist_match" in dumped
    assert "denylist_match" in dumped
    assert "capacity_limit_reached" in dumped
    assert "default_allow" in dumped
    assert "plugin_unavailable" in dumped
    assert "permission_unavailable" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_identity", identity_id="")
    _refuses(conn, "bad_room", room_id="")
    _refuses(conn, "bad_mode", default_mode="bouncer-room-unstored")
    _refuses(conn, "raw_traffic", raw_traffic=True)
    _refuses(conn, "outside_storage", outside_storage=True)
    _refuses(conn, "not_final", assumes_final=True)
    _refuses(conn, "deferred", cross_node=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", on_denylist="bouncer-identity-secret")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_bouncer_decision"
    ).fetchone()[0]
    assert count == 0
    assert "bouncer-identity-secret" not in before
    assert "bouncer-room-unstored" not in before


def test_a_result_that_is_not_a_decision_writes_nothing() -> None:
    original = live.check_bouncer_decision
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "bouncer"
        return result

    live.check_bouncer_decision = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_bouncer_decision = original
    assert created["kind"] == "bouncer"
    assert _tables(conn) == []


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_bouncer_decision
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_bouncer_decision = missing
    try:
        created = _store(conn)
    finally:
        live.check_bouncer_decision = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_bouncer_decision
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_bouncer_decision = noisy
    try:
        created = _store(conn)
    finally:
        live.check_bouncer_decision = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_bouncer_decision
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_bouncer_decision = missing
    try:
        created = _store(conn)
    finally:
        live.check_bouncer_decision = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_bouncer_decision
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_bouncer_decision = noisy
    try:
        created = _store(conn)
    finally:
        live.check_bouncer_decision = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_bouncer_decision
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_bouncer_decision = missing
    try:
        created = _store(conn)
    finally:
        live.check_bouncer_decision = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_bouncer_decision
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_bouncer_decision = noisy
    try:
        created = _store(conn)
    finally:
        live.check_bouncer_decision = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_bouncer_decision

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_bouncer_decision = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_bouncer_decision = original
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


def test_a_missing_identity_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["identity_id"]

    _swap(conn, missing)


def test_an_empty_identity_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["identity_id"] = ""

    _swap(conn, empty)


def test_an_identity_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("ada",)):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["identity_id"] = value

        _swap(conn, noisy)


def test_a_missing_identity_before_a_bad_decision_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["identity_id"]
        result["decision"] = "maybe"

    _swap(conn, missing)


def test_a_missing_room_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["room_id"]

    _swap(conn, missing)


def test_an_empty_room_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["room_id"] = ""

    _swap(conn, empty)


def test_a_room_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("room-hall",)):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["room_id"] = value

        _swap(conn, noisy)


def test_a_missing_decision_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["decision"]

    _swap(conn, missing)


def test_an_empty_decision_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["decision"] = ""

    _swap(conn, empty)


def test_a_decision_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("deny",)):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["decision"] = value

        _swap(conn, noisy)


def test_an_unknown_decision_is_history_rewrite() -> None:
    conn = _private()

    def unknown(result: dict[str, object]) -> None:
        result["decision"] = "maybe"

    _swap(conn, unknown)


def test_a_missing_reason_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["reason"]

    _swap(conn, missing)


def test_an_empty_reason_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["reason"] = ""

    _swap(conn, empty)


def test_a_reason_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("default_deny",)):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["reason"] = value

        _swap(conn, noisy)


def test_an_unknown_reason_is_history_rewrite() -> None:
    conn = _private()

    def unknown(result: dict[str, object]) -> None:
        result["reason"] = "other"

    _swap(conn, unknown)


def test_a_mismatched_pair_is_history_rewrite() -> None:
    conn = _private()

    def mismatched(result: dict[str, object]) -> None:
        result["decision"] = "allow"

    _swap(conn, mismatched)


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


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "on_denylist",
        "on_allowlist",
        "over_capacity",
        "sandbox_ready",
        "permission_ready",
        "default_mode",
        "raw_traffic",
        "outside_storage",
        "assumes_final",
        "cross_node",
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
        result["on_denylist"] = 0

    _swap(conn, noisy)


def test_a_default_mode_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["default_mode"] = "deny"

    _swap(conn, named)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_bouncer_decision (
            kind, identity_id, room_id, decision, reason, executed, final,
            readable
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
        on_denylist=False,
        on_allowlist=False,
        over_capacity=False,
        raw_traffic=False,
        outside_storage=False,
        assumes_final=False,
        cross_node=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    assert "bouncer-identity-secret" not in before
    assert "bouncer-room-unstored" not in before


def test_a_different_decision_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "bouncer_decision",
        "ada",
        "room-hall",
        "allow",
        "allowlist_match",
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


def test_a_different_reason_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "bouncer_decision",
        "ada",
        "room-hall",
        "deny",
        "denylist_match",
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


def test_a_different_executed_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "bouncer_decision",
        "ada",
        "room-hall",
        "deny",
        "default_deny",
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
        "bouncer_decision",
        "ada",
        "room-hall",
        "deny",
        "default_deny",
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
        "bouncer_decision",
        "ada",
        "room-hall",
        "deny",
        "default_deny",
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


def test_a_different_identity_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    allowed = _store(
        conn,
        identity_id="bea",
        on_allowlist=True,
        default_mode="deny",
    )
    _quiet(allowed, "bea", decision="allow", reason="allowlist_match")
    again = _store(
        conn,
        identity_id="bea",
        on_allowlist=True,
        holds_sol=False,
    )
    _quiet(again, "bea", decision="allow", reason="allowlist_match")
    assert _rows(conn) == [ROW, ALLOW]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_different_room_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROW)
    yard = _store(
        conn,
        room_id="room-yard",
        over_capacity=True,
        default_mode="allow",
    )
    _quiet(yard, room_id="room-yard", reason="capacity_limit_reached")
    again = _store(
        conn,
        room_id="room-yard",
        over_capacity=True,
        default_mode="allow",
        routes_sol=False,
    )
    _quiet(again, room_id="room-yard", reason="capacity_limit_reached")
    assert _rows(conn) == [ROW, YARD]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_whitespace_identity_is_a_row() -> None:
    conn = _private()
    created = _store(conn, identity_id=" ")
    _quiet(created, " ")
    again = _store(conn, identity_id=" ", holds_sol=False)
    _quiet(again, " ")
    assert _rows(conn) == [BLANK_IDENTITY]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_whitespace_room_is_a_row() -> None:
    conn = _private()
    created = _store(conn, room_id=" ")
    _quiet(created, room_id=" ")
    again = _store(conn, room_id=" ", writes_balance=False)
    _quiet(again, room_id=" ")
    assert _rows(conn) == [BLANK_ROOM]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_returned_decision_is_the_row() -> None:
    original = live.check_bouncer_decision
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["decision"] = "allow"
        result["reason"] = "allowlist_match"
        result["identity_id"] = "bea"
        return result

    live.check_bouncer_decision = marked
    try:
        seen = _store(conn)
        _quiet(seen, "bea", decision="allow", reason="allowlist_match")
    finally:
        live.check_bouncer_decision = original
    assert _rows(conn) == [ALLOW]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_bouncer_decision
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "bouncer-identity-secret"
        result["note"] = "bouncer-room-unstored"
        result["on_denylist"] = False
        result["on_allowlist"] = False
        result["over_capacity"] = False
        result["sandbox_ready"] = False
        result["permission_ready"] = False
        result["default_mode"] = False
        result["raw_traffic"] = False
        result["outside_storage"] = False
        result["assumes_final"] = False
        result["cross_node"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_bouncer_decision = leaked
    try:
        created = _store(conn)
        other = _store(
            conn,
            identity_id="bea",
            on_allowlist=True,
            default_mode="deny",
        )
    finally:
        live.check_bouncer_decision = original
    assert created["kind"] == "bouncer_decision"
    assert created["identity_id"] == "ada"
    assert created["room_id"] == "room-hall"
    assert created["decision"] == "deny"
    assert created["reason"] == "default_deny"
    assert created["executed"] is False
    assert created["final"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["identity_id"] == "bea"
    assert other["decision"] == "allow"
    assert other["reason"] == "allowlist_match"
    assert other["executed"] is False
    assert other["stored"] is False
    assert _rows(conn) == [ROW, ALLOW]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "bouncer_decision" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_bouncer_decision SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_bouncer_decision")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_a_body_is_not_a_parameter() -> None:
    conn = _private()
    try:
        live.store_bouncer_decision(  # type: ignore[call-arg]
            conn,
            identity_id="ada",
            room_id="room-hall",
            on_denylist=False,
            on_allowlist=False,
            over_capacity=False,
            default_mode="deny",
            body="bouncer-room-unstored",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_identity_is_type_error() -> None:
    conn = _private()
    try:
        live.store_bouncer_decision(  # type: ignore[call-arg]
            conn,
            room_id="room-hall",
            on_denylist=False,
            on_allowlist=False,
            over_capacity=False,
            default_mode="deny",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("identity")
    assert _tables(conn) == []


def test_a_missing_room_is_type_error() -> None:
    conn = _private()
    try:
        live.store_bouncer_decision(  # type: ignore[call-arg]
            conn,
            identity_id="ada",
            on_denylist=False,
            on_allowlist=False,
            over_capacity=False,
            default_mode="deny",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("room")
    assert _tables(conn) == []


def test_a_missing_denylist_is_type_error() -> None:
    conn = _private()
    try:
        live.store_bouncer_decision(  # type: ignore[call-arg]
            conn,
            identity_id="ada",
            room_id="room-hall",
            on_allowlist=False,
            over_capacity=False,
            default_mode="deny",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("denylist")
    assert _tables(conn) == []


def test_a_missing_mode_is_type_error() -> None:
    conn = _private()
    try:
        live.store_bouncer_decision(  # type: ignore[call-arg]
            conn,
            identity_id="ada",
            room_id="room-hall",
            on_denylist=False,
            on_allowlist=False,
            over_capacity=False,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("mode")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_bouncer_decision(  # type: ignore[misc]
            conn,
            "ada",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_bouncer_decision(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
