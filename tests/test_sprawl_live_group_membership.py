from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_group_membership as memberships  # noqa: E402
import sprawl_live_group_membership as live  # noqa: E402


COLUMNS = [
    "group_id",
    "identity_id",
    "membership_state",
    "active",
    "may_hold_role",
    "readable",
]

ACTIVE_ROW = ("group-seat", "identity-seat", "active", 1, 1, 1)
INVITED_ROW = ("group-seat", "identity-seat", "invited", 0, 0, 1)
SUSPENDED_ROW = ("group-seat", "identity-seat", "suspended", 0, 0, 1)
REMOVED_ROW = ("group-seat", "identity-seat", "removed", 0, 0, 1)
OTHER_ROW = ("group-seat", "identity-other", "active", 1, 1, 1)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-group-membership-")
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
        "group_id": "group-seat",
        "identity_id": "identity-seat",
        "membership_state": "active",
        "deleted": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_group_membership(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT group_id, identity_id, membership_state,
                   active, may_hold_role, readable
            FROM live_group_membership
            ORDER BY group_id, identity_id, membership_state
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except memberships.MembershipError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "signature" not in result
    assert "balance" not in result
    assert "deleted" not in result


def _stays_off(dumped: str) -> None:
    assert "kept" not in dumped
    assert "identity-gone" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped


def test_an_active_membership_records_the_membership() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert created["group_id"] == "group-seat"
    assert created["identity_id"] == "identity-seat"
    assert created["membership_state"] == "active"
    assert created["active"] is True
    assert created["may_hold_role"] is True
    assert created["kind"] == "membership"
    assert _tables(conn) == ["live_group_membership"]
    assert "live_group" not in _tables(conn)
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_group_membership)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "signature" not in lowered
        assert "deleted" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, deleted="kept")
    _quiet(again)
    assert again["membership_state"] == "active"
    assert again["active"] is True
    assert again["may_hold_role"] is True
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "deleted", membership_state="removed", deleted=True, identity_id="identity-gone")
    _refuses(conn, "bad_state", membership_state="left")
    _refuses(conn, "bad_state", membership_state="deleted")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    invited = _store(conn, membership_state="invited")
    _quiet(invited)
    assert invited["active"] is False
    assert invited["may_hold_role"] is False
    assert invited["readable"] is True
    suspended = _store(conn, membership_state="suspended")
    _quiet(suspended)
    assert suspended["active"] is False
    assert suspended["may_hold_role"] is False
    removed = _store(conn, membership_state="removed")
    _quiet(removed)
    assert removed["membership_state"] == "removed"
    assert removed["active"] is False
    assert removed["may_hold_role"] is False
    assert removed["readable"] is True
    repeat_removed = _store(conn, membership_state="removed", deleted=False)
    _quiet(repeat_removed)
    other = _store(conn, identity_id="identity-other")
    _quiet(other)
    assert other["active"] is True
    assert other["may_hold_role"] is True
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "id_missing", group_id="")
    _refuses(conn, "id_missing", identity_id=None)
    assert _rows(conn) == [
        OTHER_ROW,
        ACTIVE_ROW,
        INVITED_ROW,
        REMOVED_ROW,
        SUSPENDED_ROW,
    ]
    dumped = _dump(conn)
    assert "group-seat" in dumped
    assert "identity-seat" in dumped
    assert "identity-other" in dumped
    assert "invited" in dumped
    assert "suspended" in dumped
    assert "removed" in dumped
    _stays_off(dumped)


def test_a_refused_membership_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("id_missing", {"group_id": ""}),
        ("id_missing", {"group_id": None}),
        ("id_missing", {"identity_id": ""}),
        ("id_missing", {"identity_id": None}),
        ("bad_state", {"membership_state": ""}),
        ("bad_state", {"membership_state": None}),
        ("bad_state", {"membership_state": "left"}),
        ("bad_state", {"membership_state": "ACTIVE"}),
        ("bad_state", {"membership_state": "deleted"}),
        ("deleted", {"deleted": True, "membership_state": "removed", "identity_id": "identity-gone"}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    assert "group-seat" not in dumped
    _stays_off(dumped)

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "deleted", deleted=True, membership_state="active", identity_id="identity-gone")
    _refuses(conn, "bad_state", membership_state="left")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "id_missing", group_id="")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_group_membership").fetchone()[0] == 0


