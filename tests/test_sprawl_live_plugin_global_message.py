"""A plugin global message is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_global_message as live  # noqa: E402
import sprawl_plugin_global_message as message  # noqa: E402


class _Text(str):
    pass


def _row(
    action_id: str = "global.message.send",
    stream_id: str = "stream-1",
    peer_identity_id: str = "",
    idempotency_key: str = "",
    limit: object = None,
    unconsumed_only: object = None,
    body_encrypted: int = 1,
) -> tuple[object, ...]:
    return (
        "plugin_global_message",
        action_id,
        stream_id,
        peer_identity_id,
        idempotency_key,
        limit,
        unconsumed_only,
        body_encrypted,
        1,
        "datastreams.user_to_user",
        "session",
        1,
        1,
    )


LINE = _row()
KEYED = _row(idempotency_key="abc.def:1")
SPACED = _row(stream_id="stream 1")
LIST = _row(
    "global.message.list",
    stream_id="",
    peer_identity_id="mina",
    limit=1,
    unconsumed_only=0,
    body_encrypted=0,
)
PLAIN = _row(
    "global.message.list",
    stream_id="",
    limit=100,
    unconsumed_only=1,
    body_encrypted=0,
)

_COLUMNS = """
    kind, action_id, stream_id, peer_identity_id, idempotency_key,
    "limit", unconsumed_only, body_encrypted, delegable, permission_id,
    scope, accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-global-message-")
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
        "action_id": "global.message.send",
        "stream_id": "stream-1",
        "body_encrypted": "cipher",
    }
    fields.update(overrides)
    return fields


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_global_message(conn, **_named(**overrides))


def _save_list(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "action_id": "global.message.list",
        "peer_identity_id": "mina",
        "limit": 1,
        "unconsumed_only": False,
    }
    fields.update(overrides)
    return live.store_plugin_global_message(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_global_message
            ORDER BY
                action_id,
                stream_id,
                peer_identity_id,
                idempotency_key,
                "limit",
                unconsumed_only
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _save(conn, **overrides)
    except message.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    action_id: str = "global.message.send",
    stream_id: str = "stream-1",
    peer_identity_id: str = "",
    idempotency_key: str = "",
    limit: object = None,
    unconsumed_only: object = None,
    body_encrypted: bool = True,
) -> None:
    assert result["kind"] == "plugin_global_message"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert result["sends"] is False
    assert result["lists"] is False
    assert result["encrypts"] is False
    assert result["joins"] is False
    assert result["delegable"] is True
    assert result["metadata_read"] is False
    assert result["mark_consumed"] is False
    assert result["action_id"] == action_id
    assert type(result["action_id"]) is str
    assert result["permission_id"] == "datastreams.user_to_user"
    assert result["scope"] == "session"
    assert result["stream_id"] == stream_id
    assert result["peer_identity_id"] == peer_identity_id
    assert result["idempotency_key"] == idempotency_key
    assert result["limit"] == limit
    assert result["unconsumed_only"] is unconsumed_only or result["unconsumed_only"] == unconsumed_only
    assert result["body_encrypted"] is body_encrypted
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "metadata" not in result
    assert "cipher" not in result.values()
    assert "cipher-secret" not in repr(result)
    assert "mail-secret" not in repr(result)


def _stays_off(dumped: str) -> None:
    assert "cipher-secret" not in dumped
    assert "mail-secret" not in dumped
    assert "sends" not in dumped
    assert "lists" not in dumped
    assert "encrypts" not in dumped
    assert "joins" not in dumped
    assert "metadata_read" not in dumped
    assert "metadata" not in dumped
    assert "mark_consumed" not in dumped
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
    original = live.check_plugin_global_message

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_global_message = wrapped
    try:
        return save(conn)
    finally:
        live.check_plugin_global_message = original


def _mutate(conn: sqlite3.Connection, change, save=_save) -> None:
    original = live.check_plugin_global_message

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_global_message = wrapped
    try:
        try:
            save(conn)
        except message.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_global_message = original


