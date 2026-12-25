"""A plugin action shape is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_action_shape as live  # noqa: E402
import sprawl_plugin_action_table as action_table  # noqa: E402


class _Text(str):
    pass


class _Params(dict):
    pass


_ACTIONS = (
    "artifacts.list",
    "files.list",
    "files.read",
    "files.write",
    "global.message.list",
    "global.message.send",
    "network.fetch",
    "room.allow_join",
    "room.deny_join",
    "sound.publish",
    "user.datastream.list",
    "user.datastream.request",
    "user.datastream.revoke",
)


def _row(
    action_id: str = "room.allow_join",
    *,
    permission_id: str = "room.join_request_decide",
    scope: str = "session",
    delegable: int = 1,
) -> tuple[object, ...]:
    return (
        "plugin_action_shape",
        action_id,
        permission_id,
        scope,
        delegable,
        0,
        0,
        1,
        1,
    )


LINE = _row()
FETCH = _row(
    "network.fetch",
    permission_id="network.external",
    scope="owner_network",
    delegable=0,
)

_COLUMNS = """
    kind, action_id, permission_id, scope, delegable,
    reads_target, reads_arguments, accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-action-shape-")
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


def _named(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "action_id": "room.allow_join",
        "params": {"room_id": "shape-secret"},
        "session_plugin_id": "shape-plugin-secret",
        "session_identity_id": "shape-identity-secret",
    }
    fields.update(overrides)
    return fields


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_action_shape(conn, **_named(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_action_shape
            ORDER BY action_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _save(conn, **overrides)
    except action_table.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    action_id: str = "room.allow_join",
    permission_id: str = "room.join_request_decide",
    scope: str = "session",
    delegable: bool = True,
) -> None:
    assert result["kind"] == "plugin_action_shape"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert result["executed"] is False
    assert result["joins"] is False
    assert result["reads_target"] is False
    assert result["reads_arguments"] is False
    assert result["action_id"] == action_id
    assert type(result["action_id"]) is str
    assert result["permission_id"] == permission_id
    assert result["scope"] == scope
    assert result["delegable"] is delegable
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "params" not in result
    assert "session_plugin_id" not in result
    assert "fields" not in result
    assert "errors" not in result
    assert "shape-secret" not in repr(result)
    assert "shape-plugin-secret" not in repr(result)
    assert "shape-identity-secret" not in repr(result)


def _stays_off(dumped: str) -> None:
    assert "shape-secret" not in dumped
    assert "shape-plugin-secret" not in dumped
    assert "shape-identity-secret" not in dumped
    assert "shape-bytes-secret" not in dumped
    assert "session_plugin_id" not in dumped
    assert "session_identity_id" not in dumped
    assert "session_participant_id" not in dumped
    assert "session_profile_id" not in dumped
    assert "params" not in dumped
    assert "fields" not in dumped
    assert "errors" not in dumped
    assert "executed" not in dumped
    assert "joins" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "stored" not in dumped
    assert "balance" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "fee" not in dumped
    assert "lamport" not in dumped
    assert "solana" not in dumped


def _with(
    conn: sqlite3.Connection,
    change,
    save=_save,
) -> dict[str, object]:
    original = live.check_plugin_action_shape

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_action_shape = wrapped
    try:
        return save(conn)
    finally:
        live.check_plugin_action_shape = original


def _mutate(conn: sqlite3.Connection, change, save=_save) -> None:
    original = live.check_plugin_action_shape

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_action_shape = wrapped
    try:
        try:
            save(conn)
        except action_table.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_action_shape = original


def test_a_shape_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(conn)
    _reading(created)
    assert _rows(conn) == [LINE]
    assert _tables(conn) == ["live_plugin_action_shape"]
    _stays_off(_dump(conn))


def test_the_same_action_does_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(
        conn,
        params={},
        session_plugin_id="other-plugin",
        session_identity_id="",
        reads_target=False,
    )
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_another_action_is_another_row() -> None:
    conn = _private()
    _save(conn)
    other = _save(
        conn,
        action_id="network.fetch",
        params={"url": "https://shape-secret.example", "body": b"shape-bytes-secret"},
    )
    _reading(
        other,
        action_id="network.fetch",
        permission_id="network.external",
        scope="owner_network",
        delegable=False,
    )
    assert _rows(conn) == [FETCH, LINE]
    _stays_off(_dump(conn))


def test_each_action_records_the_check() -> None:
    conn = _private()
    for action_id in _ACTIONS:
        seen = _save(conn, action_id=action_id, params={})
        assert seen["action_id"] == action_id
        assert seen["kind"] == "plugin_action_shape"
        assert seen["reads_target"] is False
        assert seen["stored"] is False
    assert [row[1] for row in _rows(conn)] == list(_ACTIONS)
    assert len(_rows(conn)) == 13
    _stays_off(_dump(conn))


def test_the_defaults_record_one_shape() -> None:
    conn = _private()
    created = live.store_plugin_action_shape(
        conn,
        action_id="sound.publish",
        params={
            "source": "shape-secret",
            "x": 1,
            "y": 1.5,
            "z": None,
        },
        session_plugin_id="shape-plugin-secret",
    )
    assert created["action_id"] == "sound.publish"
    assert created["permission_id"] == "sound.publish"
    assert created["delegable"] is False
    assert created["reads_arguments"] is False
    assert _rows(conn) == [
        _row(
            "sound.publish",
            permission_id="sound.publish",
            delegable=0,
        )
    ]
    _stays_off(_dump(conn))


def test_a_matching_plugin_field_is_not_kept() -> None:
    conn = _private()
    created = _save(
        conn,
        params={
            "room_id": None,
            "plugin_id": "shape-plugin-secret",
            "identity_id": "   ",
            "profile_id": None,
        },
        session_profile_id="shape-profile-secret",
    )
    _reading(created)
    assert "shape-profile-secret" not in _dump(conn)
    _stays_off(_dump(conn))


def test_a_bad_action_writes_nothing() -> None:
    _refuses(_private(), "not_listed", action_id="", reads_target=True)
    _refuses(_private(), "not_listed", action_id="   ", session_plugin_id="")
    _refuses(_private(), "not_listed", action_id=" room.allow_join")
    _refuses(_private(), "not_listed", action_id="status.set", reads_target=True)
    _refuses(_private(), "not_listed", action_id="status.read")
    _refuses(
        _private(),
        "not_listed",
        action_id=_Text("room.allow_join"),
        reads_target=True,
    )
    _refuses(_private(), "not_listed", action_id=1)
    _refuses(_private(), "not_listed", action_id=None)


def test_the_quiet_flags_are_checked_in_order() -> None:
    _refuses(
        _private(),
        "plugin_id_missing",
        session_plugin_id="",
        params=[],
        reads_target=True,
    )
    _refuses(
        _private(),
        "plugin_id_missing",
        session_plugin_id=_Text("shape-plugin-secret"),
        session_identity_id=1,
    )
    _refuses(
        _private(),
        "session_identity_id",
        session_identity_id=1,
        session_participant_id=1,
    )
    _refuses(
        _private(),
        "session_participant_id",
        session_participant_id=1,
        session_profile_id=1,
    )
    _refuses(
        _private(),
        "session_profile_id",
        session_profile_id=1,
        params=[],
        reads_target=True,
    )
    _refuses(_private(), "schema_rejected", params=[], reads_target=True)
    _refuses(_private(), "schema_rejected", params=_Params({"room_id": "hall"}))
    _refuses(
        _private(),
        "schema_rejected",
        params={1: "shape-secret"},
        reads_target=True,
    )
    _refuses(
        _private(),
        "request_rejected",
        params={"token": "shape-secret"},
        reads_target=True,
    )
    _refuses(
        _private(),
        "schema_rejected",
        params={"room_id": True},
        reads_target=True,
    )
    _refuses(
        _private(),
        "schema_rejected",
        params={"color": "green"},
        reads_target=True,
    )
    _refuses(
        _private(),
        "plugin_id_mismatch",
        params={"plugin_id": "other-plugin"},
        reads_target=True,
    )
    _refuses(
        _private(),
        "identity_mismatch",
        params={"identity_id": "other-identity"},
        reads_target=True,
    )
    _refuses(
        _private(),
        "identity_mismatch",
        params={"participant_id": "other-seat"},
        session_participant_id="seat-1",
        reads_arguments=True,
    )
    _refuses(
        _private(),
        "identity_mismatch",
        params={"profile_id": "other-profile"},
        session_profile_id="profile-1",
        executes=True,
    )
    _refuses(
        _private(),
        "reads_target",
        reads_target="yes",
        reads_arguments=True,
    )
    _refuses(
        _private(),
        "reads_target",
        reads_target=True,
        reads_arguments=True,
    )
    _refuses(
        _private(),
        "reads_arguments",
        reads_arguments="yes",
        executes=True,
    )
    _refuses(
        _private(),
        "reads_arguments",
        reads_arguments=True,
        executes=True,
    )
    _refuses(_private(), "executes", executes="yes", joins=True)
    _refuses(_private(), "does_not_execute", executes=True, joins=True)
    _refuses(_private(), "joins", joins="yes", holds_sol=True)
    _refuses(_private(), "does_not_join", joins=True, holds_sol=True)
    _refuses(_private(), "holds_sol", holds_sol="yes", writes_balance=True)
    _refuses(_private(), "holds_sol", holds_sol=True)
    _refuses(
        _private(),
        "writes_balance",
        writes_balance="yes",
        routes_sol=True,
    )
    _refuses(_private(), "writes_balance", writes_balance=True)
    _refuses(_private(), "routes_sol", routes_sol="yes")
    _refuses(_private(), "routes_sol", routes_sol=True)


def test_the_required_names_have_no_default() -> None:
    conn = _private()
    try:
        live.store_plugin_action_shape(conn)
    except TypeError:
        pass
    else:
        raise AssertionError("required")
    try:
        live.store_plugin_action_shape(
            conn,
            action_id="room.allow_join",
            params={},
        )
    except TypeError:
        pass
    else:
        raise AssertionError("session_plugin_id")
    assert _tables(conn) == []


def test_positional_arguments_are_refused() -> None:
    conn = _private()
    try:
        live.store_plugin_action_shape(
            conn,
            "room.allow_join",
            {},
            "shape-plugin-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_node_id_is_not_this_store() -> None:
    conn = _private()
    try:
        live.store_plugin_action_shape(
            conn,
            action_id="room.allow_join",
            params={},
            session_plugin_id="shape-plugin-secret",
            node_id="shape-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("node_id")
    assert _tables(conn) == []


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("accepted", None))
    _reading(created)
    assert "accepted" not in created
    assert _rows(conn) == [LINE]


def test_a_false_accepted_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    _mutate(conn, lambda result: result.__setitem__("accepted", "yes"))
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.__setitem__("stored", _Text("no")))
    assert type(created["stored"]) is _Text
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    created = _with(conn, lambda result: result.__setitem__("stored", _Text("no")))
    assert type(created["stored"]) is _Text
    assert _dump(conn) == before


def test_a_true_stored_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("stored", True))
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("kind"))
    assert "kind" not in created
    assert _rows(conn) == [LINE]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_action_table"))
    _mutate(
        conn,
        lambda result: result.__setitem__("kind", _Text("plugin_action_shape")),
    )
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("other")))
    assert _tables(conn) == []


