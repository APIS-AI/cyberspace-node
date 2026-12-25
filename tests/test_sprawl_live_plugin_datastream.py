"""A plugin datastream is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_datastream as live  # noqa: E402
import sprawl_plugin_datastream as stream  # noqa: E402


class _Text(str):
    pass


def _row(
    action_id: str = "user.datastream.request",
    target_identity_id: str = "mina",
    peer_identity_id: str = "",
    stream_id: str = "",
    relay_mode: str = "auto",
    stream_kind: str = "",
    status: str = "",
    request_ttl_seconds: object = None,
    idempotency_key: str = "",
    relay_bypass: int = 0,
) -> tuple[object, ...]:
    return (
        "plugin_datastream",
        action_id,
        target_identity_id,
        peer_identity_id,
        stream_id,
        relay_mode,
        stream_kind,
        status,
        request_ttl_seconds,
        idempotency_key,
        relay_bypass,
        1,
        "datastreams.user_to_user",
        "session",
        1,
        1,
    )


LINE = _row()
DIRECT = _row(
    relay_mode="direct",
    stream_kind="global.messaging",
    request_ttl_seconds=60,
    idempotency_key="key-1",
    relay_bypass=1,
)
LIST = _row(
    "user.datastream.list",
    target_identity_id="",
    peer_identity_id="mina",
    relay_mode="",
    status="active",
)
REVOKE = _row(
    "user.datastream.revoke",
    target_identity_id="",
    relay_mode="",
    stream_id="stream-1",
)
TTL = _row(request_ttl_seconds=60)

_COLUMNS = """
    kind, action_id, target_identity_id, peer_identity_id, stream_id,
    relay_mode, stream_kind, status, request_ttl_seconds, idempotency_key,
    relay_bypass, delegable, permission_id, scope, accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-datastream-")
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
        "action_id": "user.datastream.request",
        "target_identity_id": "mina",
    }
    fields.update(overrides)
    return fields


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_datastream(conn, **_named(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_datastream
            ORDER BY
                action_id,
                target_identity_id,
                peer_identity_id,
                stream_id,
                relay_mode,
                stream_kind,
                status,
                request_ttl_seconds,
                idempotency_key
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _save(conn, **overrides)
    except stream.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    action_id: str = "user.datastream.request",
    target_identity_id: str = "mina",
    peer_identity_id: str = "",
    stream_id: str = "",
    relay_mode: str = "auto",
    stream_kind: str = "",
    status: str = "",
    request_ttl_seconds: object = None,
    idempotency_key: str = "",
    relay_bypass: bool = False,
) -> None:
    assert result["kind"] == "plugin_datastream"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert result["opens"] is False
    assert result["joins"] is False
    assert result["delegable"] is True
    assert result["metadata_read"] is False
    assert result["action_id"] == action_id
    assert type(result["action_id"]) is str
    assert result["permission_id"] == "datastreams.user_to_user"
    assert result["scope"] == "session"
    assert result["target_identity_id"] == target_identity_id
    assert result["peer_identity_id"] == peer_identity_id
    assert result["stream_id"] == stream_id
    assert result["relay_mode"] == relay_mode
    assert result["stream_kind"] == stream_kind
    assert result["status"] == status
    assert result["request_ttl_seconds"] == request_ttl_seconds
    assert result["idempotency_key"] == idempotency_key
    assert result["relay_bypass"] is relay_bypass
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "metadata" not in result
    assert "stream-secret" not in repr(result)


def _stays_off(dumped: str) -> None:
    assert "stream-secret" not in dumped
    assert "opens" not in dumped
    assert "joins" not in dumped
    assert "metadata_read" not in dumped
    assert "metadata" not in dumped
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
    assert "node_id" not in dumped
    assert "user_id" not in dumped


def _with(conn: sqlite3.Connection, change, save=_save) -> dict[str, object]:
    original = live.check_plugin_datastream

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_datastream = wrapped
    try:
        return save(conn)
    finally:
        live.check_plugin_datastream = original


def _mutate(conn: sqlite3.Connection, change, save=_save) -> None:
    original = live.check_plugin_datastream

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_datastream = wrapped
    try:
        try:
            save(conn)
        except stream.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_datastream = original


def test_a_request_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(
        conn,
        target_identity_id="  mina  ",
        relay_mode=" AUTO ",
        relay_bypass=True,
        peer_identity_id="kip",
        stream_id="ignored",
        status="active",
        stream_kind=" GLOBAL.MESSAGING ",
        idempotency_key="  ",
        metadata={"note": "stream-secret"},
    )
    _reading(created, stream_kind="global.messaging")
    assert "metadata" not in created
    assert _rows(conn) == [_row(stream_kind="global.messaging")]
    assert _tables(conn) == ["live_plugin_datastream"]
    _stays_off(_dump(conn))


def test_a_direct_request_stores_the_bypass_bit() -> None:
    conn = _private()
    created = _save(
        conn,
        target_identity_id="mina",
        relay_mode=" DIRECT ",
        relay_bypass=True,
        stream_kind="global.messaging",
        request_ttl_seconds=60,
        idempotency_key=" key-1 ",
    )
    _reading(
        created,
        relay_mode="direct",
        stream_kind="global.messaging",
        request_ttl_seconds=60,
        idempotency_key="key-1",
        relay_bypass=True,
    )
    assert _rows(conn) == [DIRECT]


def test_the_same_request_does_not_write_again() -> None:
    conn = _private()
    _save(conn, target_identity_id="mina")
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(
        conn,
        target_identity_id="  mina  ",
        relay_mode=None,
        relay_bypass=True,
        peer_identity_id="other",
        stream_id="other",
        status="active",
        idempotency_key="",
        request_ttl_seconds="",
        metadata={"note": "later"},
    )
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [LINE]


def test_a_list_ignores_the_request_fields() -> None:
    conn = _private()
    created = _save(
        conn,
        action_id="user.datastream.list",
        peer_identity_id="  mina  ",
        status=" ACTIVE ",
        relay_mode="nope",
        stream_kind="room.chat",
        target_identity_id="mina",
        stream_id="stream-1",
    )
    _reading(
        created,
        action_id="user.datastream.list",
        target_identity_id="",
        peer_identity_id="mina",
        relay_mode="",
        status="active",
    )
    plain = _save(conn, action_id="user.datastream.list", peer_identity_id="mina", status="active")
    _reading(
        plain,
        action_id="user.datastream.list",
        target_identity_id="",
        peer_identity_id="mina",
        relay_mode="",
        status="active",
    )
    assert _rows(conn) == [LIST]


def test_another_subject_is_another_row() -> None:
    conn = _private()
    _save(conn, target_identity_id="mina")
    _save(conn, target_identity_id="mina", request_ttl_seconds=60)
    _save(
        conn,
        target_identity_id="mina",
        relay_mode="direct",
        relay_bypass=True,
        stream_kind="global.messaging",
        request_ttl_seconds=60,
        idempotency_key="key-1",
    )
    _save(
        conn,
        action_id="user.datastream.list",
        peer_identity_id="mina",
        status="active",
    )
    _save(conn, action_id="user.datastream.list")
    _save(
        conn,
        action_id="user.datastream.revoke",
        stream_id="  stream-1  ",
        relay_mode="direct",
    )
    spaced = _save(conn, target_identity_id="mina kip")
    _reading(spaced, target_identity_id="mina kip")
    assert _rows(conn) == [
        _row(
            "user.datastream.list",
            target_identity_id="",
            relay_mode="",
        ),
        LIST,
        LINE,
        TTL,
        DIRECT,
        _row(target_identity_id="mina kip"),
        REVOKE,
    ]


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "not_listed", action_id="global.message.send", relay_mode=1)
    _refuses(conn, "not_listed", action_id=_Text("user.datastream.request"))
    _refuses(conn, "not_listed", action_id=" user.datastream.request ")
    _refuses(
        conn,
        "relay_bypass",
        target_identity_id="mina",
        relay_bypass="yes",
        request_ttl_seconds=True,
    )
    _refuses(
        conn,
        "schema_rejected",
        target_identity_id="mina",
        relay_mode=_Text("auto"),
        stream_kind=1,
    )
    _refuses(
        conn,
        "schema_rejected",
        target_identity_id="mina",
        stream_kind=_Text(""),
        status=1,
    )
    _refuses(
        conn,
        "schema_rejected",
        target_identity_id="mina",
        status=_Text("active"),
        request_ttl_seconds=True,
    )
    _refuses(
        conn,
        "invalid_request_ttl",
        target_identity_id="mina",
        request_ttl_seconds=59,
        opens=True,
    )
    _refuses(
        conn,
        "invalid_request_ttl",
        target_identity_id="mina",
        request_ttl_seconds=86401,
    )
    _refuses(
        conn,
        "invalid_request_ttl",
        target_identity_id="mina",
        request_ttl_seconds=True,
    )
    _refuses(
        conn,
        "invalid_request_ttl",
        target_identity_id="mina",
        request_ttl_seconds=1.5,
    )
    _refuses(
        conn,
        "invalid_request_ttl",
        target_identity_id="mina",
        request_ttl_seconds="60",
    )
    _refuses(
        conn,
        "invalid_idempotency_key",
        target_identity_id="mina",
        idempotency_key="bad key",
        metadata=[],
    )
    _refuses(
        conn,
        "invalid_idempotency_key",
        target_identity_id="mina",
        idempotency_key="x" * 129,
    )
    _refuses(
        conn,
        "invalid_idempotency_key",
        target_identity_id="mina",
        idempotency_key=_Text("key-1"),
    )
    _refuses(
        conn,
        "invalid_idempotency_key",
        target_identity_id="mina",
        idempotency_key=1,
    )
    _refuses(
        conn,
        "schema_rejected",
        target_identity_id="mina",
        metadata=[],
        opens=True,
    )
    _refuses(
        conn,
        "target_identity_id_required",
        target_identity_id="  ",
        opens=True,
    )
    _refuses(conn, "target_identity_id_required", target_identity_id=None)
    _refuses(conn, "schema_rejected", target_identity_id=_Text("mina"), opens=True)
    _refuses(
        conn,
        "permission_denied",
        target_identity_id="mina",
        relay_mode="direct",
        stream_kind="room.chat",
    )
    _refuses(
        conn,
        "scope_mismatch",
        target_identity_id="mina",
        relay_mode="relay",
        stream_kind="room.chat",
    )
    _refuses(
        conn,
        "scope_mismatch",
        target_identity_id="mina",
        stream_kind="room.chat",
        opens=True,
    )
    _refuses(
        conn,
        "scope_mismatch",
        action_id="user.datastream.list",
        status="closed",
        opens=True,
    )
    _refuses(
        conn,
        "stream_id_required",
        action_id="user.datastream.revoke",
        stream_id="  ",
        opens=True,
    )
    _refuses(conn, "opens", target_identity_id="mina", opens="yes", joins=True)
    _refuses(conn, "does_not_open", target_identity_id="stream-secret", opens=True, joins=True)
    _refuses(conn, "joins", target_identity_id="mina", joins="yes", holds_sol=True)
    _refuses(conn, "does_not_join", target_identity_id="mina", joins=True, holds_sol=True)
    _refuses(conn, "holds_sol", target_identity_id="mina", holds_sol="yes", writes_balance=True)
    _refuses(conn, "holds_sol", target_identity_id="mina", holds_sol=True, writes_balance=True)
    _refuses(
        conn,
        "writes_balance",
        target_identity_id="mina",
        writes_balance="yes",
        routes_sol=True,
    )
    _refuses(
        conn,
        "writes_balance",
        target_identity_id="mina",
        writes_balance=True,
        routes_sol=True,
    )
    _refuses(conn, "routes_sol", target_identity_id="mina", routes_sol="yes")
    _refuses(conn, "routes_sol", target_identity_id="mina", routes_sol=True)
    assert _tables(conn) == []


