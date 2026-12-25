"""A plugin file action is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_file_action as live  # noqa: E402
import sprawl_plugin_file_action as action  # noqa: E402


class _Text(str):
    pass


def _row(
    action_id: str = "files.read",
    root: str = "notes",
    path: str = "a.txt",
    access: str = "read",
    body_bytes: int = 0,
) -> tuple[object, ...]:
    return (
        "plugin_file_action",
        action_id,
        root,
        path,
        access,
        body_bytes,
        "files.external",
        "owner_files",
        1,
        1,
    )


LINE = _row()
LIST = _row("files.list", path="")
LIST_DIR = _row("files.list")
ACCESS = _row(access="write")
NESTED = _row(path="dir/a.txt")
OTHER = _row(root="other")
ZERO = _row("files.write", access="write")
WRITE = _row("files.write", access="write", body_bytes=2)
SPACED = _row(path="a b.txt")

_COLUMNS = """
    kind, action_id, root, path, access, body_bytes,
    permission_id, scope, accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-file-action-")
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
        "action_id": "files.read",
        "root": "notes",
        "path": "a.txt",
    }
    fields.update(overrides)
    return fields


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_file_action(conn, **_named(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_file_action
            ORDER BY action_id, root, path, access, body_bytes
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _save(conn, **overrides)
    except action.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    action_id: str = "files.read",
    root: str = "notes",
    path: str = "a.txt",
    access: str = "read",
    body_bytes: int = 0,
) -> None:
    assert result["kind"] == "plugin_file_action"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert result["performed"] is False
    assert result["returns_path"] is False
    assert result["delegable"] is False
    assert result["joins"] is False
    assert result["action_id"] == action_id
    assert type(result["action_id"]) is str
    assert result["permission_id"] == "files.external"
    assert result["scope"] == "owner_files"
    assert result["root"] == root
    assert type(result["root"]) is str
    assert result["path"] == path
    assert type(result["path"]) is str
    assert result["access"] == access
    assert type(result["access"]) is str
    assert result["body_bytes"] == body_bytes
    assert type(result["body_bytes"]) is int
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "body" not in result
    assert "file-secret" not in repr(result)


def _stays_off(dumped: str) -> None:
    assert "file-secret" not in dumped
    assert "performed" not in dumped
    assert "returns_path" not in dumped
    assert "delegable" not in dumped
    assert "joins" not in dumped
    assert "owner_scope" not in dumped
    assert "granted" not in dumped
    assert "performs" not in dumped
    assert "delegates" not in dumped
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
    original = live.check_plugin_file_action

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_file_action = wrapped
    try:
        return save(conn)
    finally:
        live.check_plugin_file_action = original


def _mutate(conn: sqlite3.Connection, change, save=_save) -> None:
    original = live.check_plugin_file_action

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_file_action = wrapped
    try:
        try:
            save(conn)
        except action.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_file_action = original


def test_a_read_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(conn)
    _reading(created)
    assert _rows(conn) == [LINE]
    assert _tables(conn) == ["live_plugin_file_action"]
    _stays_off(_dump(conn))


def test_the_same_action_does_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(
        conn,
        owner_scope=True,
        granted=True,
        access="read",
        returns_path=False,
        performs=False,
        delegates=False,
        joins=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [LINE]


def test_the_same_write_size_does_not_keep_the_body() -> None:
    conn = _private()
    created = _save(
        conn,
        action_id="files.write",
        access="write",
        body="file-secret",
    )
    _reading(created, action_id="files.write", access="write", body_bytes=11)
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(
        conn,
        action_id="files.write",
        access="write",
        body="x" * 11,
    )
    _reading(again, action_id="files.write", access="write", body_bytes=11)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _stays_off(_dump(conn))


def test_another_action_root_path_or_size_is_another_row() -> None:
    conn = _private()
    _save(conn)
    listed = _save(conn, action_id="files.list", path="")
    _reading(listed, action_id="files.list", path="")
    listed_dir = _save(conn, action_id="files.list")
    _reading(listed_dir, action_id="files.list")
    nested = _save(conn, path="dir/a.txt")
    _reading(nested, path="dir/a.txt")
    other = _save(conn, root="other")
    _reading(other, root="other")
    access = _save(conn, access="write")
    _reading(access, access="write")
    zero = _save(conn, action_id="files.write", access="write", body="")
    _reading(zero, action_id="files.write", access="write")
    written = _save(
        conn,
        action_id="files.write",
        access="write",
        body=b"\x00\x01",
    )
    _reading(written, action_id="files.write", access="write", body_bytes=2)
    again = _save(
        conn,
        action_id="files.write",
        access="write",
        body=bytearray(b"\x00\x01"),
    )
    _reading(again, action_id="files.write", access="write", body_bytes=2)
    assert _rows(conn) == [
        LIST,
        LIST_DIR,
        LINE,
        ACCESS,
        NESTED,
        OTHER,
        ZERO,
        WRITE,
    ]
    _stays_off(_dump(conn))


def test_a_path_space_is_kept() -> None:
    conn = _private()
    created = _save(conn, path="a b.txt")
    _reading(created, path="a b.txt")
    assert _rows(conn) == [SPACED]


def test_a_root_with_the_grant_characters_is_kept() -> None:
    conn = _private()
    created = _save(conn, root="my_notes-1")
    _reading(created, root="my_notes-1")
    assert _rows(conn) == [_row(root="my_notes-1")]


def test_a_deep_relative_path_is_stored() -> None:
    conn = _private()
    path = "/".join(["a"] * 16)
    created = _save(conn, path=path)
    _reading(created, path=path)
    assert _rows(conn) == [_row(path=path)]


def test_a_utf8_body_counts_bytes() -> None:
    conn = _private()
    created = _save(
        conn,
        action_id="files.write",
        access="write",
        body="\u00e9",
    )
    _reading(created, action_id="files.write", access="write", body_bytes=2)
    assert _rows(conn) == [WRITE]


def test_the_largest_body_is_stored() -> None:
    conn = _private()
    created = _save(
        conn,
        action_id="files.write",
        access="write",
        body="x" * (1024 * 1024),
    )
    _reading(
        created,
        action_id="files.write",
        access="write",
        body_bytes=1024 * 1024,
    )
    assert _rows(conn) == [
        _row("files.write", access="write", body_bytes=1024 * 1024)
    ]


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "not_listed", action_id=1, root=1)
    _refuses(conn, "not_listed", action_id="")
    _refuses(conn, "not_listed", action_id=" files.read")
    _refuses(conn, "not_listed", action_id="files.read ")
    _refuses(conn, "not_listed", action_id=_Text("files.read"))
    _refuses(conn, "not_listed", action_id="status.set", root="file-secret")
    _refuses(conn, "root_rejected", root="", path="../a.txt")
    _refuses(conn, "root_rejected", root="   ")
    _refuses(conn, "root_rejected", root=None)
    _refuses(conn, "root_rejected", root=1)
    _refuses(conn, "root_rejected", root=_Text("notes"))
    _refuses(conn, "root_not_granted", root="../notes", path="../a.txt")
    _refuses(conn, "root_not_granted", root="notes.txt")
    _refuses(conn, "root_not_granted", root="n" * 65)
    _refuses(
        conn,
        "path_rejected",
        action_id="files.write",
        path="",
        body="x" * (1024 * 1024 + 1),
    )
    _refuses(conn, "path_rejected", path=1)
    _refuses(conn, "path_rejected", path=_Text("a.txt"))
    _refuses(conn, "path_rejected", path="/file-secret")
    _refuses(conn, "path_rejected", path="a/../b")
    _refuses(conn, "path_rejected", path="a\\b")
    _refuses(conn, "path_rejected", path="a/./b")
    _refuses(conn, "path_rejected", path="a/\x00b")
    _refuses(conn, "path_rejected", path="/".join(["a"] * 17))
    _refuses(
        conn,
        "request_rejected",
        action_id="files.write",
        access="read",
    )
    _refuses(
        conn,
        "request_rejected",
        action_id="files.write",
        access="write",
        body=_Text("hi"),
    )
    _refuses(
        conn,
        "request_rejected",
        action_id="files.write",
        access="write",
        body=_Text(""),
    )
    _refuses(
        conn,
        "request_rejected",
        action_id="files.write",
        access="write",
        body=memoryview(b"hi"),
    )
    _refuses(
        conn,
        "file_too_large",
        action_id="files.write",
        access="write",
        body="x" * (1024 * 1024 + 1),
        owner_scope=False,
    )
    _refuses(conn, "schema_rejected", body="file-secret", returns_path=True)
    _refuses(
        conn,
        "schema_rejected",
        action_id="files.list",
        path="",
        body="hi",
    )
    _refuses(conn, "owner_scope", owner_scope="yes", granted=False)
    _refuses(conn, "file_scope_denied", owner_scope=False, granted=False)
    _refuses(conn, "granted", granted="yes", access=1)
    _refuses(conn, "root_not_granted", granted=False, access=1)
    _refuses(
        conn,
        "access_denied",
        action_id="files.write",
        access=_Text("write"),
        body="hi",
        returns_path=True,
    )
    _refuses(
        conn,
        "access_denied",
        action_id="files.write",
        access="read",
        body="hi",
        returns_path=True,
    )
    _refuses(conn, "access_denied", access=1, returns_path=True)
    _refuses(conn, "returns_path", returns_path="yes", performs=True)
    _refuses(conn, "returns_path", returns_path=True, performs=True)
    _refuses(conn, "performs", performs="yes", delegates=True)
    _refuses(conn, "does_not_perform", performs=True, delegates=True)
    _refuses(conn, "delegates", delegates="yes", joins=True)
    _refuses(conn, "not_delegable", delegates=True, joins=True)
    _refuses(conn, "joins", joins="yes", holds_sol=True)
    _refuses(conn, "does_not_join", joins=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol="yes", writes_balance=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance="yes", routes_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "routes_sol", routes_sol="yes")
    _refuses(conn, "routes_sol", routes_sol=True)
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
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_network_fetch"))
    _mutate(
        conn,
        lambda result: result.__setitem__("kind", _Text("plugin_file_action")),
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


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn)
    assert "accepted" not in created
    assert _rows(conn) == [LINE]


def test_a_false_accepted_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    _mutate(conn, lambda result: result.__setitem__("accepted", "yes"))
    assert _tables(conn) == []


def test_a_bad_identity_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("action_id"))
    _mutate(conn, lambda result: result.__setitem__("action_id", ""))
    _mutate(conn, lambda result: result.__setitem__("action_id", _Text("files.read")))
    _mutate(conn, lambda result: result.__setitem__("action_id", "files.send"))
    _mutate(conn, lambda result: result.pop("root"))
    _mutate(conn, lambda result: result.__setitem__("root", ""))
    _mutate(conn, lambda result: result.__setitem__("root", " notes"))
    _mutate(conn, lambda result: result.__setitem__("root", _Text("notes")))
    _mutate(conn, lambda result: result.__setitem__("root", "n" * 65))
    _mutate(conn, lambda result: result.pop("path"))
    _mutate(conn, lambda result: result.__setitem__("path", ""))
    _mutate(conn, lambda result: result.__setitem__("path", "/etc/passwd"))
    _mutate(conn, lambda result: result.__setitem__("path", _Text("a.txt")))
    _mutate(conn, lambda result: result.pop("access"))
    _mutate(conn, lambda result: result.__setitem__("access", "admin"))
    _mutate(conn, lambda result: result.__setitem__("access", _Text("read")))
    _mutate(conn, lambda result: result.pop("body_bytes"))
    _mutate(conn, lambda result: result.__setitem__("body_bytes", True))
    _mutate(conn, lambda result: result.__setitem__("body_bytes", 1))
    _mutate(conn, lambda result: result.__setitem__("body_bytes", -1))
    _mutate(
        conn,
        lambda result: result.__setitem__("body_bytes", 1024 * 1024 + 1),
    )
    _mutate(
        conn,
        lambda result: result.__setitem__("access", "read"),
        lambda conn: _save(
            conn,
            action_id="files.write",
            access="write",
            body="hi",
        ),
    )
    assert _tables(conn) == []