def test_a_missing_readable_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("readable"))
    assert "readable" not in created
    assert _rows(conn) == [LINE]


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", False))
    _mutate(conn, lambda result: result.__setitem__("readable", "yes"))
    assert _tables(conn) == []


def test_a_missing_action_id_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("action_id"))
    _mutate(conn, lambda result: result.__setitem__("action_id", ""))
    _mutate(conn, lambda result: result.__setitem__("action_id", "   "))
    _mutate(conn, lambda result: result.__setitem__("action_id", "status.set"))
    _mutate(
        conn,
        lambda result: result.__setitem__("action_id", _Text("room.allow_join")),
    )
    _mutate(conn, lambda result: result.__setitem__("action_id", 1))
    assert _tables(conn) == []


def test_a_bad_permission_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("permission_id"))
    _mutate(conn, lambda result: result.__setitem__("permission_id", ""))
    _mutate(conn, lambda result: result.__setitem__("permission_id", "room join"))
    _mutate(
        conn,
        lambda result: result.__setitem__(
            "permission_id",
            _Text("room.join_request_decide"),
        ),
    )
    assert _tables(conn) == []


def test_a_bad_scope_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("scope"))
    _mutate(conn, lambda result: result.__setitem__("scope", "owner files"))
    _mutate(conn, lambda result: result.__setitem__("scope", _Text("session")))
    assert _tables(conn) == []


