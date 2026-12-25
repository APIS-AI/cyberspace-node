from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_policy as live  # noqa: E402
import sprawl_role_permission as permissions  # noqa: E402


COLUMNS = [
    "governing_group",
    "role_id",
    "policy",
    "permission_granted",
    "room_permission",
]

ALLOW = ("group-seat", "role-guide", "allow", 0, 0)
DENY = ("group-seat", "role-guide", "deny", 0, 0)
INHERIT = ("group-seat", "role-guide", "inherit", 0, 0)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-policy-")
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
        "governing_group": "group-seat",
        "role_id": "role-guide",
        "policy": "allow",
        "second_governor": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_plugin_policy(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT governing_group, role_id, policy,
                   permission_granted, room_permission
            FROM live_plugin_policy
            ORDER BY governing_group, role_id, policy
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
    assert result["permission_granted"] is False
    assert result["room_permission"] is False
    assert result["second_governor"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "signature" not in result
    assert "balance" not in result
    assert "second_governor" in result


def _stays_off(dumped: str) -> None:
    assert "group-second" not in dumped
    assert "role-plugin-bad" not in dumped
    assert "permit" not in dumped
    assert "room.kick" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped


def test_an_allow_policy_records_the_policy() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert created["governing_group"] == "group-seat"
    assert created["role_id"] == "role-guide"
    assert created["policy"] == "allow"
    assert created["permission_granted"] is False
    assert created["room_permission"] is False
    assert _tables(conn) == ["live_plugin_policy"]
    assert "live_role_permission" not in _tables(conn)
    assert "live_group_role" not in _tables(conn)
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_plugin_policy)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "signature" not in lowered
        assert "governor" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    assert again["policy"] == "allow"
    assert again["permission_granted"] is False
    assert again["room_permission"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(
        conn,
        "second_governor",
        governing_group="group-second",
        second_governor=True,
    )
    _refuses(conn, "bad_policy", policy="permit", role_id="role-plugin-bad")
    _refuses(conn, "bad_policy", policy="")
    _refuses(conn, "id_missing", governing_group="")
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    denied = _store(conn, policy="deny")
    _quiet(denied)
    assert denied["policy"] == "deny"
    assert denied["permission_granted"] is False
    assert denied["room_permission"] is False
    inherited = _store(conn, policy="inherit")
    _quiet(inherited)
    assert inherited["policy"] == "inherit"
    assert inherited["permission_granted"] is False
    assert inherited["room_permission"] is False
    repeat_deny = _store(conn, policy="deny")
    _quiet(repeat_deny)
    assert repeat_deny["policy"] == "deny"
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "id_missing", governing_group=None)
    _refuses(conn, "id_missing", role_id="")
    assert _rows(conn) == [ALLOW, DENY, INHERIT]
    dumped = _dump(conn)
    assert "allow" in dumped
    assert "deny" in dumped
    assert "inherit" in dumped
    assert "group-seat" in dumped
    _stays_off(dumped)


def test_a_refused_policy_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("id_missing", {"governing_group": ""}),
        ("id_missing", {"governing_group": None}),
        ("id_missing", {"role_id": ""}),
        ("id_missing", {"role_id": None}),
        ("bad_policy", {"policy": "permit", "role_id": "role-plugin-bad"}),
        ("bad_policy", {"policy": "ALLOW"}),
        ("bad_policy", {"policy": ""}),
        ("bad_policy", {"policy": None}),
        (
            "second_governor",
            {"governing_group": "group-second", "second_governor": True},
        ),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    assert "group-seat" not in dumped
    assert "allow" not in dumped
    _stays_off(dumped)

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "second_governor", governing_group="group-second", second_governor=True)
    _refuses(conn, "bad_policy", policy="permit", role_id="role-plugin-bad")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "id_missing", role_id="")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_plugin_policy").fetchone()[0] == 0


