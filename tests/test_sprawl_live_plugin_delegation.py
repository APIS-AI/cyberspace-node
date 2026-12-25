"""A plugin delegation is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_delegation as live  # noqa: E402
import sprawl_plugin_delegation as delegation  # noqa: E402


class _Text(str):
    pass


_ACTIONS = (
    "global.message.list",
    "global.message.send",
    "room.allow_join",
    "room.deny_join",
    "user.datastream.list",
    "user.datastream.request",
    "user.datastream.revoke",
)


def _row(
    op: str = "plugin.call",
    grantee: str = "caller",
    grantor: str = "bouncer",
    action_id: str = "room.allow_join",
) -> tuple[object, ...]:
    return (
        "plugin_delegation",
        op,
        grantee,
        grantor,
        action_id,
        "owner",
        0,
        1,
        1,
    )


LINE = _row()
HOST = _row("host.delegate")
DISPATCH = _row("plugin.dispatch")
DENY = _row(action_id="room.deny_join")
SPACED = _row(grantee="door lamp")

_COLUMNS = """
    kind, op, grantee_plugin_id, grantor_plugin_id, action_id,
    provenance, gains_permission, accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-delegation-")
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
        "op": "plugin.call",
        "grantee_plugin_id": "caller",
        "grantor_plugin_id": "bouncer",
        "action_id": "room.allow_join",
    }
    fields.update(overrides)
    return fields


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_delegation(conn, **_named(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_delegation
            ORDER BY op, grantee_plugin_id, grantor_plugin_id, action_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _save(conn, **overrides)
    except delegation.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    op: str = "plugin.call",
    grantee: str = "caller",
    grantor: str = "bouncer",
    action_id: str = "room.allow_join",
) -> None:
    assert result["kind"] == "plugin_delegation"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert result["recorded"] is False
    assert result["ran"] is False
    assert result["joins"] is False
    assert result["gains_permission"] is False
    assert result["op"] == op
    assert type(result["op"]) is str
    assert result["grantee_plugin_id"] == grantee
    assert type(result["grantee_plugin_id"]) is str
    assert result["grantor_plugin_id"] == grantor
    assert type(result["grantor_plugin_id"]) is str
    assert result["action_id"] == action_id
    assert type(result["action_id"]) is str
    assert result["provenance"] == "owner"
    assert type(result["provenance"]) is str
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "delegation-secret" not in repr(result)


def _stays_off(dumped: str) -> None:
    assert "delegation-secret" not in dumped
    assert "recorded" not in dumped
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
    assert "node_id" not in dumped
    assert "user_id" not in dumped


def _with(
    conn: sqlite3.Connection,
    change,
    save=_save,
) -> dict[str, object]:
    original = live.check_plugin_delegation

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_delegation = wrapped
    try:
        return save(conn)
    finally:
        live.check_plugin_delegation = original


def _mutate(conn: sqlite3.Connection, change, save=_save) -> None:
    original = live.check_plugin_delegation

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_delegation = wrapped
    try:
        try:
            save(conn)
        except delegation.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_delegation = original


def test_a_delegation_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(conn)
    _reading(created)
    assert _rows(conn) == [LINE]
    assert _tables(conn) == ["live_plugin_delegation"]
    _stays_off(_dump(conn))


def test_the_same_call_does_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(
        conn,
        grantee_plugin_id="  caller  ",
        grantor_plugin_id="bouncer",
        owner_named=True,
        provenance="owner",
        gains_permission=False,
        grants=False,
        widens=False,
        runs=False,
        records=False,
        joins=False,
    )
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [LINE]


def test_the_check_strips_a_plugin_id() -> None:
    conn = _private()
    created = _save(
        conn,
        grantee_plugin_id="  caller  ",
        grantor_plugin_id="\tbouncer\n",
    )
    _reading(created)
    assert _rows(conn) == [LINE]
    assert "  caller  " not in _dump(conn)


def test_another_op_is_another_row() -> None:
    conn = _private()
    _save(conn)
    host = _save(conn, op="host.delegate")
    _reading(host, op="host.delegate")
    dispatch = _save(conn, op="plugin.dispatch")
    _reading(dispatch, op="plugin.dispatch")
    assert _rows(conn) == [HOST, LINE, DISPATCH]


def test_another_action_is_another_row() -> None:
    conn = _private()
    _save(conn)
    seen = [
        LINE,
    ]
    for action_id in _ACTIONS:
        if action_id == "room.allow_join":
            continue
        created = _save(conn, action_id=action_id)
        _reading(created, action_id=action_id)
        seen.append(_row(action_id=action_id))
    assert _rows(conn) == sorted(
        seen,
        key=lambda row: (row[1], row[2], row[3], row[4]),
    )


def test_another_plugin_is_another_row() -> None:
    conn = _private()
    _save(conn)
    created = _save(
        conn,
        grantee_plugin_id="door lamp",
        grantor_plugin_id="bouncer",
    )
    _reading(created, grantee="door lamp")
    other = _save(
        conn,
        grantee_plugin_id="mina",
        grantor_plugin_id="kip",
        action_id="global.message.send",
    )
    _reading(
        other,
        grantee="mina",
        grantor="kip",
        action_id="global.message.send",
    )
    assert _rows(conn) == [
        LINE,
        SPACED,
        _row(
            grantee="mina",
            grantor="kip",
            action_id="global.message.send",
        ),
    ]


def test_a_bad_op_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "bad_op", op=1, provenance="plugin")
    _refuses(conn, "bad_op", op="", grantee_plugin_id="")
    _refuses(conn, "bad_op", op="plugin.call ")
    _refuses(conn, "bad_op", op=_Text("plugin.call"))
    _refuses(conn, "bad_op", op=_Text("plugin.delegate"))
    _refuses(conn, "bad_op", op="status.set")
    _refuses(conn, "cannot_grant", op="plugin.delegate", provenance="plugin")
    _refuses(conn, "cannot_grant", op="delegation.grant")
    _refuses(conn, "cannot_grant", op="host.grant_delegation")