def test_a_missing_delegable_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("delegable"))
    _mutate(conn, lambda result: result.__setitem__("delegable", "yes"))
    _mutate(conn, lambda result: result.__setitem__("delegable", 1))
    assert _tables(conn) == []


def test_a_missing_reads_target_bit_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("reads_target"))
    assert "reads_target" not in created
    assert _rows(conn) == [LINE]


def test_a_true_reads_target_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("reads_target", True))
    _mutate(conn, lambda result: result.__setitem__("reads_target", "yes"))
    assert _tables(conn) == []


def test_a_missing_reads_arguments_bit_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("reads_arguments"))
    assert "reads_arguments" not in created
    assert _rows(conn) == [LINE]


def test_a_true_reads_arguments_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("reads_arguments", True))
    _mutate(conn, lambda result: result.__setitem__("reads_arguments", 1))
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_writes_nothing() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("holds_sol", True))
    _mutate(conn, lambda result: result.__setitem__("holds_sol", _Text("no")))
    _mutate(conn, lambda result: result.__setitem__("writes_balance", True))
    _mutate(conn, lambda result: result.__setitem__("routes_sol", True))
    _mutate(conn, lambda result: result.__setitem__("executed", True))
    _mutate(conn, lambda result: result.__setitem__("joins", True))
    _mutate(conn, lambda result: result.__setitem__("joins", _Text("no")))
    _mutate(conn, lambda result: result.__setitem__("balance", True))
    _mutate(conn, lambda result: result.__setitem__("internal_economy", True))
    _mutate(conn, lambda result: result.__setitem__("plugin_object_semantics", True))
    _mutate(conn, lambda result: result.__setitem__("fee", _Text("shape-secret")))
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["executed"] = False
        result["joins"] = False
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False

    created = _with(conn, marked)
    assert created["executed"] is False
    assert created["joins"] is False
    assert created["fee"] is False
    assert created["kind"] == "plugin_action_shape"
    assert _rows(conn) == [LINE]
    _stays_off(_dump(conn))