def test_an_empty_idempotency_subclass_is_the_same_key() -> None:
    conn = _private()
    _save(conn, target_identity_id="mina")
    before = _dump(conn)
    again = _save(conn, target_identity_id="mina", idempotency_key=_Text(""))
    _reading(again)
    assert _dump(conn) == before


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.__setitem__("stored", _Text("no")))
    assert type(created["stored"]) is _Text
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_leaves_the_row() -> None:
    conn = _private()
    _save(conn, target_identity_id="mina")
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
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_sound_publish"))
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("plugin_datastream")))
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


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, target_identity_id="mina")
    assert "accepted" not in created
    assert _rows(conn) == [LINE]


def test_a_false_accepted_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    _mutate(conn, lambda result: result.__setitem__("accepted", "yes"))
    assert _tables(conn) == []


def test_a_missing_label_still_records_the_row() -> None:
    conn = _private()
    created = _with(
        conn,
        lambda result: (
            result.pop("permission_id"),
            result.pop("scope"),
            result.pop("delegable"),
            result.pop("relay_bypass"),
        ),
    )
    assert "permission_id" not in created
    assert "scope" not in created
    assert "delegable" not in created
    assert "relay_bypass" not in created
    assert _rows(conn) == [LINE]


def test_a_missing_direct_bypass_still_records_the_bit() -> None:
    conn = _private()

    def save(conn: sqlite3.Connection) -> dict[str, object]:
        return _save(
            conn,
            relay_mode="direct",
            relay_bypass=True,
            stream_kind="global.messaging",
        )

    created = _with(conn, lambda result: result.pop("relay_bypass"), save=save)
    assert "relay_bypass" not in created
    assert _rows(conn) == [
        _row(
            relay_mode="direct",
            stream_kind="global.messaging",
            relay_bypass=1,
        )
    ]