def test_a_send_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(
        conn,
        stream_id="  stream-1  ",
        body_encrypted="cipher-secret",
        idempotency_key="  ",
        peer_identity_id="kip",
        limit=0,
        mark_consumed=True,
        metadata={"note": "mail-secret"},
    )
    _reading(created)
    assert "metadata" not in created
    assert _rows(conn) == [LINE]
    assert _tables(conn) == ["live_plugin_global_message"]
    _stays_off(_dump(conn))


def test_a_keyed_send_stores_the_key_and_not_the_body() -> None:
    conn = _private()
    created = _save(
        conn,
        stream_id=" stream-1 ",
        body_encrypted="cipher-secret",
        idempotency_key=" abc.def:1 ",
    )
    _reading(created, idempotency_key="abc.def:1")
    assert _rows(conn) == [KEYED]
    assert "cipher-secret" not in _dump(conn)


def test_the_same_send_does_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(
        conn,
        stream_id="  stream-1  ",
        body_encrypted="other-cipher",
        idempotency_key="",
        limit=0,
        mark_consumed=True,
        metadata={"note": "later"},
    )
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [LINE]


def test_a_list_ignores_the_send_fields() -> None:
    conn = _private()
    created = _save_list(
        conn,
        peer_identity_id="  mina  ",
        stream_id="stream-1",
        body_encrypted="cipher-secret",
        mark_consumed=False,
    )
    _reading(
        created,
        action_id="global.message.list",
        stream_id="",
        peer_identity_id="mina",
        limit=1,
        unconsumed_only=False,
        body_encrypted=False,
    )
    plain = _save_list(
        conn,
        peer_identity_id="mina",
        limit=1,
        unconsumed_only=False,
    )
    _reading(
        plain,
        action_id="global.message.list",
        stream_id="",
        peer_identity_id="mina",
        limit=1,
        unconsumed_only=False,
        body_encrypted=False,
    )
    assert _rows(conn) == [LIST]


def test_an_omitted_list_limit_is_100() -> None:
    conn = _private()
    created = _save(conn, action_id="global.message.list", peer_identity_id="   ", limit="")
    _reading(
        created,
        action_id="global.message.list",
        stream_id="",
        limit=100,
        unconsumed_only=True,
        body_encrypted=False,
    )
    assert _rows(conn) == [PLAIN]