def test_a_different_active_or_readable_fact_leaves_the_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_group_membership (
            group_id, identity_id, membership_state, active, may_hold_role, readable
        ) VALUES ('group-seat', 'identity-seat', 'active', 0, 1, 1)
        """
    )
    conn.execute(
        """
        INSERT INTO live_group_membership (
            group_id, identity_id, membership_state, active, may_hold_role, readable
        ) VALUES ('group-seat', 'identity-seat', 'invited', 0, 0, 0)
        """
    )
    conn.execute(
        """
        INSERT INTO live_group_membership (
            group_id, identity_id, membership_state, active, may_hold_role, readable
        ) VALUES ('group-seat', 'identity-other', 'active', 1, 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    _refuses(conn, "history_rewrite", membership_state="invited")
    _refuses(conn, "history_rewrite", identity_id="identity-other")
    _refuses(conn, "deleted", deleted=True, identity_id="identity-gone")
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [
        ("group-seat", "identity-other", "active", 1, 0, 1),
        ("group-seat", "identity-seat", "active", 0, 1, 1),
        ("group-seat", "identity-seat", "invited", 0, 0, 0),
    ]
    other = _store(conn, identity_id="identity-fresh")
    _quiet(other)
    assert other["active"] is True
    assert other["may_hold_role"] is True
    assert _rows(conn) == [
        ("group-seat", "identity-fresh", "active", 1, 1, 1),
        ("group-seat", "identity-other", "active", 1, 0, 1),
        ("group-seat", "identity-seat", "active", 0, 1, 1),
        ("group-seat", "identity-seat", "invited", 0, 0, 0),
    ]
    _stays_off(_dump(conn))


def test_a_flag_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_membership
    for field in ("active", "may_hold_role", "readable"):
        conn = _private()

        def not_a_bool(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = "yes"
            return result

        live.check_membership = not_a_bool
        try:
            created = _store(conn)
        finally:
            live.check_membership = original
        assert created[field] == "yes"
        assert created["stored"] is False
        assert _tables(conn) == []
        dumped = _dump(conn)
        assert "group-seat" not in dumped
        _stays_off(dumped)


def test_a_recorded_string_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_membership
    for field in ("group_id", "identity_id", "membership_state"):
        conn = _private()

        def not_text(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = 7
            return result

        live.check_membership = not_text
        try:
            created = _store(conn)
        finally:
            live.check_membership = original
        assert created[field] == 7
        assert created["stored"] is False
        assert _tables(conn) == []
        dumped = _dump(conn)
        assert "group-seat" not in dumped
        assert "identity-seat" not in dumped

    conn = _private()

    def left_state(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["membership_state"] = "left"
        return result

    live.check_membership = left_state
    try:
        created = _store(conn)
    finally:
        live.check_membership = original
    assert created["membership_state"] == "left"
    assert created["stored"] is False
    assert _tables(conn) == []
    assert "group-seat" not in _dump(conn)


def test_a_membership_that_is_not_readable_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_membership

    def hidden(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_membership = hidden
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_membership = original

    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_membership = hidden
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [ACTIVE_ROW]
        _stays_off(_dump(conn))
    finally:
        live.check_membership = original


def test_an_active_fact_that_disagrees_with_the_state_is_history_rewrite() -> None:
    original = live.check_membership
    for state, active in (("active", False), ("invited", True), ("removed", True)):
        conn = _private()

        def disagree(
            *,
            _state: str = state,
            _active: bool = active,
            **kwargs: object,
        ) -> dict[str, object]:
            result = original(**kwargs)
            result["membership_state"] = _state
            result["active"] = _active
            return result

        live.check_membership = disagree
        try:
            _refuses(conn, "history_rewrite")
            assert _tables(conn) == []
        finally:
            live.check_membership = original

    conn = _private()
    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes

    def active_is_quiet(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["active"] = False
        return result

    live.check_membership = active_is_quiet
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [ACTIVE_ROW]
    finally:
        live.check_membership = original


def test_a_role_fact_that_disagrees_with_active_is_history_rewrite() -> None:
    original = live.check_membership
    conn = _private()

    def no_role(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["may_hold_role"] = False
        return result

    live.check_membership = no_role
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_membership = original

    kept = _store(conn, membership_state="invited")
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes

    def invited_holds_a_role(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["may_hold_role"] = True
        return result

    live.check_membership = invited_holds_a_role
    try:
        _refuses(conn, "history_rewrite", membership_state="invited")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [INVITED_ROW]
    finally:
        live.check_membership = original


def test_a_stored_membership_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_membership

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_membership = stored
    try:
        _refuses(conn, "history_rewrite", identity_id="identity-other")
        assert _tables(conn) == []
    finally:
        live.check_membership = original

    kept = _store(conn, identity_id="identity-other")
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_membership = stored
    try:
        _refuses(conn, "history_rewrite", identity_id="identity-other")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [OTHER_ROW]
    finally:
        live.check_membership = original


def test_a_balance_fact_is_history_rewrite() -> None:
    original = live.check_membership
    for field in ("holds_sol", "writes_balance", "routes_sol"):
        conn = _private()

        def changed(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = True
            return result

        live.check_membership = changed
        try:
            _refuses(conn, "history_rewrite")
            assert _tables(conn) == []
        finally:
            live.check_membership = original

    conn = _private()
    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes

    def holds(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_membership = holds
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [ACTIVE_ROW]
    finally:
        live.check_membership = original


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "deleted", deleted=True, identity_id="identity-gone")
    assert "live_group_membership" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [ACTIVE_ROW]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_group_membership SET readable = 0",
        "DELETE FROM live_group_membership",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_group_membership_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_group_membership(conn, "group-seat")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("membership")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_group_membership.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
