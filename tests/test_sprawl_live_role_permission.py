from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_role_permission as live  # noqa: E402
import sprawl_role_permission as permissions  # noqa: E402


COLUMNS = [
    "group_id",
    "role_id",
    "identity_id",
    "permission",
    "action",
    "excluded",
    "delisted",
]

OBSERVE_KICK = (
    "group-seat",
    "role-guide",
    "identity-seat",
    "room.kick",
    "observe",
    0,
    0,
)
EXCLUDE_KICK = (
    "group-seat",
    "role-guide",
    "identity-seat",
    "room.kick",
    "exclude",
    1,
    0,
)
OBSERVE_DELETE = (
    "group-seat",
    "role-guide",
    "identity-seat",
    "room.delete",
    "observe",
    0,
    0,
)
EXCLUDE_ADMIN = (
    "group-seat",
    "role-guide",
    "identity-seat",
    "group.admin",
    "exclude",
    1,
    0,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-role-permission-")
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
        "role_id": "role-guide",
        "identity_id": "identity-seat",
        "membership_state": "active",
        "permission": "room.kick",
        "action": "observe",
        "display_only": False,
        "drops_permission": False,
        "implied": False,
        "staff_grant_live": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_role_permission(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT group_id, role_id, identity_id, permission, action,
                   excluded, delisted
            FROM live_role_permission
            ORDER BY group_id, role_id, identity_id, permission, action
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except permissions.PermissionError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result["stored"] is False
    assert result["delisted"] is False
    assert result["merged"] is False
    assert result["staff_exclusion"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "signature" not in result
    assert "balance" not in result
    assert "display_only" not in result


def _stays_off(dumped: str) -> None:
    assert "identity-staff" not in dumped
    assert "identity-implied" not in dumped
    assert "identity-gone" not in dumped
    assert "room.ban" not in dumped
    assert "display" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped


def test_an_observed_permission_records_the_permission() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert created["permission"] == "room.kick"
    assert created["action"] == "observe"
    assert created["granted"] == ["room.kick"]
    assert "room.delete" not in created["granted"]
    assert created["excluded_by_permission"] is False
    assert created["delisted"] is False
    assert _tables(conn) == ["live_role_permission"]
    assert "live_group_role" not in _tables(conn)
    assert "live_group_membership" not in _tables(conn)
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_role_permission)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "signature" not in lowered
        assert "display" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, display_only=True, staff_grant_live=True)
    _quiet(again)
    assert again["permission"] == "room.kick"
    assert again["action"] == "observe"
    assert again["granted"] == ["room.kick"]
    assert again["excluded_by_permission"] is False
    assert again["delisted"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    other_action = _store(conn, action="grant")
    _quiet(other_action)
    assert other_action["action"] == "grant"
    assert other_action["stored"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(
        conn,
        "staff_grant",
        identity_id="identity-staff",
        action="exclude",
        staff_grant_live=True,
    )
    _refuses(conn, "merged_key", identity_id="identity-implied", implied=True)
    _refuses(conn, "not_active", membership_state="invited")
    _refuses(conn, "unknown_permission", permission="room.ban")
    _refuses(conn, "display_reduces", display_only=True, drops_permission=True)
    _refuses(conn, "id_missing", identity_id="")
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    excluded = _store(conn, action="exclude")
    _quiet(excluded)
    assert excluded["action"] == "exclude"
    assert excluded["permission"] == "room.kick"
    assert excluded["granted"] == ["room.kick"]
    assert excluded["excluded_by_permission"] is True
    assert excluded["delisted"] is False
    assert excluded["staff_exclusion"] is False
    deleted = _store(conn, permission="room.delete")
    _quiet(deleted)
    assert deleted["permission"] == "room.delete"
    assert deleted["granted"] == ["room.delete"]
    assert "room.kick" not in deleted["granted"]
    assert deleted["excluded_by_permission"] is False
    admin = _store(conn, permission="group.admin", action="exclude")
    _quiet(admin)
    assert admin["permission"] == "group.admin"
    assert admin["action"] == "exclude"
    assert admin["excluded_by_permission"] is True
    assert admin["delisted"] is False
    repeat_exclude = _store(conn, action="exclude", display_only=True)
    _quiet(repeat_exclude)
    assert repeat_exclude["excluded_by_permission"] is True
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "id_missing", group_id=None)
    _refuses(conn, "id_missing", role_id="")
    assert _rows(conn) == [
        EXCLUDE_ADMIN,
        OBSERVE_DELETE,
        EXCLUDE_KICK,
        OBSERVE_KICK,
    ]
    dumped = _dump(conn)
    assert "room.kick" in dumped
    assert "room.delete" in dumped
    assert "group.admin" in dumped
    assert "identity-seat" in dumped
    _stays_off(dumped)


def test_a_refused_permission_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("id_missing", {"group_id": ""}),
        ("id_missing", {"group_id": None}),
        ("id_missing", {"role_id": ""}),
        ("id_missing", {"role_id": None}),
        ("id_missing", {"identity_id": ""}),
        ("id_missing", {"identity_id": None}),
        ("not_active", {"membership_state": "invited"}),
        ("not_active", {"membership_state": "suspended"}),
        ("not_active", {"membership_state": "removed"}),
        ("unknown_permission", {"permission": "room.ban"}),
        ("unknown_permission", {"permission": ""}),
        ("unknown_permission", {"permission": None}),
        ("merged_key", {"implied": True, "identity_id": "identity-implied"}),
        (
            "display_reduces",
            {"display_only": True, "drops_permission": True},
        ),
        (
            "staff_grant",
            {
                "identity_id": "identity-staff",
                "permission": "room.kick",
                "action": "exclude",
                "staff_grant_live": True,
            },
        ),
        (
            "staff_grant",
            {
                "identity_id": "identity-staff",
                "permission": "group.admin",
                "action": "exclude",
                "staff_grant_live": True,
            },
        ),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    quiet = _store(conn, action="grant")
    _quiet(quiet)
    assert quiet["action"] == "grant"
    assert _tables(conn) == []
    dumped = _dump(conn)
    assert "identity-seat" not in dumped
    assert "room.kick" not in dumped
    _stays_off(dumped)

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "staff_grant", identity_id="identity-staff", action="exclude", staff_grant_live=True)
    _refuses(conn, "merged_key", implied=True, identity_id="identity-implied")
    _refuses(conn, "not_active", membership_state="removed")
    _refuses(conn, "unknown_permission", permission="room.ban")
    _refuses(conn, "display_reduces", drops_permission=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "id_missing", role_id="")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_role_permission").fetchone()[0] == 0


def test_a_different_excluded_or_delisted_fact_leaves_the_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_role_permission (
            group_id, role_id, identity_id, permission, action, excluded, delisted
        ) VALUES (
            'group-seat', 'role-guide', 'identity-seat', 'room.kick', 'observe', 1, 0
        )
        """
    )
    conn.execute(
        """
        INSERT INTO live_role_permission (
            group_id, role_id, identity_id, permission, action, excluded, delisted
        ) VALUES (
            'group-seat', 'role-guide', 'identity-seat', 'room.kick', 'exclude', 0, 0
        )
        """
    )
    conn.execute(
        """
        INSERT INTO live_role_permission (
            group_id, role_id, identity_id, permission, action, excluded, delisted
        ) VALUES (
            'group-seat', 'role-guide', 'identity-seat', 'room.delete', 'observe', 0, 1
        )
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    _refuses(conn, "history_rewrite", action="exclude")
    _refuses(conn, "history_rewrite", permission="room.delete")
    _refuses(
        conn,
        "staff_grant",
        identity_id="identity-staff",
        action="exclude",
        staff_grant_live=True,
    )
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [
        (
            "group-seat",
            "role-guide",
            "identity-seat",
            "room.delete",
            "observe",
            0,
            1,
        ),
        (
            "group-seat",
            "role-guide",
            "identity-seat",
            "room.kick",
            "exclude",
            0,
            0,
        ),
        (
            "group-seat",
            "role-guide",
            "identity-seat",
            "room.kick",
            "observe",
            1,
            0,
        ),
    ]
    other = _store(conn, permission="room.mute")
    _quiet(other)
    assert other["permission"] == "room.mute"
    assert other["excluded_by_permission"] is False
    assert other["delisted"] is False
    assert _rows(conn) == [
        (
            "group-seat",
            "role-guide",
            "identity-seat",
            "room.delete",
            "observe",
            0,
            1,
        ),
        (
            "group-seat",
            "role-guide",
            "identity-seat",
            "room.kick",
            "exclude",
            0,
            0,
        ),
        (
            "group-seat",
            "role-guide",
            "identity-seat",
            "room.kick",
            "observe",
            1,
            0,
        ),
        (
            "group-seat",
            "role-guide",
            "identity-seat",
            "room.mute",
            "observe",
            0,
            0,
        ),
    ]
    _stays_off(_dump(conn))


def test_a_flag_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_role_permission
    for field in (
        "excluded_by_permission",
        "delisted",
        "merged",
        "staff_exclusion",
    ):
        conn = _private()

        def not_a_bool(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = "yes"
            return result

        live.check_role_permission = not_a_bool
        try:
            created = _store(conn)
        finally:
            live.check_role_permission = original
        assert created[field] == "yes"
        assert created["stored"] is False
        assert _tables(conn) == []
        dumped = _dump(conn)
        assert "identity-seat" not in dumped
        _stays_off(dumped)

    conn = _private()

    def granted_text(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["granted"] = "room.kick"
        return result

    live.check_role_permission = granted_text
    try:
        created = _store(conn)
    finally:
        live.check_role_permission = original
    assert created["granted"] == "room.kick"
    assert created["stored"] is False
    assert _tables(conn) == []
    assert "identity-seat" not in _dump(conn)


def test_a_recorded_string_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_role_permission
    for field in ("group_id", "role_id", "identity_id", "permission", "action"):
        conn = _private()

        def not_text(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = 7
            return result

        live.check_role_permission = not_text
        try:
            created = _store(conn)
        finally:
            live.check_role_permission = original
        assert created[field] == 7
        assert created["stored"] is False
        assert _tables(conn) == []
        dumped = _dump(conn)
        assert "identity-seat" not in dumped

    conn = _private()

    def assigned(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["action"] = "grant"
        return result

    live.check_role_permission = assigned
    try:
        created = _store(conn)
    finally:
        live.check_role_permission = original
    assert created["action"] == "grant"
    assert created["stored"] is False
    assert _tables(conn) == []
    assert "identity-seat" not in _dump(conn)

    conn = _private()

    def unknown(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["permission"] = "room.ban"
        result["granted"] = ["room.ban"]
        return result

    live.check_role_permission = unknown
    try:
        created = _store(conn)
    finally:
        live.check_role_permission = original
    assert created["permission"] == "room.ban"
    assert created["stored"] is False
    assert _tables(conn) == []
    assert "room.ban" not in _dump(conn)


def test_a_delisted_node_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_role_permission

    def delisted(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["delisted"] = True
        return result

    live.check_role_permission = delisted
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_role_permission = original

    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_role_permission = delisted
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [OBSERVE_KICK]
        _stays_off(_dump(conn))
    finally:
        live.check_role_permission = original


def test_an_excluded_fact_that_disagrees_is_history_rewrite() -> None:
    original = live.check_role_permission
    conn = _private()

    def observe_excludes(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["excluded_by_permission"] = True
        return result

    live.check_role_permission = observe_excludes
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_role_permission = original

    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes

    def exclude_does_not(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["action"] = "exclude"
        result["excluded_by_permission"] = False
        return result

    live.check_role_permission = exclude_does_not
    try:
        _refuses(conn, "history_rewrite", action="exclude")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [OBSERVE_KICK]
    finally:
        live.check_role_permission = original


def test_a_merged_permission_is_history_rewrite() -> None:
    original = live.check_role_permission
    conn = _private()

    def merged(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["granted"] = ["room.kick", "room.delete"]
        result["merged"] = True
        return result

    live.check_role_permission = merged
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_role_permission = original

    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes

    def extra(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["granted"] = ["room.kick", "room.delete"]
        return result

    live.check_role_permission = extra
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [OBSERVE_KICK]
        assert "room.delete" not in _dump(conn)
    finally:
        live.check_role_permission = original


def test_a_staff_exclusion_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_role_permission

    def staff(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["staff_exclusion"] = True
        return result

    live.check_role_permission = staff
    try:
        _refuses(conn, "history_rewrite", identity_id="identity-staff")
        assert _tables(conn) == []
    finally:
        live.check_role_permission = original

    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_role_permission = staff
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [OBSERVE_KICK]
        assert "identity-staff" not in _dump(conn)
    finally:
        live.check_role_permission = original


def test_a_stored_permission_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_role_permission

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_role_permission = stored
    try:
        _refuses(conn, "history_rewrite", permission="room.mute")
        assert _tables(conn) == []
    finally:
        live.check_role_permission = original

    kept = _store(conn, permission="room.mute")
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_role_permission = stored
    try:
        _refuses(conn, "history_rewrite", permission="room.mute")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [
            (
                "group-seat",
                "role-guide",
                "identity-seat",
                "room.mute",
                "observe",
                0,
                0,
            ),
        ]
    finally:
        live.check_role_permission = original


def test_a_balance_fact_is_history_rewrite() -> None:
    original = live.check_role_permission
    for field in ("holds_sol", "writes_balance", "routes_sol"):
        conn = _private()

        def changed(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = True
            return result

        live.check_role_permission = changed
        try:
            _refuses(conn, "history_rewrite")
            assert _tables(conn) == []
        finally:
            live.check_role_permission = original

    conn = _private()
    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes

    def holds(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_role_permission = holds
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [OBSERVE_KICK]
    finally:
        live.check_role_permission = original


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(
        conn,
        "staff_grant",
        identity_id="identity-staff",
        action="exclude",
        staff_grant_live=True,
    )
    assert "live_role_permission" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [OBSERVE_KICK]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_role_permission SET delisted = 1",
        "DELETE FROM live_role_permission",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_role_permission_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_role_permission(conn, "group-seat")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("permission")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_role_permission.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