def test_a_bad_provenance_writes_nothing() -> None:
    conn = _private()
    _refuses(
        conn,
        "delegation_provenance_required",
        provenance="plugin",
        grantee_plugin_id="",
    )
    _refuses(conn, "delegation_provenance_required", provenance="")
    _refuses(conn, "delegation_provenance_required", provenance=" owner")
    _refuses(conn, "delegation_provenance_required", provenance=_Text("owner"))
    _refuses(conn, "delegation_provenance_required", provenance=1)


def test_a_bad_plugin_writes_nothing() -> None:
    conn = _private()
    _refuses(
        conn,
        "delegation_denied",
        grantee_plugin_id=1,
        action_id="network.fetch",
    )
    _refuses(conn, "delegation_denied", grantee_plugin_id="")
    _refuses(conn, "delegation_denied", grantee_plugin_id="   ")
    _refuses(conn, "delegation_denied", grantor_plugin_id="")
    _refuses(conn, "delegation_denied", grantor_plugin_id="   ")
    _refuses(
        conn,
        "delegation_denied",
        grantee_plugin_id="bouncer",
        grantor_plugin_id=" bouncer ",
    )
    _refuses(
        conn,
        "delegation_denied",
        grantee_plugin_id=_Text("caller"),
        grantor_plugin_id="delegation-secret",
    )
    _refuses(conn, "delegation_denied", grantor_plugin_id=_Text("bouncer"))
    assert "delegation-secret" not in _dump(conn)


def test_an_action_that_is_not_delegable_writes_nothing() -> None:
    conn = _private()
    _refuses(
        conn,
        "unsupported_action",
        action_id="network.fetch",
        owner_named=False,
    )
    _refuses(conn, "unsupported_action", action_id="files.read")
    _refuses(conn, "unsupported_action", action_id="files.write")
    _refuses(conn, "unsupported_action", action_id="files.list")
    _refuses(conn, "unsupported_action", action_id="artifacts.list")
    _refuses(conn, "unsupported_action", action_id="sound.publish")
    _refuses(conn, "unsupported_action", action_id="status.set")
    _refuses(conn, "unsupported_action", action_id="")
    _refuses(conn, "unsupported_action", action_id=" room.allow_join")
    _refuses(conn, "unsupported_action", action_id=_Text("room.allow_join"))
    _refuses(conn, "unsupported_action", action_id=1)


