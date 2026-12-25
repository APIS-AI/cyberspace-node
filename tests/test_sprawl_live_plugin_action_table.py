"""A plugin action table row is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_action_table as live  # noqa: E402
import sprawl_plugin_action_table as action_table  # noqa: E402


class _Text(str):
    pass


class _Tuple(tuple):
    pass


_SESSION = (
    "schema_rejected\n"
    "request_rejected\n"
    "permission_denied\n"
    "scope_mismatch\n"
    "identity_mismatch"
)
_NETWORK = (
    "schema_rejected\n"
    "request_rejected\n"
    "permission_denied\n"
    "network_scope_denied\n"
    "url_rejected\n"
    "credential_rejected"
)
_FILES = (
    "schema_rejected\n"
    "request_rejected\n"
    "permission_denied\n"
    "file_scope_denied\n"
    "root_not_granted\n"
    "path_rejected\n"
    "access_denied"
)
_JOIN = "room_id string\njoin_request_id string\nreason string"
_ROOT = "root string\npath string"

_SPECS = (
    (
        "artifacts.list",
        "datapipes.artifacts.read",
        "session",
        0,
        "parcel_id string",
        _SESSION,
    ),
    (
        "files.list",
        "files.external",
        "owner_files",
        0,
        _ROOT,
        _FILES,
    ),
    (
        "files.read",
        "files.external",
        "owner_files",
        0,
        _ROOT,
        _FILES,
    ),
    (
        "files.write",
        "files.external",
        "owner_files",
        0,
        "root string\npath string\nbody string bytes",
        _FILES,
    ),
    (
        "global.message.list",
        "datastreams.user_to_user",
        "session",
        1,
        (
            "peer_identity_id string\n"
            "mark_consumed boolean\n"
            "limit integer\n"
            "unconsumed_only boolean"
        ),
        _SESSION,
    ),
    (
        "global.message.send",
        "datastreams.user_to_user",
        "session",
        1,
        (
            "stream_id string\n"
            "body_encrypted string\n"
            "idempotency_key string\n"
            "metadata object"
        ),
        _SESSION,
    ),
    (
        "network.fetch",
        "network.external",
        "owner_network",
        0,
        (
            "url string\n"
            "method string\n"
            "headers object\n"
            "body string bytes\n"
            "credential_id string"
        ),
        _NETWORK,
    ),
    (
        "room.allow_join",
        "room.join_request_decide",
        "session",
        1,
        _JOIN,
        _SESSION,
    ),
    (
        "room.deny_join",
        "room.join_request_decide",
        "session",
        1,
        _JOIN,
        _SESSION,
    ),
    (
        "sound.publish",
        "sound.publish",
        "session",
        0,
        (
            "source string\n"
            "mode string\n"
            "x integer float\n"
            "y integer float\n"
            "z integer float"
        ),
        _SESSION,
    ),
    (
        "user.datastream.list",
        "datastreams.user_to_user",
        "session",
        1,
        "peer_identity_id string\nstatus string",
        _SESSION,
    ),
    (
        "user.datastream.request",
        "datastreams.user_to_user",
        "session",
        1,
        (
            "target_identity_id string\n"
            "relay_mode string\n"
            "stream_kind string\n"
            "idempotency_key string\n"
            "request_ttl_seconds integer\n"
            "metadata object"
        ),
        _SESSION,
    ),
    (
        "user.datastream.revoke",
        "datastreams.user_to_user",
        "session",
        1,
        "stream_id string",
        _SESSION,
    ),
)


def _row(spec: tuple[object, ...] = _SPECS[7]) -> tuple[object, ...]:
    action_id, permission_id, scope, delegable, fields, errors = spec
    return (
        "plugin_action_table",
        action_id,
        permission_id,
        scope,
        delegable,
        fields,
        errors,
        1,
        1,
    )


ALLOW = _row()
FETCH = _row(_SPECS[6])

_COLUMNS = """
    kind, action_id, permission_id, scope, delegable, fields, errors,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-action-table-")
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
    }
    fields.update(overrides)
    return fields


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_action_table(conn, **_named(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_action_table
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
    delegable: bool = True,
    permission_id: str = "room.join_request_decide",
    scope: str = "session",
) -> None:
    assert result["kind"] == "plugin_action_table"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert result["executed"] is False
    assert result["joins"] is False
    assert result["action_id"] == action_id
    assert type(result["action_id"]) is str
    assert result["permission_id"] == permission_id
    assert result["scope"] == scope
    assert result["delegable"] is delegable
    assert type(result["fields"]) is tuple
    assert type(result["errors"]) is tuple
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "params" not in result
    assert "table-secret" not in repr(result)


def _stays_off(dumped: str) -> None:
    assert "table-secret" not in dumped
    assert "executed" not in dumped
    assert "joins" not in dumped
    assert "params" not in dumped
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
    assert "session_plugin_id" not in dumped
    assert "reads_target" not in dumped
    assert "reads_arguments" not in dumped


def _with(
    conn: sqlite3.Connection,
    change,
    save=_save,
) -> dict[str, object]:
    original = live.check_plugin_action_table

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_action_table = wrapped
    try:
        return save(conn)
    finally:
        live.check_plugin_action_table = original


def _mutate(conn: sqlite3.Connection, change, save=_save) -> None:
    original = live.check_plugin_action_table

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_action_table = wrapped
    try:
        try:
            save(conn)
        except action_table.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_action_table = original


def test_a_row_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(conn)
    _reading(created)
    assert created["fields"] == (
        ("room_id", ("string",)),
        ("join_request_id", ("string",)),
        ("reason", ("string",)),
    )
    assert created["errors"] == (
        "schema_rejected",
        "request_rejected",
        "permission_denied",
        "scope_mismatch",
        "identity_mismatch",
    )
    assert _rows(conn) == [ALLOW]
    assert _tables(conn) == ["live_plugin_action_table"]
    _stays_off(_dump(conn))


def test_the_same_action_does_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn, executes=False, joins=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_another_action_is_another_row() -> None:
    conn = _private()
    _save(conn)
    other = _save(conn, action_id="network.fetch")
    _reading(
        other,
        action_id="network.fetch",
        delegable=False,
        permission_id="network.external",
        scope="owner_network",
    )
    assert other["fields"][3] == ("body", ("string", "bytes"))
    assert _rows(conn) == [FETCH, ALLOW]


def test_each_action_records_the_check() -> None:
    conn = _private()
    for spec in _SPECS:
        seen = _save(conn, action_id=spec[0])
        _reading(
            seen,
            action_id=spec[0],
            permission_id=spec[1],
            scope=spec[2],
            delegable=spec[3] == 1,
        )
    assert _rows(conn) == [_row(spec) for spec in _SPECS]
    assert len(_rows(conn)) == 13


def test_the_defaults_record_one_row() -> None:
    conn = _private()
    created = live.store_plugin_action_table(conn, action_id="sound.publish")
    _reading(
        created,
        action_id="sound.publish",
        delegable=False,
        permission_id="sound.publish",
    )
    assert _rows(conn) == [_row(_SPECS[9])]


def test_a_bad_action_id_writes_nothing() -> None:
    _refuses(_private(), "not_listed", action_id="")
    _refuses(_private(), "not_listed", action_id="   ")
    _refuses(_private(), "not_listed", action_id=" room.allow_join")
    _refuses(_private(), "not_listed", action_id="room.allow_join ")
    _refuses(_private(), "not_listed", action_id="status.set")
    _refuses(_private(), "not_listed", action_id="status.read")
    _refuses(_private(), "not_listed", action_id=1)
    _refuses(_private(), "not_listed", action_id=None)
    _refuses(_private(), "not_listed", action_id=_Text("room.allow_join"))
    _refuses(_private(), "not_listed", action_id=_Text("table-secret"))
    _refuses(_private(), "not_listed", action_id="table-secret", executes=True)
    _refuses(_private(), "not_listed", action_id="", executes="yes")


def test_the_quiet_flags_are_checked_in_order() -> None:
    _refuses(_private(), "executes", executes="yes", joins=True)
    _refuses(_private(), "does_not_execute", executes=True, joins=True)
    _refuses(_private(), "joins", joins="yes", holds_sol=True)
    _refuses(_private(), "does_not_join", joins=True, holds_sol=True)
    _refuses(_private(), "holds_sol", holds_sol="yes")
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


def test_action_id_has_no_default() -> None:
    conn = _private()
    try:
        live.store_plugin_action_table(conn)
    except TypeError:
        pass
    else:
        raise AssertionError("action_id")
    assert _tables(conn) == []


def test_positional_arguments_are_refused() -> None:
    conn = _private()
    try:
        live.store_plugin_action_table(conn, "room.allow_join")
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_shape_field_is_not_this_store() -> None:
    conn = _private()
    try:
        live.store_plugin_action_table(
            conn,
            action_id="room.allow_join",
            params={"room_id": "table-secret"},
        )
    except TypeError:
        pass
    else:
        raise AssertionError("params")
    assert _tables(conn) == []


def test_a_plugin_id_is_not_this_store() -> None:
    conn = _private()
    try:
        live.store_plugin_action_table(
            conn,
            action_id="room.allow_join",
            plugin_id="table-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("plugin_id")
    assert _tables(conn) == []


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("accepted", None))
    _reading(created)
    assert "accepted" not in created
    assert _rows(conn) == [ALLOW]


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
    assert _rows(conn) == [ALLOW]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_host_summary"))
    _mutate(
        conn,
        lambda result: result.__setitem__("kind", _Text("plugin_action_table")),
    )
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("other")))
    assert _tables(conn) == []


