"""A plugin permission is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_plugin_permissions as permissions  # noqa: E402
import sprawl_live_plugin_permissions as live  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    plugin_id: str = "plugin-lamp",
    permission_id: str = "files.read",
    state: str = "granted",
    required: int = 1,
    reason: str = "",
    granted: int = 1,
) -> tuple[object, ...]:
    return (
        "plugin_permissions",
        plugin_id,
        permission_id,
        state,
        required,
        reason,
        granted,
        1,
        1,
    )


GRANTED = _row()
REQUESTED = _row(
    permission_id="files.write",
    state="requested",
    required=0,
    reason="permission_not_granted",
    granted=0,
)
DENIED = _row(
    plugin_id="plugin-door",
    state="denied",
    reason="permission_not_granted",
    granted=0,
)
REVOKED = _row(
    plugin_id="plugin-door",
    permission_id="network.fetch",
    state="revoked",
    required=0,
    reason="permission_not_granted",
    granted=0,
)

_COLUMNS = """
    kind, plugin_id, permission_id, state, required, reason_if_blocked,
    granted, accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-permissions-")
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


def _granted(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "plugin_id": "plugin-lamp",
        "permission_id": "files.read",
        "state": "granted",
        "required": True,
        "reason_if_blocked": "",
    }
    fields.update(overrides)
    return fields


def _requested(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "plugin_id": "plugin-lamp",
        "permission_id": "files.write",
        "state": "requested",
        "required": False,
        "reason_if_blocked": "permission_not_granted",
    }
    fields.update(overrides)
    return fields


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_permissions(conn, **_granted(**overrides))


def _save_requested(
    conn: sqlite3.Connection,
    **overrides: object,
) -> dict[str, object]:
    return live.store_plugin_permissions(conn, **_requested(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_permissions
            ORDER BY plugin_id, permission_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _save(conn, **overrides)
    except permissions.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    plugin_id: str = "plugin-lamp",
    permission_id: str = "files.read",
    state: str = "granted",
    required: bool = True,
    reason: str = "",
    granted: bool = True,
) -> None:
    assert result["kind"] == "plugin_permissions"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert "stores" not in result
    assert result["joins"] is False
    assert result["grants"] is False
    assert result["revokes"] is False
    assert result["prompts"] is False
    assert result["plugin_id"] == plugin_id
    assert type(result["plugin_id"]) is str
    assert result["permission_id"] == permission_id
    assert type(result["permission_id"]) is str
    assert result["state"] == state
    assert type(result["state"]) is str
    assert result["required"] is required
    assert result["reason_if_blocked"] == reason
    assert type(result["reason_if_blocked"]) is str
    assert result["granted"] is granted
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    rendered = repr(result)
    assert "perm-secret" not in rendered
    assert "perm-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "perm-secret" not in dumped
    assert "perm-unstored" not in dumped
    assert "stored" not in dumped
    assert "joins" not in dumped
    assert "grants" not in dumped
    assert "revokes" not in dumped
    assert "prompts" not in dumped
    assert "stores" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "fee INTEGER" not in dumped
    assert ", fee " not in dumped


def _with(
    conn: sqlite3.Connection,
    change,
    save=_save,
) -> dict[str, object]:
    original = live.check_plugin_permissions

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_permissions = wrapped
    try:
        return save(conn)
    finally:
        live.check_plugin_permissions = original


def _mutate(conn: sqlite3.Connection, change, save=_save) -> None:
    original = live.check_plugin_permissions

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_permissions = wrapped
    try:
        try:
            save(conn)
        except permissions.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_permissions = original


def test_a_permission_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(conn)
    _reading(created)
    assert _rows(conn) == [GRANTED]
    assert _tables(conn) == ["live_plugin_permissions"]
    _stays_off(_dump(conn))


def test_the_same_pair_does_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn, grants=False, joins=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_another_permission_is_another_row() -> None:
    conn = _private()
    _save(conn)
    other = _save_requested(conn)
    _reading(
        other,
        permission_id="files.write",
        state="requested",
        required=False,
        reason="permission_not_granted",
        granted=False,
    )
    assert _rows(conn) == [GRANTED, REQUESTED]
    _stays_off(_dump(conn))


def test_another_plugin_is_another_row() -> None:
    conn = _private()
    _save(conn)
    denied = live.store_plugin_permissions(
        conn,
        plugin_id="plugin-door",
        permission_id="files.read",
        state="denied",
        required=True,
        reason_if_blocked="permission_not_granted",
    )
    _reading(
        denied,
        plugin_id="plugin-door",
        state="denied",
        reason="permission_not_granted",
        granted=False,
    )
    revoked = live.store_plugin_permissions(
        conn,
        plugin_id="plugin-door",
        permission_id="network.fetch",
        state="revoked",
        required=False,
        reason_if_blocked="permission_not_granted",
    )
    _reading(
        revoked,
        plugin_id="plugin-door",
        permission_id="network.fetch",
        state="revoked",
        required=False,
        reason="permission_not_granted",
        granted=False,
    )
    assert _rows(conn) == [DENIED, REVOKED, GRANTED]
    _stays_off(_dump(conn))


def test_a_granted_row_may_omit_required() -> None:
    conn = _private()
    created = _save(conn, required=False)
    _reading(created, required=False, granted=True)
    assert _rows(conn) == [
        _row(required=0, granted=1),
    ]


def test_the_check_defaults_still_record_the_row() -> None:
    conn = _private()
    created = live.store_plugin_permissions(
        conn,
        plugin_id="plugin-lamp",
        permission_id="files.read",
        state="granted",
        required=True,
        reason_if_blocked="",
    )
    _reading(created)
    assert created["grants"] is False
    assert created["revokes"] is False
    assert created["prompts"] is False
    assert "stores" not in created
    assert _rows(conn) == [GRANTED]


def test_a_plugin_id_the_check_accepts_is_not_stripped() -> None:
    conn = _private()
    created = _save(conn, plugin_id=" plugin-lamp")
    _reading(created, plugin_id=" plugin-lamp")
    assert _rows(conn) == [_row(plugin_id=" plugin-lamp")]


def test_an_empty_plugin_id_is_checked_first() -> None:
    conn = _private()
    _refuses(conn, "plugin_id_missing", plugin_id="", permission_id="")
    _refuses(conn, "plugin_id_missing", plugin_id=_Text("plugin-lamp"))


def test_an_empty_permission_id_is_checked_before_the_state() -> None:
    conn = _private()
    _refuses(conn, "permission_id_missing", permission_id="", state="")
    _refuses(conn, "permission_id_missing", permission_id=_Text("files.read"))


def test_a_bad_state_is_checked_before_required() -> None:
    conn = _private()
    _refuses(conn, "bad_state", state="", required="yes")
    _refuses(conn, "bad_state", state="open")
    _refuses(conn, "bad_state", state=_Text("granted"))


def test_required_is_checked_before_the_reason() -> None:
    conn = _private()
    _refuses(
        conn,
        "required",
        required="yes",
        reason_if_blocked=None,
    )


def test_a_reason_that_is_not_one_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "reason_if_blocked", reason_if_blocked=None)
    _refuses(conn, "reason_if_blocked", reason_if_blocked=_Text(""))
    _refuses(conn, "reason_present", reason_if_blocked="perm-secret")
    _refuses(
        conn,
        "reason_present",
        reason_if_blocked="permission_not_granted",
    )
    _refuses(
        conn,
        "reason_missing",
        state="requested",
        reason_if_blocked="",
    )
    _refuses(
        conn,
        "bad_reason",
        state="denied",
        reason_if_blocked="perm-secret",
    )
    _refuses(
        conn,
        "reason_if_blocked",
        state="revoked",
        reason_if_blocked=_Text("permission_not_granted"),
    )


