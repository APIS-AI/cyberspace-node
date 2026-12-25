"""A plugin network fetch is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_network_fetch as live  # noqa: E402
import sprawl_plugin_network_fetch as fetch  # noqa: E402


class _Text(str):
    pass


class _Headers(dict):
    pass


def _row(
    method: str = "GET",
    url: str = "https://example.com/a",
    credential: str = "",
    header_count: int = 0,
    body_bytes: int = 0,
) -> tuple[object, ...]:
    return (
        "plugin_network_fetch",
        method,
        url,
        credential,
        header_count,
        body_bytes,
        "network.fetch",
        "network.external",
        "owner_network",
        1,
        1,
    )


LINE = _row()
POST = _row("POST", "https://example.com", body_bytes=2)
SPACED_METHOD = _row(" GET ")
SPACED_CREDENTIAL = _row(credential=" cred-1 ")
COUNTED = _row(credential="cred-1", header_count=1, body_bytes=2)
WIDE = _row(header_count=32)

_COLUMNS = """
    kind, method, url, credential_id, header_count, body_bytes,
    action_id, permission_id, scope, accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-network-fetch-")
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
    fields: dict[str, object] = {"url": "https://example.com/a"}
    fields.update(overrides)
    return fields


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_network_fetch(conn, **_named(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_network_fetch
            ORDER BY method, url, credential_id, header_count, body_bytes
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _save(conn, **overrides)
    except fetch.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    method: str = "GET",
    url: str = "https://example.com/a",
    credential: str = "",
    header_count: int = 0,
    body_bytes: int = 0,
) -> None:
    assert result["kind"] == "plugin_network_fetch"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert result["dialed"] is False
    assert result["parsed"] is False
    assert result["delegable"] is False
    assert result["joins"] is False
    assert result["receives_secret"] is False
    assert result["action_id"] == "network.fetch"
    assert result["permission_id"] == "network.external"
    assert result["scope"] == "owner_network"
    assert result["method"] == method
    assert type(result["method"]) is str
    assert result["url"] == url
    assert type(result["url"]) is str
    assert result["credential_id"] == credential
    assert type(result["credential_id"]) is str
    assert result["header_count"] == header_count
    assert type(result["header_count"]) is int
    assert result["body_bytes"] == body_bytes
    assert type(result["body_bytes"]) is int
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "headers" not in result
    assert "body" not in result
    assert "fetch-secret" not in repr(result)


def _stays_off(dumped: str) -> None:
    assert "fetch-secret" not in dumped
    assert "dialed" not in dumped
    assert "parsed" not in dumped
    assert "delegable" not in dumped
    assert "joins" not in dumped
    assert "receives_secret" not in dumped
    assert "owner_scope" not in dumped
    assert "dials" not in dumped
    assert "delegates" not in dumped
    assert "headers" not in dumped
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
    original = live.check_plugin_network_fetch

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_network_fetch = wrapped
    try:
        return save(conn)
    finally:
        live.check_plugin_network_fetch = original


def _mutate(conn: sqlite3.Connection, change, save=_save) -> None:
    original = live.check_plugin_network_fetch

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_network_fetch = wrapped
    try:
        try:
            save(conn)
        except fetch.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_network_fetch = original


def test_a_fetch_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(
        conn,
        url="  https://example.com/a  ",
        headers={"accept": "fetch-secret"},
        body="hi",
        credential_id="cred-1",
    )
    _reading(created, credential="cred-1", header_count=1, body_bytes=2)
    assert _rows(conn) == [COUNTED]
    assert _tables(conn) == ["live_plugin_network_fetch"]
    _stays_off(_dump(conn))


def test_the_same_fetch_does_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(
        conn,
        method="",
        body="",
        credential_id=None,
        headers=None,
        url="  https://example.com/a  ",
        owner_scope=True,
        receives_secret=False,
        dials=False,
        delegates=False,
        joins=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _reading(again)
    empty_subclass = _save(conn, method=_Text(""), body=_Text(""))
    _reading(empty_subclass)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [LINE]


def test_another_method_url_or_size_is_another_row() -> None:
    conn = _private()
    _save(conn)
    posted = _save(conn, url="https://example.com", method="POST", body=b"\x00\x01")
    _reading(posted, method="POST", url="https://example.com", body_bytes=2)
    again = _save(
        conn,
        url="https://example.com",
        method="POST",
        body=bytearray(b"\x00\x01"),
    )
    _reading(again, method="POST", url="https://example.com", body_bytes=2)
    spaced = _save(conn, method=" GET ")
    _reading(spaced, method=" GET ")
    credential = _save(conn, credential_id=" cred-1 ")
    _reading(credential, credential=" cred-1 ")
    wide = _save(conn, headers={str(index): "a" for index in range(32)})
    _reading(wide, header_count=32)
    assert _rows(conn) == [SPACED_METHOD, LINE, WIDE, SPACED_CREDENTIAL, POST]
    _stays_off(_dump(conn))


def test_a_utf8_body_counts_bytes() -> None:
    conn = _private()
    created = _save(conn, body="\u00e9")
    _reading(created, body_bytes=2)
    assert _rows(conn) == [_row(body_bytes=2)]


def test_the_largest_body_is_stored() -> None:
    conn = _private()
    created = _save(conn, body="x" * (1024 * 1024))
    _reading(created, body_bytes=1024 * 1024)
    assert _rows(conn) == [_row(body_bytes=1024 * 1024)]


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "url_rejected", url=1, method=1)
    _refuses(conn, "url_rejected", url="")
    _refuses(conn, "url_rejected", url="   ")
    _refuses(conn, "url_rejected", url=_Text("https://example.com/a"))
    _refuses(conn, "method_rejected", method=1, credential_id=1)
    _refuses(conn, "method_rejected", method=_Text("POST"))
    _refuses(
        conn,
        "credential_rejected",
        method="",
        credential_id=1,
        headers={1: "fetch-secret"},
    )
    _refuses(conn, "credential_rejected", credential_id=_Text(""))
    _refuses(conn, "credential_rejected", credential_id=_Text("cred-1"))
    _refuses(conn, "request_rejected", headers={1: "fetch-secret"})
    _refuses(conn, "request_rejected", headers=_Headers())
    _refuses(conn, "request_rejected", headers={"n": 1})
    _refuses(conn, "request_rejected", headers={"n": _Text("a")})
    _refuses(conn, "request_rejected", headers={_Text("n"): "a"})
    _refuses(conn, "request_rejected", headers={str(i): "a" for i in range(33)})
    _refuses(conn, "request_rejected", body=1, owner_scope=False)
    _refuses(conn, "request_rejected", body=_Text("hi"))
    _refuses(conn, "request_rejected", body=memoryview(b"hi"))
    _refuses(
        conn,
        "request_too_large",
        body="x" * (1024 * 1024 + 1),
        owner_scope=False,
    )
    _refuses(conn, "owner_scope", owner_scope="yes", receives_secret=True)
    _refuses(conn, "network_scope_denied", owner_scope=False, dials=True)
    _refuses(conn, "receives_secret", receives_secret="yes", dials=True)
    _refuses(conn, "receives_secret", receives_secret=True, dials=True)
    _refuses(conn, "dials", dials="yes", delegates=True)
    _refuses(conn, "does_not_dial", dials=True, delegates=True)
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
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_signal_delivery"))
    _mutate(
        conn,
        lambda result: result.__setitem__("kind", _Text("plugin_network_fetch")),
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
    _mutate(conn, lambda result: result.pop("method"))
    _mutate(conn, lambda result: result.__setitem__("method", ""))
    _mutate(conn, lambda result: result.__setitem__("method", _Text("GET")))
    _mutate(conn, lambda result: result.pop("url"))
    _mutate(conn, lambda result: result.__setitem__("url", ""))
    _mutate(conn, lambda result: result.__setitem__("url", " https://example.com/a "))
    _mutate(conn, lambda result: result.__setitem__("url", _Text("https://example.com/a")))
    _mutate(conn, lambda result: result.pop("credential_id"))
    _mutate(conn, lambda result: result.__setitem__("credential_id", _Text("")))
    _mutate(conn, lambda result: result.pop("header_count"))
    _mutate(conn, lambda result: result.__setitem__("header_count", True))
    _mutate(conn, lambda result: result.__setitem__("header_count", -1))
    _mutate(conn, lambda result: result.__setitem__("header_count", 33))
    _mutate(conn, lambda result: result.__setitem__("header_count", "1"))
    _mutate(conn, lambda result: result.pop("body_bytes"))
    _mutate(conn, lambda result: result.__setitem__("body_bytes", True))
    _mutate(conn, lambda result: result.__setitem__("body_bytes", 1024 * 1024 + 1))
    assert _tables(conn) == []


def test_a_missing_label_still_records_the_row() -> None:
    conn = _private()
    created = _with(
        conn,
        lambda result: (
            result.pop("action_id"),
            result.pop("permission_id"),
            result.pop("scope"),
        ),
    )
    assert "action_id" not in created
    assert "permission_id" not in created
    assert "scope" not in created
    assert _rows(conn) == [LINE]


def test_a_wrong_label_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("action_id", "network.send"))
    _mutate(conn, lambda result: result.__setitem__("action_id", _Text("network.fetch")))
    _mutate(conn, lambda result: result.__setitem__("permission_id", ""))
    _mutate(
        conn,
        lambda result: result.__setitem__("permission_id", _Text("network.external")),
    )
    _mutate(conn, lambda result: result.__setitem__("scope", "owner_files"))
    _mutate(conn, lambda result: result.__setitem__("scope", _Text("owner_network")))
    assert _tables(conn) == []


def test_a_different_action_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    _mutate(conn, lambda result: result.__setitem__("action_id", "network.send"))
    assert _dump(conn) == before
    assert _rows(conn) == [LINE]


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    for name in (
        "dialed",
        "parsed",
        "delegable",
        "joins",
        "receives_secret",
        "owner_scope",
        "dials",
        "delegates",
        "headers",
        "body",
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
    _mutate(conn, lambda result: result.__setitem__("headers", {"n": "fetch-secret"}))
    _mutate(conn, lambda result: result.__setitem__("body", "fetch-secret"))
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()
    created = _with(
        conn,
        lambda result: result.update(
            {
                "dialed": False,
                "parsed": False,
                "delegable": False,
                "joins": False,
                "receives_secret": False,
                "owner_scope": False,
                "dials": False,
                "delegates": False,
                "headers": False,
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
        conn.execute("UPDATE live_plugin_network_fetch SET readable = 0")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("DELETE FROM live_plugin_network_fetch")
    assert _rows(conn) == [LINE]
