"""A plugin host error is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_host_error as live  # noqa: E402
import sprawl_plugin_host_error as host_error  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    code: str = "invalid_request",
    scope: str | None = None,
    wider: int = 1,
    light_client: int = 0,
) -> tuple[object, ...]:
    scope_key = "" if scope is None else scope
    return (
        "plugin_host_error",
        code,
        scope,
        scope_key,
        wider,
        light_client,
        1,
        0,
        0,
        1,
        1,
    )


INVALID = _row()
CAPABILITY = _row(code="capability_unavailable")
ACTION = _row(code="unsupported_action", wider=0, light_client=1)
DENIED = _row(code="permission_denied", scope="session", wider=1, light_client=1)
SCHEMA = _row(code="schema_rejected", scope="session", wider=0, light_client=1)
FILES = _row(
    code="schema_rejected",
    scope="owner_files",
    wider=0,
    light_client=1,
)
ACCESS = _row(code="access_denied", scope="owner_files", wider=0, light_client=1)
QUIET = _row(code="plugin_disabled", wider=0, light_client=1)

_WIDER = (
    "action_not_supported",
    "capability_unavailable",
    "invalid_request",
    "plugin_unavailable",
    "sandbox_unavailable",
    "subscription_not_allowed",
    "surface_not_found",
)
_DISPATCH = (
    "delegation_denied",
    "plugin_disabled",
    "plugin_id_mismatch",
    "unsupported_action",
    "unsupported_op",
    "unsupported_signal",
)
_SCOPED = {
    "owner_files": (
        "access_denied",
        "file_scope_denied",
        "path_rejected",
        "request_rejected",
        "root_not_granted",
        "schema_rejected",
    ),
    "owner_network": (
        "credential_rejected",
        "network_scope_denied",
        "request_rejected",
        "schema_rejected",
        "url_rejected",
    ),
    "session": (
        "identity_mismatch",
        "request_rejected",
        "schema_rejected",
        "scope_mismatch",
    ),
}

_COLUMNS = """
    kind, code, scope, scope_key, wider, light_client, explicit, silent,
    returns, accepted, readable
