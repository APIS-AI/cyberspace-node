from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_group_role as roles  # noqa: E402
import sprawl_live_group_role as live  # noqa: E402


COLUMNS = [
    "role_id",
    "group_id",
    "role_key",
    "protected",
    "action",
    "removed",
]

OBSERVE_ROW = ("role-guide", "group-seat", "guide", 0, "observe", 0)
DELETE_ROW = ("role-guide", "group-seat", "guide", 0, "delete", 0)
DETACH_ROW = ("role-guide", "group-seat", "guide", 0, "detach", 0)
OWNER_ROW = ("role-owner", "group-seat", "owner", 1, "observe", 0)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-group-role-")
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
        "role_id": "role-guide",
        "group_id": "group-seat",
        "role_key": "guide",
        "action": "observe",
        "protected": False,
        "permissions": ["room.mute"],
        "title": "Floor guide",
        "display_name": "Desk guide",
        "title_grants_permission": False,
        "second_group": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "created_at": 909001,
        "updated_at": 909002,
    }
    body.update(overrides)
    return live.store_group_role(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT role_id, group_id, role_key, protected, action, removed
            FROM live_group_role
            ORDER BY role_id, group_id, role_key, action
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except roles.RoleError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result["removed"] is False
    assert result["stored"] is False
    assert result["title_is_permission"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "signature" not in result
    assert "balance" not in result


def _stays_off(dumped: str) -> None:
    assert "Floor guide" not in dumped
    assert "Desk guide" not in dumped
    assert "room.mute" not in dumped
    assert "room.kick" not in dumped
    assert "group.admin" not in dumped
    assert "role-locked" not in dumped
    assert "909001" not in dumped
    assert "909002" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped


def test_an_observed_role_records_the_role() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert created["role_id"] == "role-guide"
    assert created["group_id"] == "group-seat"
    assert created["role_key"] == "guide"
    assert created["protected"] is False
    assert created["action"] == "observe"
    assert created["would_delete"] is False
    assert created["would_detach"] is False
    assert created["kind"] == "role"
    assert created["title"] == "Floor guide"
    assert created["permissions"] == ["room.mute"]
    assert _tables(conn) == ["live_group_role"]
    assert "live_group" not in _tables(conn)
    assert "live_group_membership" not in _tables(conn)
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_group_role)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "signature" not in lowered
        assert "title" not in lowered
        assert "display" not in lowered
        assert "permission" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        title="Renamed guide",
        display_name="Other desk",
        permissions=["room.kick"],
    )
    _quiet(again)
    assert again["action"] == "observe"
    assert again["protected"] is False
    assert again["removed"] is False
    assert again["title"] == "Renamed guide"
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(
        conn,
        "owner_protected",
        role_id="role-locked",
        role_key="owner",
        protected=True,
        action="delete",
        permissions=None,
    )
    _refuses(
        conn,
        "owner_protected",
        role_id="role-locked",
        role_key="owner",
        protected=True,
        action="detach",
        permissions=None,
    )
    _refuses(conn, "title_is_permission", title_grants_permission=True)
    _refuses(conn, "bad_action", action="assign")
    _refuses(conn, "one_group", second_group=True)
    _refuses(conn, "owner_permissions", protected=True, permissions=[])
    _refuses(conn, "id_missing", role_id="")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    deleted = _store(conn, action="delete", permissions=["room.kick"])
    _quiet(deleted)
    assert deleted["action"] == "delete"
    assert deleted["would_delete"] is True
    assert deleted["would_detach"] is False
    assert deleted["removed"] is False
    detached = _store(conn, action="detach")
    _quiet(detached)
    assert detached["action"] == "detach"
    assert detached["would_detach"] is True
    assert detached["would_delete"] is False
    assert detached["removed"] is False
    owner = _store(
        conn,
        role_id="role-owner",
        role_key="owner",
        protected=True,
        permissions=None,
        title="Owner",
        display_name="Owner",
    )
    _quiet(owner)
    assert owner["protected"] is True
    assert owner["action"] == "observe"
    assert owner["removed"] is False
    assert owner["would_delete"] is False
    repeat_owner = _store(
        conn,
        role_id="role-owner",
        role_key="owner",
        protected=True,
        permissions=None,
        title="Owner again",
    )
    _quiet(repeat_owner)
    assert repeat_owner["protected"] is True
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "id_missing", group_id=None)
    _refuses(conn, "id_missing", role_key="")
    assert _rows(conn) == [
        DELETE_ROW,
        DETACH_ROW,
        OBSERVE_ROW,
        OWNER_ROW,
    ]
    dumped = _dump(conn)
    assert "role-guide" in dumped
    assert "role-owner" in dumped
    assert "guide" in dumped
    _stays_off(dumped)
    assert "Renamed guide" not in dumped
    assert "Other desk" not in dumped
    assert "Owner again" not in dumped