def test_a_missing_label_still_records_the_row() -> None:
    conn = _private()
    created = _with(
        conn,
        lambda result: (
            result.pop("permission_id"),
            result.pop("scope"),
        ),
    )
    assert "permission_id" not in created
    assert "scope" not in created
    assert _rows(conn) == [LINE]


def test_a_wrong_label_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("permission_id", ""))
    _mutate(
        conn,
        lambda result: result.__setitem__("permission_id", _Text("files.external")),
    )
    _mutate(conn, lambda result: result.__setitem__("scope", "owner_network"))
    _mutate(conn, lambda result: result.__setitem__("scope", _Text("owner_files")))
    assert _tables(conn) == []


def test_a_different_permission_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    _mutate(conn, lambda result: result.__setitem__("permission_id", "files.other"))
    assert _dump(conn) == before
    assert _rows(conn) == [LINE]


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    for name in (
        "performed",
        "returns_path",
        "delegable",
        "joins",
        "owner_scope",
        "granted",
        "performs",
        "delegates",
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
    _mutate(conn, lambda result: result.__setitem__("body", "file-secret"))
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()
    created = _with(
        conn,
        lambda result: result.update(
            {
                "performed": False,
                "returns_path": False,
                "delegable": False,
                "joins": False,
                "owner_scope": False,
                "granted": False,
                "performs": False,
                "delegates": False,
                "body": False,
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
    _save(conn)
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE live_plugin_file_action SET readable = 0")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("DELETE FROM live_plugin_file_action")
    assert _rows(conn) == [LINE]