def test_a_missing_readable_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("readable"))
    assert "readable" not in created
    assert _rows(conn) == [ALLOW]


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
    _mutate(conn, lambda result: result.__setitem__("action_id", " room.allow_join"))
    _mutate(conn, lambda result: result.__setitem__("action_id", "table-secret"))
    _mutate(conn, lambda result: result.__setitem__("action_id", "status.set"))
    _mutate(
        conn,
        lambda result: result.__setitem__("action_id", _Text("room.allow_join")),
    )
    _mutate(conn, lambda result: result.__setitem__("action_id", 1))
    assert _tables(conn) == []


def test_a_missing_claim_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("permission_id"))
    _mutate(conn, lambda result: result.pop("scope"))
    _mutate(conn, lambda result: result.pop("delegable"))
    _mutate(conn, lambda result: result.pop("fields"))
    _mutate(conn, lambda result: result.pop("errors"))
    _mutate(conn, lambda result: result.__setitem__("permission_id", ""))
    _mutate(conn, lambda result: result.__setitem__("permission_id", _Text("room.join_request_decide")))
    _mutate(conn, lambda result: result.__setitem__("scope", "session "))
    _mutate(conn, lambda result: result.__setitem__("delegable", "yes"))
    _mutate(conn, lambda result: result.__setitem__("delegable", 1))
    _mutate(conn, lambda result: result.__setitem__("fields", ()))
    _mutate(conn, lambda result: result.__setitem__("fields", [("room_id", ("string",))]))
    _mutate(conn, lambda result: result.__setitem__("fields", _Tuple((("room_id", ("string",)),))))
    _mutate(conn, lambda result: result.__setitem__("fields", (("room_id", ("string",), "extra"),)))
    _mutate(conn, lambda result: result.__setitem__("fields", ((_Text("room_id"), ("string",)),)))
    _mutate(conn, lambda result: result.__setitem__("fields", (("room id", ("string",)),)))
    _mutate(conn, lambda result: result.__setitem__("errors", ()))
    _mutate(conn, lambda result: result.__setitem__("errors", _Tuple(("schema_rejected",))))
    _mutate(conn, lambda result: result.__setitem__("errors", (_Text("schema_rejected"),)))
    _mutate(conn, lambda result: result.__setitem__("errors", ("schema rejected",)))
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_writes_nothing() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("holds_sol", True))
    _mutate(conn, lambda result: result.__setitem__("holds_sol", _Text("no")))
    _mutate(conn, lambda result: result.__setitem__("writes_balance", True))
    _mutate(conn, lambda result: result.__setitem__("routes_sol", True))
    _mutate(conn, lambda result: result.__setitem__("joins", True))
    _mutate(conn, lambda result: result.__setitem__("joins", _Text("no")))
    _mutate(conn, lambda result: result.__setitem__("executed", True))
    _mutate(conn, lambda result: result.__setitem__("executed", _Text("no")))
    _mutate(conn, lambda result: result.__setitem__("balance", True))
    _mutate(conn, lambda result: result.__setitem__("internal_economy", True))
    _mutate(conn, lambda result: result.__setitem__("plugin_object_semantics", True))
    _mutate(conn, lambda result: result.__setitem__("fee", _Text("table-secret")))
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
    assert created["kind"] == "plugin_action_table"
    assert _rows(conn) == [ALLOW]
    _stays_off(_dump(conn))