def test_a_flag_that_is_not_a_bool_is_checked_before_its_refusal() -> None:
    conn = _private()
    _refuses(conn, "grants", grants="yes", revokes=True)
    _refuses(conn, "does_not_grant", grants=True)
    _refuses(conn, "revokes", revokes="yes")
    _refuses(conn, "does_not_revoke", revokes=True)
    _refuses(conn, "prompts", prompts="yes")
    _refuses(conn, "does_not_prompt", prompts=True)
    _refuses(conn, "joins", joins="yes", stores=True)
    _refuses(conn, "does_not_join", joins=True)
    _refuses(conn, "stores", stores="yes")
    _refuses(conn, "does_not_store", stores=True)
    _refuses(conn, "holds_sol", holds_sol="yes")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance="yes")
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol="yes")
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_missing_id_or_state_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("plugin_id"))
    _mutate(conn, lambda result: result.__setitem__("plugin_id", ""))
    _mutate(conn, lambda result: result.__setitem__("plugin_id", _Text("plugin-lamp")))
    _mutate(conn, lambda result: result.pop("permission_id"))
    _mutate(conn, lambda result: result.__setitem__("permission_id", ""))
    _mutate(
        conn,
        lambda result: result.__setitem__("permission_id", _Text("files.read")),
    )
    _mutate(conn, lambda result: result.pop("state"))
    _mutate(conn, lambda result: result.__setitem__("state", ""))
    _mutate(conn, lambda result: result.__setitem__("state", "open"))
    _mutate(conn, lambda result: result.__setitem__("state", _Text("granted")))
    assert _tables(conn) == []


def test_a_present_required_that_is_not_the_argument_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("required", False))
    _mutate(conn, lambda result: result.__setitem__("required", 1))
    _mutate(conn, lambda result: result.__setitem__("required", _Text("yes")))
    _mutate(
        conn,
        lambda result: result.__setitem__("required", True),
        _save_requested,
    )
    assert _tables(conn) == []


def test_a_missing_required_records_the_argument() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("required"))
    assert "required" not in created
    assert _rows(conn) == [GRANTED]
    other = _private()
    created = _with(other, lambda result: result.pop("required"), _save_requested)
    assert "required" not in created
    assert _rows(other) == [REQUESTED]