def test_a_different_granted_or_room_fact_leaves_the_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_plugin_policy (
            governing_group, role_id, policy, permission_granted, room_permission
        ) VALUES ('group-seat', 'role-guide', 'allow', 1, 0)
        """
    )
    conn.execute(
        """
        INSERT INTO live_plugin_policy (
            governing_group, role_id, policy, permission_granted, room_permission
        ) VALUES ('group-seat', 'role-guide', 'deny', 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    _refuses(conn, "history_rewrite", policy="deny")
    _refuses(
        conn,
        "second_governor",
        governing_group="group-second",
        second_governor=True,
    )
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [
        ("group-seat", "role-guide", "allow", 1, 0),
        ("group-seat", "role-guide", "deny", 0, 1),
    ]
    other = _store(conn, policy="inherit")
    _quiet(other)
    assert other["policy"] == "inherit"
    assert other["permission_granted"] is False
    assert other["room_permission"] is False
    assert _rows(conn) == [
        ("group-seat", "role-guide", "allow", 1, 0),
        ("group-seat", "role-guide", "deny", 0, 1),
        INHERIT,
    ]
    _stays_off(_dump(conn))


def test_a_flag_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_plugin_policy
    for field in ("permission_granted", "room_permission", "second_governor"):
        conn = _private()

        def not_a_bool(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = "yes"
            return result

        live.check_plugin_policy = not_a_bool
        try:
            created = _store(conn)
        finally:
            live.check_plugin_policy = original
        assert created[field] == "yes"
        assert created["stored"] is False
        assert _tables(conn) == []
        dumped = _dump(conn)
        assert "group-seat" not in dumped
        _stays_off(dumped)


def test_a_recorded_string_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_plugin_policy
    for field in ("governing_group", "role_id", "policy"):
        conn = _private()

        def not_text(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = 7
            return result

        live.check_plugin_policy = not_text
        try:
            created = _store(conn)
        finally:
            live.check_plugin_policy = original
        assert created[field] == 7
        assert created["stored"] is False
        assert _tables(conn) == []
        dumped = _dump(conn)
        assert "group-seat" not in dumped

    conn = _private()

    def unknown(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["policy"] = "permit"
        return result

    live.check_plugin_policy = unknown
    try:
        created = _store(conn, role_id="role-plugin-bad")
    finally:
        live.check_plugin_policy = original
    assert created["policy"] == "permit"
    assert created["stored"] is False
    assert _tables(conn) == []
    assert "permit" not in _dump(conn)
    assert "role-plugin-bad" not in _dump(conn)


def test_a_granted_permission_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_plugin_policy

    def granted(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["permission_granted"] = True
        return result

    live.check_plugin_policy = granted
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_plugin_policy = original

    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_plugin_policy = granted
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [ALLOW]
        _stays_off(_dump(conn))
    finally:
        live.check_plugin_policy = original


def test_a_room_permission_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_plugin_policy

    def room(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["room_permission"] = True
        return result

    live.check_plugin_policy = room
    try:
        _refuses(conn, "history_rewrite", policy="deny")
        assert _tables(conn) == []
    finally:
        live.check_plugin_policy = original

    kept = _store(conn, policy="deny")
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_plugin_policy = room
    try:
        _refuses(conn, "history_rewrite", policy="deny")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [DENY]
    finally:
        live.check_plugin_policy = original


def test_a_second_governor_fact_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_plugin_policy

    def governor(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["second_governor"] = True
        return result

    live.check_plugin_policy = governor
    try:
        _refuses(conn, "history_rewrite", governing_group="group-second")
        assert _tables(conn) == []
    finally:
        live.check_plugin_policy = original

    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_plugin_policy = governor
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [ALLOW]
        assert "group-second" not in _dump(conn)
    finally:
        live.check_plugin_policy = original


def test_a_stored_policy_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_plugin_policy

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_plugin_policy = stored
    try:
        _refuses(conn, "history_rewrite", policy="inherit")
        assert _tables(conn) == []
    finally:
        live.check_plugin_policy = original

    kept = _store(conn, policy="inherit")
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_plugin_policy = stored
    try:
        _refuses(conn, "history_rewrite", policy="inherit")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [INHERIT]
    finally:
        live.check_plugin_policy = original


def test_a_balance_fact_is_history_rewrite() -> None:
    original = live.check_plugin_policy
    for field in ("holds_sol", "writes_balance", "routes_sol"):
        conn = _private()

        def changed(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = True
            return result

        live.check_plugin_policy = changed
        try:
            _refuses(conn, "history_rewrite")
            assert _tables(conn) == []
        finally:
            live.check_plugin_policy = original

    conn = _private()
    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes

    def holds(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_plugin_policy = holds
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [ALLOW]
    finally:
        live.check_plugin_policy = original


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(
        conn,
        "second_governor",
        governing_group="group-second",
        second_governor=True,
    )
    assert "live_plugin_policy" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [ALLOW]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_plugin_policy SET permission_granted = 1",
        "DELETE FROM live_plugin_policy",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_plugin_policy_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_plugin_policy(conn, "group-seat")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("policy")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_plugin_policy.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