def test_a_missing_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("holds_sol")
        result.pop("writes_balance")
        result.pop("routes_sol")
        result.pop("stored")
        result.pop("executed")
        result.pop("joins")

    created = _with(conn, dropped)
    assert "holds_sol" not in created
    assert "stored" not in created
    assert "executed" not in created
    assert "joins" not in created
    assert _rows(conn) == [LINE]


def test_the_params_stay_off_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["params"] = {"room_id": "shape-secret", "body": b"shape-bytes-secret"}
        result["session_plugin_id"] = "shape-plugin-secret"
        result["session_identity_id"] = "shape-identity-secret"
        result["fields"] = (("room_id", ("string",)),)
        result["errors"] = ("schema_rejected",)

    created = _with(conn, marked)
    assert created["params"]["room_id"] == "shape-secret"
    assert created["session_plugin_id"] == "shape-plugin-secret"
    assert _rows(conn) == [LINE]
    _stays_off(_dump(conn))


def test_a_different_permission_leaves_the_row() -> None:
    conn = _private()
    planted = list(LINE)
    planted[2] = "network.external"
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_action_shape ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_scope_leaves_the_row() -> None:
    conn = _private()
    planted = list(LINE)
    planted[3] = "owner_files"
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_action_shape ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_delegable_bit_leaves_the_row() -> None:
    conn = _private()
    planted = list(LINE)
    planted[4] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_action_shape ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_reads_target_bit_leaves_the_row() -> None:
    conn = _private()
    planted = list(LINE)
    planted[5] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_action_shape ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_reads_arguments_bit_leaves_the_row() -> None:
    conn = _private()
    planted = list(LINE)
    planted[6] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_action_shape ({_COLUMNS})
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
        INSERT INTO live_plugin_action_shape ({_COLUMNS})
        VALUES ({', '.join('?' for _ in LINE)})
        """,
        LINE,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn, joins=False, params={})
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    _save(conn, action_id="network.fetch", params={})
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_action_shape SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_action_shape")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [FETCH, LINE]
    _stays_off(_dump(conn))


def test_ensure_schema_creates_no_other_table() -> None:
    conn = _private()
    live.ensure_schema(conn)
    live.ensure_schema(conn)
    assert _tables(conn) == ["live_plugin_action_shape"]
    assert _rows(conn) == []