def test_the_quiet_flags_follow_the_check() -> None:
    conn = _private()
    _refuses(conn, "owner_named", owner_named="yes", gains_permission=True)
    _refuses(conn, "delegation_denied", owner_named=False, gains_permission=True)
    _refuses(conn, "gains_permission", gains_permission="yes", grants=True)
    _refuses(conn, "gains_permission", gains_permission=True, grants=True)
    _refuses(conn, "grants", grants="yes", widens=True)
    _refuses(conn, "cannot_grant", grants=True, widens=True)
    _refuses(conn, "widens", widens="yes", runs=True)
    _refuses(conn, "cannot_widen", widens=True, runs=True)
    _refuses(conn, "runs", runs="yes", records=True)
    _refuses(conn, "does_not_run", runs=True, records=True)
    _refuses(conn, "records", records="yes", joins=True)
    _refuses(conn, "does_not_record", records=True, joins=True)
    _refuses(conn, "joins", joins="yes", holds_sol=True)
    _refuses(conn, "does_not_join", joins=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol="yes")
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_positional_arguments_are_refused() -> None:
    conn = _private()
    try:
        live.store_plugin_delegation(
            conn,
            "plugin.call",
            "caller",
            "bouncer",
            "room.allow_join",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_node_id_is_not_this_store() -> None:
    conn = _private()
    try:
        live.store_plugin_delegation(
            conn,
            op="plugin.call",
            grantee_plugin_id="caller",
            grantor_plugin_id="bouncer",
            action_id="room.allow_join",
            node_id="delegation-secret",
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
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_action_shape"))
    _mutate(
        conn,
        lambda result: result.__setitem__("kind", _Text("plugin_delegation")),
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


def test_a_missing_op_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("op"))
    _mutate(conn, lambda result: result.__setitem__("op", ""))
    _mutate(conn, lambda result: result.__setitem__("op", "plugin.delegate"))
    _mutate(conn, lambda result: result.__setitem__("op", _Text("plugin.call")))
    _mutate(conn, lambda result: result.__setitem__("op", 1))
    assert _tables(conn) == []


def test_a_bad_plugin_id_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("grantee_plugin_id"))
    _mutate(conn, lambda result: result.__setitem__("grantee_plugin_id", ""))
    _mutate(conn, lambda result: result.__setitem__("grantee_plugin_id", " caller"))
    _mutate(
        conn,
        lambda result: result.__setitem__("grantee_plugin_id", _Text("caller")),
    )
    _mutate(conn, lambda result: result.pop("grantor_plugin_id"))
    _mutate(conn, lambda result: result.__setitem__("grantor_plugin_id", "bouncer "))
    _mutate(
        conn,
        lambda result: result.__setitem__("grantor_plugin_id", "caller"),
    )
    assert _tables(conn) == []


def test_a_missing_action_id_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("action_id"))
    _mutate(conn, lambda result: result.__setitem__("action_id", ""))
    _mutate(conn, lambda result: result.__setitem__("action_id", "network.fetch"))
    _mutate(
        conn,
        lambda result: result.__setitem__("action_id", _Text("room.allow_join")),
    )
    assert _tables(conn) == []


def test_a_missing_provenance_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("provenance"))
    assert "provenance" not in created
    assert _rows(conn) == [LINE]


def test_a_bad_provenance_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("provenance", "plugin"))
    _mutate(conn, lambda result: result.__setitem__("provenance", ""))
    _mutate(conn, lambda result: result.__setitem__("provenance", _Text("owner")))
    assert _tables(conn) == []


def test_a_missing_gains_bit_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("gains_permission"))
    assert "gains_permission" not in created
    assert _rows(conn) == [LINE]


def test_a_true_gains_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("gains_permission", True))
    _mutate(conn, lambda result: result.__setitem__("gains_permission", "yes"))
    _mutate(conn, lambda result: result.__setitem__("gains_permission", 0))
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_writes_nothing() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("holds_sol", True))
    _mutate(conn, lambda result: result.__setitem__("holds_sol", _Text("no")))
    _mutate(conn, lambda result: result.__setitem__("writes_balance", True))
    _mutate(conn, lambda result: result.__setitem__("routes_sol", True))
    _mutate(conn, lambda result: result.__setitem__("recorded", True))
    _mutate(conn, lambda result: result.__setitem__("ran", True))
    _mutate(conn, lambda result: result.__setitem__("joins", True))
    _mutate(conn, lambda result: result.__setitem__("joins", _Text("no")))
    _mutate(conn, lambda result: result.__setitem__("balance", True))
    _mutate(conn, lambda result: result.__setitem__("internal_economy", True))
    _mutate(conn, lambda result: result.__setitem__("plugin_object_semantics", True))
    _mutate(conn, lambda result: result.__setitem__("fee", _Text("delegation-secret")))
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["recorded"] = False
        result["ran"] = False
        result["joins"] = False
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False

    created = _with(conn, marked)
    assert created["recorded"] is False
    assert created["ran"] is False
    assert created["joins"] is False
    assert _rows(conn) == [LINE]
    _stays_off(_dump(conn))


def test_a_missing_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("holds_sol")
        result.pop("writes_balance")
        result.pop("routes_sol")
        result.pop("stored")
        result.pop("recorded")
        result.pop("ran")
        result.pop("joins")

    created = _with(conn, dropped)
    assert "holds_sol" not in created
    assert "stored" not in created
    assert "recorded" not in created
    assert "ran" not in created
    assert "joins" not in created
    assert _rows(conn) == [LINE]


def test_a_different_provenance_leaves_the_row() -> None:
    conn = _private()
    planted = list(LINE)
    planted[5] = "plugin"
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_delegation ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_gains_bit_leaves_the_row() -> None:
    conn = _private()
    planted = list(LINE)
    planted[6] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_delegation ({_COLUMNS})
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
    _save(conn, op="host.delegate")
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_delegation SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_delegation")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [HOST, LINE]
    _stays_off(_dump(conn))


def test_ensure_schema_creates_no_other_table() -> None:
    conn = _private()
    live.ensure_schema(conn)
    live.ensure_schema(conn)
    assert _tables(conn) == ["live_plugin_delegation"]
    assert _rows(conn) == []