def test_a_wrong_label_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("action_id"))
    _mutate(conn, lambda result: result.__setitem__("action_id", ""))
    _mutate(conn, lambda result: result.__setitem__("action_id", _Text("user.datastream.request")))
    _mutate(conn, lambda result: result.__setitem__("action_id", "sound.publish"))
    _mutate(conn, lambda result: result.__setitem__("permission_id", "sound.publish"))
    _mutate(conn, lambda result: result.__setitem__("scope", "owner_files"))
    _mutate(conn, lambda result: result.__setitem__("scope", _Text("session")))
    _mutate(conn, lambda result: result.__setitem__("delegable", False))
    _mutate(conn, lambda result: result.__setitem__("delegable", _Text("no")))
    assert _tables(conn) == []


def test_a_bad_subject_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("target_identity_id", ""))
    _mutate(conn, lambda result: result.__setitem__("target_identity_id", " mina"))
    _mutate(conn, lambda result: result.__setitem__("target_identity_id", _Text("mina")))
    _mutate(conn, lambda result: result.__setitem__("peer_identity_id", "kip"))
    _mutate(conn, lambda result: result.__setitem__("stream_id", "stream-1"))
    _mutate(conn, lambda result: result.__setitem__("status", "active"))
    _mutate(conn, lambda result: result.__setitem__("relay_mode", "relay"))
    _mutate(conn, lambda result: result.__setitem__("stream_kind", "room.chat"))
    _mutate(conn, lambda result: result.pop("request_ttl_seconds"))
    _mutate(conn, lambda result: result.__setitem__("request_ttl_seconds", True))
    _mutate(conn, lambda result: result.__setitem__("request_ttl_seconds", 59))
    _mutate(conn, lambda result: result.__setitem__("request_ttl_seconds", 1.0))
    _mutate(conn, lambda result: result.__setitem__("idempotency_key", "bad key"))
    _mutate(conn, lambda result: result.__setitem__("idempotency_key", _Text("key-1")))
    _mutate(conn, lambda result: result.pop("idempotency_key"))
    _mutate(conn, lambda result: result.__setitem__("relay_bypass", True))
    assert _tables(conn) == []