def test_a_refused_role_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("id_missing", {"role_id": ""}),
        ("id_missing", {"role_id": None}),
        ("id_missing", {"role_id": "   "}),
        ("id_missing", {"group_id": ""}),
        ("id_missing", {"group_id": None}),
        ("id_missing", {"role_key": ""}),
        ("id_missing", {"role_key": None}),
        ("bad_action", {"action": "assign"}),
        ("bad_action", {"action": ""}),
        ("bad_action", {"action": None}),
        (
            "owner_protected",
            {
                "role_id": "role-locked",
                "role_key": "owner",
                "protected": True,
                "action": "delete",
                "permissions": None,
            },
        ),
        (
            "owner_protected",
            {
                "role_id": "role-locked",
                "role_key": "owner",
                "protected": True,
                "action": "detach",
                "permissions": None,
            },
        ),
        ("title_is_permission", {"title_grants_permission": True, "title": "Owner"}),
        ("one_group", {"second_group": True}),
        ("owner_permissions", {"protected": True, "permissions": []}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    assert "role-guide" not in dumped
    assert "role-locked" not in dumped
    _stays_off(dumped)

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(
        conn,
        "owner_protected",
        role_id="role-locked",
        role_key="owner",
        protected=True,
        action="delete",
        permissions=None,
    )
    _refuses(conn, "title_is_permission", title_grants_permission=True)
    _refuses(conn, "bad_action", action="assign")
    _refuses(conn, "one_group", second_group=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "id_missing", role_id="")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_group_role").fetchone()[0] == 0


def test_a_different_protected_or_removed_fact_leaves_the_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_group_role (
            role_id, group_id, role_key, protected, action, removed
        ) VALUES ('role-guide', 'group-seat', 'guide', 1, 'observe', 0)
        """
    )
    conn.execute(
        """
        INSERT INTO live_group_role (
            role_id, group_id, role_key, protected, action, removed
        ) VALUES ('role-guide', 'group-seat', 'guide', 0, 'delete', 1)
        """
    )
    conn.execute(
        """
        INSERT INTO live_group_role (
            role_id, group_id, role_key, protected, action, removed
        ) VALUES ('role-other', 'group-seat', 'guide', 0, 'observe', 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    _refuses(conn, "history_rewrite", action="delete")
    _refuses(conn, "history_rewrite", role_id="role-other")
    _refuses(
        conn,
        "owner_protected",
        role_id="role-locked",
        role_key="owner",
        protected=True,
        action="delete",
        permissions=None,
    )
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [
        ("role-guide", "group-seat", "guide", 0, "delete", 1),
        ("role-guide", "group-seat", "guide", 1, "observe", 0),
        ("role-other", "group-seat", "guide", 0, "observe", 1),
    ]
    other = _store(conn, role_id="role-fresh")
    _quiet(other)
    assert other["protected"] is False
    assert other["removed"] is False
    assert _rows(conn) == [
        ("role-fresh", "group-seat", "guide", 0, "observe", 0),
        ("role-guide", "group-seat", "guide", 0, "delete", 1),
        ("role-guide", "group-seat", "guide", 1, "observe", 0),
        ("role-other", "group-seat", "guide", 0, "observe", 1),
    ]
    _stays_off(_dump(conn))


def test_a_flag_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_role
    for field in (
        "protected",
        "removed",
        "would_delete",
        "would_detach",
        "title_is_permission",
    ):
        conn = _private()

        def not_a_bool(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = "yes"
            return result

        live.check_role = not_a_bool
        try:
            created = _store(conn)
        finally:
            live.check_role = original
        assert created[field] == "yes"
        assert created["stored"] is False
        assert _tables(conn) == []
        dumped = _dump(conn)
        assert "role-guide" not in dumped
        _stays_off(dumped)


def test_a_recorded_string_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_role
    for field in ("role_id", "group_id", "role_key", "action"):
        conn = _private()

        def not_text(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = 7
            return result

        live.check_role = not_text
        try:
            created = _store(conn)
        finally:
            live.check_role = original
        assert created[field] == 7
        assert created["stored"] is False
        assert _tables(conn) == []
        dumped = _dump(conn)
        assert "role-guide" not in dumped

    conn = _private()

    def assigned(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["action"] = "assign"
        return result

    live.check_role = assigned
    try:
        created = _store(conn)
    finally:
        live.check_role = original
    assert created["action"] == "assign"
    assert created["stored"] is False
    assert _tables(conn) == []
    assert "role-guide" not in _dump(conn)


def test_a_removed_role_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_role

    def removed(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["removed"] = True
        return result

    live.check_role = removed
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_role = original

    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_role = removed
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [OBSERVE_ROW]
        _stays_off(_dump(conn))
    finally:
        live.check_role = original


def test_a_protected_delete_or_detach_is_history_rewrite() -> None:
    original = live.check_role
    for action in ("delete", "detach"):
        conn = _private()

        def protected_change(
            *,
            _action: str = action,
            **kwargs: object,
        ) -> dict[str, object]:
            result = original(**kwargs)
            result["protected"] = True
            result["action"] = _action
            result["would_delete"] = _action == "delete"
            result["would_detach"] = _action == "detach"
            result["removed"] = False
            return result

        live.check_role = protected_change
        try:
            _refuses(conn, "history_rewrite")
            assert _tables(conn) == []
        finally:
            live.check_role = original

    conn = _private()
    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes

    def protected_delete(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["protected"] = True
        result["action"] = "delete"
        result["would_delete"] = True
        result["would_detach"] = False
        return result

    live.check_role = protected_delete
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [OBSERVE_ROW]
    finally:
        live.check_role = original


def test_an_action_fact_that_disagrees_is_history_rewrite() -> None:
    original = live.check_role
    conn = _private()

    def delete_without_would(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["action"] = "delete"
        result["would_delete"] = False
        return result

    live.check_role = delete_without_would
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_role = original

    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes

    def observe_detaches(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["would_detach"] = True
        return result

    live.check_role = observe_detaches
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [OBSERVE_ROW]
    finally:
        live.check_role = original


def test_a_title_that_grants_permission_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_role

    def titled(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["title_is_permission"] = True
        return result

    live.check_role = titled
    try:
        _refuses(conn, "history_rewrite", title="Owner")
        assert _tables(conn) == []
    finally:
        live.check_role = original

    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_role = titled
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [OBSERVE_ROW]
    finally:
        live.check_role = original


def test_a_stored_role_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_role

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_role = stored
    try:
        _refuses(conn, "history_rewrite", role_id="role-other")
        assert _tables(conn) == []
    finally:
        live.check_role = original

    kept = _store(conn, role_id="role-other")
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_role = stored
    try:
        _refuses(conn, "history_rewrite", role_id="role-other")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [
            ("role-other", "group-seat", "guide", 0, "observe", 0),
        ]
    finally:
        live.check_role = original


def test_a_balance_fact_is_history_rewrite() -> None:
    original = live.check_role
    for field in ("holds_sol", "writes_balance", "routes_sol"):
        conn = _private()

        def changed(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = True
            return result

        live.check_role = changed
        try:
            _refuses(conn, "history_rewrite")
            assert _tables(conn) == []
        finally:
            live.check_role = original

    conn = _private()
    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes

    def holds(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_role = holds
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [OBSERVE_ROW]
    finally:
        live.check_role = original


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(
        conn,
        "owner_protected",
        role_id="role-locked",
        role_key="owner",
        protected=True,
        action="delete",
        permissions=None,
    )
    assert "live_group_role" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [OBSERVE_ROW]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_group_role SET removed = 1",
        "DELETE FROM live_group_role",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_group_role_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_group_role(conn, "role-guide")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("role")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_group_role.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