"""


def _catalog() -> list[tuple[object, ...]]:
    rows = [_row(code=code) for code in _WIDER]
    rows.extend(
        _row(code=code, wider=0, light_client=1) for code in _DISPATCH
    )
    for scope, codes in _SCOPED.items():
        rows.extend(
            _row(code=code, scope=scope, wider=0, light_client=1)
            for code in codes
        )
    for scope in ("owner_files", "owner_network", "session"):
        rows.append(
            _row(
                code="permission_denied",
                scope=scope,
                wider=1,
                light_client=1,
            )
        )
    return sorted(rows, key=lambda row: (row[1], row[3]))


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-host-error-")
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
        "code": "invalid_request",
    }
    fields.update(overrides)
    return fields


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_host_error(conn, **_named(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_host_error
            ORDER BY code, scope_key
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, expected: str, **overrides: object) -> None:
    try:
        _save(conn, **overrides)
    except host_error.ObservationError as exc:
        assert exc.code == expected
    else:
        raise AssertionError(expected)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    code: str = "invalid_request",
    scope: object = None,
    wider: bool = True,
    light_client: bool = False,
) -> None:
    assert result["kind"] == "plugin_host_error"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert "emitted" not in result
    assert "joins" not in result
    assert result["explicit"] is True
    assert result["silent"] is False
    assert result["returns"] is False
    assert result["wider"] is wider
    assert result["light_client"] is light_client
    assert result["code"] == code
    assert type(result["code"]) is str
    assert result["scope"] == scope
    if scope is None:
        assert result["scope"] is None
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "error-secret" not in repr(result)


def _stays_off(dumped: str) -> None:
    assert "error-secret" not in dumped
    assert "emitted" not in dumped
    assert "joins" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "stored" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "balance" not in dumped
    assert "fee INTEGER" not in dumped
    assert ", fee " not in dumped
    assert "solana" not in dumped


def _with(
    conn: sqlite3.Connection,
    change,
    save=_save,
) -> dict[str, object]:
    original = live.check_plugin_host_error

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_host_error = wrapped
    try:
        return save(conn)
    finally:
        live.check_plugin_host_error = original


def _mutate(conn: sqlite3.Connection, change, save=_save) -> None:
    original = live.check_plugin_host_error

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_host_error = wrapped
    try:
        try:
            save(conn)
        except host_error.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_host_error = original


def test_an_error_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(conn)
    _reading(created)
    assert created["scope"] is None
    assert _rows(conn) == [INVALID]
    assert _tables(conn) == ["live_plugin_host_error"]
    _stays_off(_dump(conn))


def test_the_same_pair_does_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn, silent=False, returns=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_null_scope_is_one_row() -> None:
    conn = _private()
    _save(conn, code="capability_unavailable")
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn, code="capability_unavailable", scope=None)
    _reading(again, code="capability_unavailable")
    assert again["scope"] is None
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [CAPABILITY]


def test_another_code_is_another_row() -> None:
    conn = _private()
    _save(conn)
    other = _save(conn, code="capability_unavailable")
    _reading(other, code="capability_unavailable")
    assert _rows(conn) == [CAPABILITY, INVALID]


def test_another_scope_is_another_row() -> None:
    conn = _private()
    session = _save(conn, code="schema_rejected", scope="session")
    files = _save(conn, code="schema_rejected", scope="owner_files")
    _reading(
        session,
        code="schema_rejected",
        scope="session",
        wider=False,
        light_client=True,
    )
    _reading(
        files,
        code="schema_rejected",
        scope="owner_files",
        wider=False,
        light_client=True,
    )
    assert _rows(conn) == [FILES, SCHEMA]


def test_each_code_records_the_check() -> None:
    conn = _private()
    for code in _WIDER:
        seen = _save(conn, code=code)
        _reading(seen, code=code, wider=True, light_client=False)
        assert seen["scope"] is None
    for code in _DISPATCH:
        seen = _save(conn, code=code)
        _reading(seen, code=code, wider=False, light_client=True)
        assert seen["scope"] is None
    for scope, codes in _SCOPED.items():
        for code in codes:
            seen = _save(conn, code=code, scope=scope)
            _reading(
                seen,
                code=code,
                scope=scope,
                wider=False,
                light_client=True,
            )
    for scope in ("session", "owner_network", "owner_files"):
        seen = _save(conn, code="permission_denied", scope=scope)
        _reading(
            seen,
            code="permission_denied",
            scope=scope,
            wider=True,
            light_client=True,
        )
    assert _rows(conn) == _catalog()
    assert len(_rows(conn)) == 31


def test_permission_denied_keeps_a_scope_subclass() -> None:
    conn = _private()
    named = _Text("session")
    created = _save(conn, code="permission_denied", scope=named)
    assert created["scope"] == "session"
    assert type(created["scope"]) is _Text
    assert created["wider"] is True
    assert created["light_client"] is True
    assert _rows(conn) == [DENIED]
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn, code="permission_denied", scope="session")
    assert again["scope"] == "session"
    assert type(again["scope"]) is str
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_scoped_code_refuses_a_scope_subclass() -> None:
    _refuses(
        _private(),
        "bad_scope",
        code="schema_rejected",
        scope=_Text("session"),
    )


def test_the_defaults_record_a_wider_code() -> None:
    conn = _private()
    created = live.store_plugin_host_error(conn, code="sandbox_unavailable")
    _reading(created, code="sandbox_unavailable")
    assert _rows(conn) == [_row(code="sandbox_unavailable")]


def test_a_quiet_dispatch_code_records_the_defaults() -> None:
    conn = _private()
    created = live.store_plugin_host_error(conn, code="plugin_disabled")
    _reading(created, code="plugin_disabled", wider=False, light_client=True)
    assert _rows(conn) == [QUIET]


def test_a_bad_code_writes_nothing() -> None:
    _refuses(_private(), "bad_code", code="")
    _refuses(_private(), "bad_code", code="   ")
    _refuses(_private(), "bad_code", code="nope")
    _refuses(_private(), "bad_code", code=1)
    _refuses(_private(), "bad_code", code=None)
    _refuses(_private(), "bad_code", code=_Text("invalid_request"))
    _refuses(_private(), "bad_code", code="", silent=True)
    _refuses(_private(), "bad_code", code="   ", silent="yes")
    _refuses(_private(), "bad_code", code="invalid_request ")


def test_a_wider_code_with_a_scope_writes_nothing() -> None:
    _refuses(
        _private(),
        "not_the_client",
        code="invalid_request",
        scope="session",
        silent=True,
    )
    _refuses(
        _private(),
        "not_the_client",
        code="invalid_request",
        scope="error-secret",
        silent="yes",
    )
    _refuses(
        _private(),
        "not_the_client",
        code="capability_unavailable",
        scope="",
    )


def test_a_bad_scope_writes_nothing() -> None:
    _refuses(_private(), "bad_scope", code="permission_denied", scope=None)
    _refuses(_private(), "bad_scope", code="permission_denied", scope="nope")
    _refuses(
        _private(),
        "bad_scope",
        code="permission_denied",
        scope=_Text("nope"),
    )
    _refuses(
        _private(),
        "bad_scope",
        code="unsupported_action",
        scope="session",
    )
    _refuses(
        _private(),
        "bad_scope",
        code="unsupported_action",
        scope=_Text("session"),
    )
    _refuses(_private(), "bad_scope", code="schema_rejected", scope=None)
    _refuses(_private(), "bad_scope", code="schema_rejected", scope=1)
    _refuses(
        _private(),
        "bad_scope",
        code="identity_mismatch",
        scope="owner_network",
    )
    _refuses(
        _private(),
        "bad_scope",
        code="file_scope_denied",
        scope="session",
    )


def test_the_quiet_flags_are_checked_in_order() -> None:
    _refuses(_private(), "silent", silent="yes", returns=True)
    _refuses(_private(), "explicit_denial", silent=True, returns=True)
    _refuses(_private(), "returns", returns="yes", holds_sol=True)
    _refuses(_private(), "does_not_return", returns=True, holds_sol=True)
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


def test_code_has_no_default() -> None:
    conn = _private()
    try:
        live.store_plugin_host_error(conn)
    except TypeError:
        pass
    else:
        raise AssertionError("code")
    assert _tables(conn) == []


def test_positional_arguments_are_refused() -> None:
    conn = _private()
    try:
        live.store_plugin_host_error(conn, "invalid_request")
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_termination_field_is_not_this_store() -> None:
    conn = _private()
    try:
        live.store_plugin_host_error(
            conn,
            code="invalid_request",
            reason="permission_removed",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("reason")
    assert _tables(conn) == []


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("accepted", None))
    _reading(created)
    assert "accepted" not in created
    assert _rows(conn) == [INVALID]


def test_a_false_accepted_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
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
    assert _rows(conn) == [INVALID]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_host_event"))
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("plugin_host_error")))
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("other")))
    assert _tables(conn) == []


def test_a_missing_readable_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("readable"))
    assert "readable" not in created
    assert _rows(conn) == [INVALID]


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", False))
    _mutate(conn, lambda result: result.__setitem__("readable", "yes"))
    assert _tables(conn) == []


def test_a_missing_code_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("code"))
    _mutate(conn, lambda result: result.__setitem__("code", ""))
    _mutate(conn, lambda result: result.__setitem__("code", _Text("invalid_request")))
    _mutate(conn, lambda result: result.__setitem__("code", 1))
    assert _tables(conn) == []


def test_a_missing_scope_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("scope"))
    _mutate(conn, lambda result: result.__setitem__("scope", 1))
    _mutate(conn, lambda result: result.__setitem__("scope", b"session"))
    assert _tables(conn) == []


def test_a_missing_wider_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("wider"))
    _mutate(conn, lambda result: result.__setitem__("wider", "yes"))
    _mutate(conn, lambda result: result.__setitem__("wider", _Text("no")))
    assert _tables(conn) == []


def test_a_missing_light_client_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("light_client"))
    _mutate(conn, lambda result: result.__setitem__("light_client", 1))
    assert _tables(conn) == []


def test_a_missing_explicit_bit_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("explicit"))
    assert "explicit" not in created
    assert _rows(conn) == [INVALID]


def test_a_false_explicit_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("explicit", False))
    _mutate(conn, lambda result: result.__setitem__("explicit", "yes"))
    assert _tables(conn) == []


def test_a_missing_silent_bit_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("silent"))
    assert "silent" not in created
    assert _rows(conn) == [INVALID]


def test_a_true_silent_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("silent", True))
    _mutate(conn, lambda result: result.__setitem__("silent", "yes"))
    assert _tables(conn) == []


def test_a_missing_returns_bit_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("returns"))
    assert "returns" not in created
    assert _rows(conn) == [INVALID]


def test_a_true_returns_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("returns", True))
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_writes_nothing() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("holds_sol", True))
    _mutate(conn, lambda result: result.__setitem__("holds_sol", _Text("no")))
    _mutate(conn, lambda result: result.__setitem__("writes_balance", True))
    _mutate(conn, lambda result: result.__setitem__("routes_sol", True))
    _mutate(conn, lambda result: result.__setitem__("balance", True))
    _mutate(conn, lambda result: result.__setitem__("internal_economy", True))
    _mutate(conn, lambda result: result.__setitem__("plugin_object_semantics", True))
    _mutate(conn, lambda result: result.__setitem__("fee", _Text("error-secret")))
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False

    created = _with(conn, marked)
    assert created["fee"] is False
    assert created["kind"] == "plugin_host_error"
    assert _rows(conn) == [INVALID]
    _stays_off(_dump(conn))


def test_a_missing_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("holds_sol")
        result.pop("writes_balance")
        result.pop("routes_sol")
        result.pop("stored")

    created = _with(conn, dropped)
    assert "holds_sol" not in created
    assert "stored" not in created
    assert _rows(conn) == [INVALID]


def test_a_different_wider_bit_leaves_the_row() -> None:
    conn = _private()
    planted = list(INVALID)
    planted[4] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_host_error ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_light_client_bit_leaves_the_row() -> None:
    conn = _private()
    planted = list(ACTION)
    planted[5] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_host_error ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None, save=lambda db: _save(db, code="unsupported_action"))
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_explicit_bit_leaves_the_row() -> None:
    conn = _private()
    planted = list(INVALID)
    planted[6] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_host_error ({_COLUMNS})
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
        INSERT INTO live_plugin_host_error ({_COLUMNS})
        VALUES ({', '.join('?' for _ in INVALID)})
        """,
        INVALID,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn, silent=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    _save(conn, code="access_denied", scope="owner_files")
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_host_error SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_host_error")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ACCESS, INVALID]
    _stays_off(_dump(conn))


def test_ensure_schema_creates_no_other_table() -> None:
    conn = _private()
    live.ensure_schema(conn)
    live.ensure_schema(conn)
    assert _tables(conn) == ["live_plugin_host_error"]
    assert _rows(conn) == []
