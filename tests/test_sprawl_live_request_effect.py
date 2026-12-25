from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_request_effect as live  # noqa: E402
import sprawl_request_effect as effect  # noqa: E402


COLUMNS = [
    "request_id",
    "request_kind",
    "request_state",
    "effect",
    "membership_state_after",
    "pending_grant",
    "active",
    "durable",
    "whitelist_removed",
    "pending_whitelist_after",
    "ongoing",
]

PENDING = (
    "req-1",
    "group.membership",
    "pending",
    "membership",
    "invited",
    1,
    0,
    0,
    0,
    0,
    0,
)
ACCEPTED = (
    "req-1",
    "group.membership",
    "accepted",
    "membership",
    "active",
    0,
    1,
    1,
    0,
    0,
    0,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-request-effect-")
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
    body: dict[str, object] = {
        "request_id": "req-1",
        "request_kind": "group.membership",
        "request_state": "pending",
        "membership_state": "invited",
        "effect": "membership",
        "leave_invited": False,
        "pending_whitelist": False,
        "durable_from_pending": False,
        "assign_role": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_request_effect(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT request_id, request_kind, request_state, effect,
                   membership_state_after, pending_grant, active, durable,
                   whitelist_removed, pending_whitelist_after, ongoing
            FROM live_request_effect
            ORDER BY request_id, request_state, effect
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except effect.RequestEffectError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result["kind"] == "request_effect"
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert result["role_assigned"] is False
    assert "signature" not in result
    assert "balance" not in result
    assert "request_id" not in result
    assert "role_id" not in result


def _stays_off(dumped: str) -> None:
    assert "friend.request" not in dumped
    assert "req-friend" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_group_membership" not in dumped
    assert "live_request\n" not in dumped
    assert "CREATE TABLE live_request " not in dumped


def test_an_effect_records_the_outcome_and_not_a_role() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert created["pending_grant"] is True
    assert created["active"] is False
    assert created["durable"] is False
    assert created["membership_state_after"] == "invited"
    assert created["ongoing"] is False
    assert _tables(conn) == ["live_request_effect"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_request_effect)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "signature" not in lowered
        assert "role" not in lowered
        assert "payload" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "kind_unsupported", request_id="req-friend", request_kind="friend.request")
    _refuses(conn, "needs_active_member", assign_role=True)
    _refuses(conn, "still_invited", leave_invited=True, request_state="accepted")
    _refuses(conn, "pending_not_durable", durable_from_pending=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "bad_effect", effect="teleport")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    accepted = _store(conn, request_state="accepted", membership_state="active")
    _quiet(accepted)
    assert accepted["active"] is True
    assert accepted["durable"] is True
    assert accepted["membership_state_after"] == "active"
    assert accepted["ongoing"] is False
    same_accept = _store(
        conn,
        request_state="accepted",
        membership_state="invited",
        assign_role=True,
        durable_from_pending=True,
    )
    _quiet(same_accept)
    assert same_accept["role_assigned"] is False
    stream = _store(
        conn,
        request_state="accepted",
        membership_state="active",
        effect="stream",
    )
    _quiet(stream)
    assert stream["ongoing"] is True
    one_shot = _store(
        conn,
        request_state="accepted",
        membership_state="active",
        effect="one_shot",
    )
    _quiet(one_shot)
    assert one_shot["ongoing"] is False
    for closed in ("declined", "expired", "revoked"):
        removed = _store(conn, request_state=closed, effect="social_link")
        _quiet(removed)
        assert removed["whitelist_removed"] is True
        assert removed["membership_state_after"] == "removed"
        assert removed["active"] is False
        assert removed["ongoing"] is False
    timed = _store(
        conn,
        request_id="req-2",
        request_state="accepted",
        membership_state="active",
        effect="timed_access",
    )
    _quiet(timed)
    assert timed["ongoing"] is True
    assert _rows(conn) == [
        ACCEPTED,
        ("req-1", "group.membership", "accepted", "one_shot", "active", 0, 1, 1, 0, 0, 0),
        ("req-1", "group.membership", "accepted", "stream", "active", 0, 1, 1, 0, 0, 1),
        ("req-1", "group.membership", "declined", "social_link", "removed", 0, 0, 0, 1, 0, 0),
        ("req-1", "group.membership", "expired", "social_link", "removed", 0, 0, 0, 1, 0, 0),
        PENDING,
        ("req-1", "group.membership", "revoked", "social_link", "removed", 0, 0, 0, 1, 0, 0),
        ("req-2", "group.membership", "accepted", "timed_access", "active", 0, 1, 1, 0, 0, 1),
    ]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "group.membership" in dumped


def test_a_pending_whitelist_is_not_a_durable_grant() -> None:
    conn = _private()
    waiting = _store(conn, pending_whitelist=True)
    _quiet(waiting)
    assert waiting["pending_whitelist_after"] is True
    assert waiting["durable"] is False
    assert waiting["pending_grant"] is True
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", pending_whitelist=False)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [
        ("req-1", "group.membership", "pending", "membership", "invited", 1, 0, 0, 0, 1, 0),
    ]
    accepted = _store(
        conn,
        request_state="accepted",
        membership_state="invited",
        pending_whitelist=True,
    )
    _quiet(accepted)
    assert accepted["pending_whitelist_after"] is False
    assert accepted["durable"] is True
    assert accepted["active"] is True
    assert accepted["membership_state_after"] == "active"


def test_a_refused_effect_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("kind_unsupported", {"request_id": "req-friend", "request_kind": "friend.request"}),
        ("bad_state", {"request_state": "open"}),
        ("bad_membership", {"membership_state": "banned"}),
        ("bad_effect", {"effect": "teleport"}),
        ("needs_active_member", {"assign_role": True}),
        ("still_invited", {"request_state": "accepted", "leave_invited": True}),
        ("pending_not_durable", {"durable_from_pending": True}),
        ("holds_sol", {"holds_sol": True, "request_id": ""}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    assert "req-1" not in dumped
    _stays_off(dumped)

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "kind_unsupported", request_id="req-friend", request_kind="friend.request")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "needs_active_member", assign_role=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_request_effect").fetchone()[0] == 0


def test_a_missing_request_id_writes_nothing() -> None:
    conn = _private()
    for missing in (None, "", 7):
        _refuses(conn, "id_missing", request_id=missing)
        assert _tables(conn) == []
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "id_missing", request_id="")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_request_effect").fetchone()[0] == 0