def test_another_subject_is_another_row() -> None:
    conn = _private()
    _save(conn, action_id="global.message.list")
    _save_list(conn)
    _save(conn, stream_id="stream 1")
    _save(conn)
    _save(conn, idempotency_key="abc.def:1")
    spaced_peer = _save_list(conn, peer_identity_id="mina kip", limit=100, unconsumed_only=True)
    _reading(
        spaced_peer,
        action_id="global.message.list",
        stream_id="",
        peer_identity_id="mina kip",
        limit=100,
        unconsumed_only=True,
        body_encrypted=False,
    )
    assert _rows(conn) == [
        PLAIN,
        _row(
            "global.message.list",
            stream_id="",
            peer_identity_id="mina",
            limit=1,
            unconsumed_only=0,
            body_encrypted=0,
        ),
        _row(
            "global.message.list",
            stream_id="",
            peer_identity_id="mina kip",
            limit=100,
            unconsumed_only=1,
            body_encrypted=0,
        ),
        SPACED,
        LINE,
        KEYED,
    ]


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "not_listed", action_id="mail-secret", idempotency_key=1)
    _refuses(conn, "not_listed", action_id=_Text("global.message.send"))
    _refuses(conn, "not_listed", action_id=" global.message.send ")
    _refuses(
        conn,
        "invalid_idempotency_key",
        idempotency_key="bad key",
        metadata=[],
    )
    _refuses(conn, "invalid_idempotency_key", idempotency_key="y" * 129)
    _refuses(conn, "invalid_idempotency_key", idempotency_key=_Text("key-1"))
    _refuses(conn, "invalid_idempotency_key", idempotency_key=_Text("   "))
    _refuses(conn, "invalid_idempotency_key", idempotency_key=1)
    _refuses(conn, "schema_rejected", metadata=[], stream_id="  ")
    _refuses(conn, "stream_id_required", stream_id="  ", body_encrypted="", sends=True)
    _refuses(conn, "stream_id_required", stream_id=None)
    _refuses(conn, "stream_id_required", stream_id=_Text("stream-1"))
    _refuses(conn, "body_encrypted_required", body_encrypted="   ", encrypts=True)
    _refuses(conn, "body_encrypted_required", body_encrypted=None)
    _refuses(conn, "body_encrypted_required", body_encrypted=_Text("cipher"))
    _refuses(conn, "encrypts", encrypts="yes", sends=True)
    _refuses(conn, "does_not_encrypt", encrypts=True, sends=True)
    _refuses(
        conn,
        "schema_rejected",
        action_id="global.message.list",
        peer_identity_id=1,
        mark_consumed=True,
    )
    _refuses(
        conn,
        "mark_consumed",
        action_id="global.message.list",
        mark_consumed="yes",
        limit=0,
    )
    _refuses(
        conn,
        "mark_consumed_unscoped",
        action_id="global.message.list",
        mark_consumed=True,
        limit=0,
    )
    _refuses(
        conn,
        "unconsumed_only",
        action_id="global.message.list",
        unconsumed_only="yes",
        limit=0,
    )
    _refuses(conn, "invalid_limit", action_id="global.message.list", limit=0, lists=True)
    _refuses(conn, "invalid_limit", action_id="global.message.list", limit=101)
    _refuses(conn, "invalid_limit", action_id="global.message.list", limit=True)
    _refuses(conn, "invalid_limit", action_id="global.message.list", limit="10")
    _refuses(conn, "sends", sends="yes", lists=True)
    _refuses(conn, "does_not_send", sends=True, lists=True)
    _refuses(
        conn,
        "lists",
        action_id="global.message.list",
        lists="yes",
        joins=True,
    )
    _refuses(
        conn,
        "does_not_list",
        action_id="global.message.list",
        lists=True,
        joins=True,
    )
    _refuses(conn, "joins", joins="yes", holds_sol=True)
    _refuses(conn, "does_not_join", joins=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol="yes", writes_balance=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance="yes", routes_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "routes_sol", routes_sol="yes")
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _tables(conn) == []


def test_an_empty_idempotency_subclass_is_the_same_key() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    again = _save(conn, idempotency_key=_Text(""))
    _reading(again)
    assert _dump(conn) == before


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()
    result = _with(conn, lambda result: result.__setitem__("stored", "no"))
    assert result["stored"] == "no"
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    result = _with(conn, lambda result: result.__setitem__("stored", _Text("no")))
    assert result["stored"] == "no"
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
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_datastream"))
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("plugin_global_message")))
    assert _tables(conn) == []


def test_a_missing_readable_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("readable"))
    assert "readable" not in created
    assert _rows(conn) == [LINE]


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", False))
    assert _tables(conn) == []


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("accepted", None))
    _reading(created)
    assert _rows(conn) == [LINE]


def test_a_false_accepted_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    assert _tables(conn) == []


def test_a_missing_label_still_records_the_row() -> None:
    conn = _private()
    created = _with(
        conn,
        lambda result: (
            result.pop("permission_id"),
            result.pop("scope"),
            result.pop("delegable"),
        ),
    )
    assert "permission_id" not in created
    assert "scope" not in created
    assert "delegable" not in created
    assert _rows(conn) == [LINE]


def test_a_missing_body_bit_still_records_the_derived_bit() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("body_encrypted"))
    assert "body_encrypted" not in created
    listed = _with(
        conn,
        lambda result: result.pop("body_encrypted"),
        lambda conn: _save_list(conn),
    )
    assert "body_encrypted" not in listed
    assert _rows(conn) == [
        LIST,
        LINE,
    ]