def test_a_missing_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("holds_sol")
        result.pop("writes_balance")
        result.pop("routes_sol")
        result.pop("stored")
        result.pop("joins")
        result.pop("executed")

    created = _with(conn, dropped)
    assert "holds_sol" not in created
    assert "stored" not in created
    assert "joins" not in created
    assert "executed" not in created
    assert _rows(conn) == [ALLOW]


def _plant(conn: sqlite3.Connection, planted: list[object]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_action_table ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )


def test_a_different_permission_leaves_the_row() -> None:
    conn = _private()
    planted = list(ALLOW)
    planted[2] = "room.edit"
    _plant(conn, planted)
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_scope_leaves_the_row() -> None:
    conn = _private()
    planted = list(ALLOW)
    planted[3] = "owner_files"
    _plant(conn, planted)
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_delegable_bit_leaves_the_row() -> None:
    conn = _private()
    planted = list(ALLOW)
    planted[4] = 0
    _plant(conn, planted)
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_fields_text_leaves_the_row() -> None:
    conn = _private()
    planted = list(ALLOW)
    planted[5] = "reason string\nroom_id string\njoin_request_id string"
    _plant(conn, planted)
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_errors_text_leaves_the_row() -> None:
    conn = _private()
    planted = list(ALLOW)
    planted[6] = "schema_rejected"
    _plant(conn, planted)
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_same_planted_key_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, list(ALLOW))
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn, joins=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    _save(conn, action_id="network.fetch")
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_action_table SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_action_table")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [FETCH, ALLOW]
    _stays_off(_dump(conn))


def test_ensure_schema_creates_no_other_table() -> None:
    conn = _private()
    live.ensure_schema(conn)
    live.ensure_schema(conn)
    assert _tables(conn) == ["live_plugin_action_table"]
    assert _rows(conn) == []