def test_a_changed_outcome_leaves_the_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_request_effect (
            request_id, request_kind, request_state, effect, membership_state_after,
            pending_grant, active, durable, whitelist_removed, pending_whitelist_after,
            ongoing
        ) VALUES (
            'req-1', 'group.membership', 'pending', 'membership', 'suspended',
            0, 0, 0, 0, 0, 0
        )
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    _refuses(conn, "kind_unsupported", request_id="req-friend", request_kind="friend.request")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [
        (
            "req-1",
            "group.membership",
            "pending",
            "membership",
            "suspended",
            0,
            0,
            0,
            0,
            0,
            0,
        )
    ]
    other = _store(conn, request_state="accepted", membership_state="active")
    _quiet(other)
    assert other["membership_state_after"] == "active"
    assert _rows(conn) == [
        ACCEPTED,
        (
            "req-1",
            "group.membership",
            "pending",
            "membership",
            "suspended",
            0,
            0,
            0,
            0,
            0,
            0,
        ),
    ]
    _stays_off(_dump(conn))


def test_a_flag_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_request_effect
    for field in ("pending_grant", "stored", "role_assigned", "ongoing"):
        conn = _private()

        def not_a_bool(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = "yes"
            return result

        live.check_request_effect = not_a_bool
        try:
            created = _store(conn)
        finally:
            live.check_request_effect = original
        assert created[field] == "yes"
        assert _tables(conn) == []
        dumped = _dump(conn)
        assert "req-1" not in dumped
        _stays_off(dumped)


def test_a_recorded_outcome_that_is_not_text_writes_nothing() -> None:
    original = live.check_request_effect
    conn = _private()

    def not_text(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["membership_state_after"] = 7
        return result

    live.check_request_effect = not_text
    try:
        created = _store(conn)
    finally:
        live.check_request_effect = original
    assert created["membership_state_after"] == 7
    assert created["stored"] is False
    assert _tables(conn) == []

    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "request"
        return result

    live.check_request_effect = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_request_effect = original
    assert created["kind"] == "request"
    assert _tables(conn) == []
    assert "req-1" not in _dump(conn)


def test_a_role_or_stored_claim_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_request_effect

    def claimed_role(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["role_assigned"] = True
        return result

    live.check_request_effect = claimed_role
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_request_effect = original

    def claimed_stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_request_effect = claimed_stored
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_request_effect = original

    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_request_effect = claimed_role
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [PENDING]
    finally:
        live.check_request_effect = original


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "kind_unsupported", request_id="req-friend", request_kind="friend.request")
    assert "live_request_effect" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [PENDING]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_request_effect SET membership_state_after = 'active'",
        "DELETE FROM live_request_effect",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_request_effect_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_request_effect(conn, "req-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("effect")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_request_effect.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "sprawl_group_membership" not in source
    assert "live_group_membership" not in source