def test_a_wrong_label_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("action_id"))
    _mutate(conn, lambda result: result.__setitem__("action_id", ""))
    _mutate(conn, lambda result: result.__setitem__("action_id", _Text("global.message.send")))
    _mutate(conn, lambda result: result.__setitem__("action_id", "sound.publish"))
    _mutate(conn, lambda result: result.__setitem__("permission_id", "sound.publish"))
    _mutate(conn, lambda result: result.__setitem__("scope", "owner_files"))
    _mutate(conn, lambda result: result.__setitem__("scope", _Text("session")))
    _mutate(conn, lambda result: result.__setitem__("delegable", False))
    _mutate(conn, lambda result: result.__setitem__("delegable", _Text("no")))
    assert _tables(conn) == []


def test_a_bad_subject_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("stream_id", ""))
    _mutate(conn, lambda result: result.__setitem__("stream_id", " stream-1"))
    _mutate(conn, lambda result: result.__setitem__("stream_id", _Text("stream-1")))
    _mutate(conn, lambda result: result.__setitem__("peer_identity_id", "kip"))
    _mutate(conn, lambda result: result.pop("limit"))
    _mutate(conn, lambda result: result.__setitem__("limit", 0))
    _mutate(conn, lambda result: result.__setitem__("limit", True))
    _mutate(conn, lambda result: result.__setitem__("unconsumed_only", False))
    _mutate(conn, lambda result: result.pop("unconsumed_only"))
    _mutate(conn, lambda result: result.__setitem__("idempotency_key", "bad key"))
    _mutate(conn, lambda result: result.__setitem__("idempotency_key", _Text("key-1")))
    _mutate(conn, lambda result: result.pop("idempotency_key"))
    _mutate(conn, lambda result: result.__setitem__("body_encrypted", False))
    _mutate(conn, lambda result: result.__setitem__("body_encrypted", "cipher-secret"))
    _mutate(
        conn,
        lambda result: result.__setitem__("stream_id", "stream-1"),
        lambda conn: _save_list(conn),
    )
    _mutate(
        conn,
        lambda result: result.__setitem__("limit", None),
        lambda conn: _save_list(conn),
    )
    _mutate(
        conn,
        lambda result: result.__setitem__("unconsumed_only", None),
        lambda conn: _save_list(conn),
    )
    _mutate(
        conn,
        lambda result: result.__setitem__("unconsumed_only", 1),
        lambda conn: _save_list(conn),
    )
    _mutate(
        conn,
        lambda result: result.__setitem__("body_encrypted", True),
        lambda conn: _save_list(conn),
    )
    _mutate(
        conn,
        lambda result: result.__setitem__("peer_identity_id", " mina"),
        lambda conn: _save_list(conn),
    )
    assert _tables(conn) == []


def test_a_different_permission_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    _mutate(conn, lambda result: result.__setitem__("permission_id", "files.external"))
    _mutate(conn, lambda result: result.__setitem__("body_encrypted", False))
    assert _dump(conn) == before
    assert _rows(conn) == [LINE]


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    for name in (
        "sends",
        "lists",
        "encrypts",
        "joins",
        "metadata_read",
        "metadata",
        "mark_consumed",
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
                "sends": False,
                "lists": False,
                "encrypts": False,
                "joins": False,
                "metadata_read": False,
                "metadata": False,
                "mark_consumed": False,
                "holds_sol": False,
                "fee": False,
                "balance": False,
            }
        ),
    )
    assert created["metadata"] is False
    assert created["fee"] is False
    assert created["balance"] is False
    assert created["sends"] is False
    assert created["kind"] == "plugin_global_message"
    assert created["stored"] is False
    assert _rows(conn) == [LINE]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE live_plugin_global_message SET readable = 0")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("DELETE FROM live_plugin_global_message")
    assert _rows(conn) == [LINE]