def test_a_reason_that_does_not_match_the_state_is_history_rewrite() -> None:
    conn = _private()
    _mutate(
        conn,
        lambda result: result.__setitem__("reason_if_blocked", "permission_not_granted"),
    )
    _mutate(
        conn,
        lambda result: result.__setitem__("reason_if_blocked", _Text("")),
    )
    _mutate(
        conn,
        lambda result: result.__setitem__("reason_if_blocked", ""),
        _save_requested,
    )
    _mutate(
        conn,
        lambda result: result.__setitem__(
            "reason_if_blocked",
            _Text("permission_not_granted"),
        ),
        _save_requested,
    )
    assert _tables(conn) == []


def test_a_missing_reason_records_the_text_for_the_state() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("reason_if_blocked")

    created = _with(conn, dropped)
    assert "reason_if_blocked" not in created
    assert _rows(conn) == [GRANTED]
    other = _private()
    created = _with(other, dropped, _save_requested)
    assert "reason_if_blocked" not in created
    assert _rows(other) == [REQUESTED]


def test_a_granted_bit_that_does_not_match_the_state_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("granted", False))
    _mutate(conn, lambda result: result.__setitem__("granted", 1))
    _mutate(
        conn,
        lambda result: result.__setitem__("granted", True),
        _save_requested,
    )
    assert _tables(conn) == []


def test_a_missing_granted_records_the_state_bit() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("granted")

    created = _with(conn, dropped)
    assert "granted" not in created
    assert _rows(conn) == [GRANTED]
    other = _private()
    created = _with(other, dropped, _save_requested)
    assert "granted" not in created
    assert _rows(other) == [REQUESTED]


def test_a_kind_that_is_not_plugin_permissions_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_surface_boundary"))
    assert _tables(conn) == []


def test_a_kind_subclass_of_plugin_permissions_is_history_rewrite() -> None:
    conn = _private()
    _mutate(
        conn,
        lambda result: result.__setitem__("kind", _Text("plugin_permissions")),
    )
    assert _tables(conn) == []


def test_a_kind_subclass_of_another_word_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("other")))
    assert _tables(conn) == []


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", False))
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", 1))
    assert _tables(conn) == []


def test_a_stored_bit_that_is_true_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("stored", True))
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("perm-unstored")

    created = _with(conn, named)
    assert created["stored"] == "perm-unstored"
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("joins", True))
    _mutate(conn, lambda result: result.__setitem__("grants", True))
    _mutate(conn, lambda result: result.__setitem__("revokes", True))
    _mutate(conn, lambda result: result.__setitem__("prompts", True))
    _mutate(conn, lambda result: result.__setitem__("stores", True))
    _mutate(conn, lambda result: result.__setitem__("holds_sol", _Text("no")))
    _mutate(conn, lambda result: result.__setitem__("fee", _Text("perm-secret")))
    _mutate(conn, lambda result: result.__setitem__("balance", True))
    _mutate(conn, lambda result: result.__setitem__("internal_economy", True))
    _mutate(conn, lambda result: result.__setitem__("plugin_object_semantics", True))
    assert _tables(conn) == []


def test_a_false_stores_bit_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["stores"] = False

    created = _with(conn, marked)
    assert created["stores"] is False
    assert created["kind"] == "plugin_permissions"
    assert _rows(conn) == [GRANTED]
    _stays_off(_dump(conn))


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["grants"] = False
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False

    created = _with(conn, marked)
    assert created["grants"] is False
    assert created["fee"] is False
    assert _rows(conn) == [GRANTED]
    _stays_off(_dump(conn))


def test_a_false_accepted_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    assert _tables(conn) == []


def test_a_different_state_for_the_same_pair_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    try:
        _save(
            conn,
            state="denied",
            reason_if_blocked="permission_not_granted",
        )
    except permissions.ObservationError as exc:
        assert exc.code == "history_rewrite"
    else:
        raise AssertionError("history_rewrite")
    assert _dump(conn) == before
    assert _rows(conn) == [GRANTED]


def test_a_different_required_bit_for_the_same_pair_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    try:
        _save(conn, required=False)
    except permissions.ObservationError as exc:
        assert exc.code == "history_rewrite"
    else:
        raise AssertionError("history_rewrite")
    assert _dump(conn) == before
    assert _rows(conn) == [GRANTED]


def test_a_planted_different_state_leaves_the_row() -> None:
    conn = _private()
    planted = list(GRANTED)
    planted[3] = "denied"
    planted[5] = "permission_not_granted"
    planted[6] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_permissions ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_same_planted_key_does_not_write_again() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_permissions ({_COLUMNS})
        VALUES ({', '.join('?' for _ in GRANTED)})
        """,
        GRANTED,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_planted_required_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(GRANTED)
    planted[4] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_permissions ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(GRANTED)
    planted[7] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_permissions ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_permissions SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_permissions")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