def test_a_different_permission_leaves_the_row() -> None:
    conn = _private()
    _save(conn, target_identity_id="mina")
    before = _dump(conn)
    _mutate(conn, lambda result: result.__setitem__("permission_id", "files.external"))
    _mutate(conn, lambda result: result.__setitem__("relay_bypass", True))
    assert _dump(conn) == before
    assert _rows(conn) == [LINE]


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    for name in (
        "opens",
        "joins",
        "metadata_read",
        "metadata",
        "holds_sol",
        "writes_balance",
        "routes_sol",
        "balance",
        "internal_economy",
        "plugin_object_semantics",
        "fee",
    ):
        _mutate(conn, lambda result, name=name: result.__setitem__(name, True))
        _mutate(conn, lambda result, name=name: result.__setitem__(name, _Text("no")))
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()
    created = _with(
        conn,
        lambda result: result.update(
            {
                "opens": False,
                "joins": False,
                "metadata_read": False,
                "metadata": False,
                "holds_sol": False,
                "fee": False,
                "balance": False,
            }
        ),
    )
    _reading(created)
    assert _rows(conn) == [LINE]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn, target_identity_id="mina")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE live_plugin_datastream SET readable = 0")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("DELETE FROM live_plugin_datastream")
    assert _rows(conn) == [LINE]
