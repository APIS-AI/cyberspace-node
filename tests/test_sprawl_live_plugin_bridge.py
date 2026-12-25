"""A plugin bridge reading is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_plugin_bridge as bridge  # noqa: E402
import sprawl_live_plugin_bridge as live  # noqa: E402


class _Text(str):
    pass


def _row(*, plugin_id: str = "plugin-lamp") -> tuple[object, ...]:
    return (
        "plugin_bridge",
        plugin_id,
        "subprocess_stdio",
        1,
        1,
        1,
        1,
        1,
        1,
        1,
    )


ROW = _row()
DOOR = _row(plugin_id="plugin-door")
SIGN = _row(plugin_id="plugin-sign")

_COLUMNS = """
    kind, plugin_id, path, isolated, json_envelopes, narrow, host_owns,
    plugin_owns, accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-bridge-")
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


def _fields(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "plugin_id": "plugin-lamp",
        "path": "subprocess_stdio",
        "isolated": True,
        "json_envelopes": True,
        "narrow": True,
        "host_owns": True,
        "plugin_owns": True,
    }
    fields.update(overrides)
    return fields


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_bridge(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_bridge
            ORDER BY plugin_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _save(conn, **overrides)
    except bridge.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    plugin_id: str = "plugin-lamp",
) -> None:
    assert result["kind"] == "plugin_bridge"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["opens"] is False
    assert result["joins"] is False
    assert "accepted" not in result
    assert "plugin_creates_sandbox" not in result
    assert "plugin_gates" not in result
    assert "plugin_routes" not in result
    assert "plugin_executes" not in result
    assert "host_owns_logic" not in result
    assert "host_owns_state" not in result
    assert result["plugin_id"] == plugin_id
    assert type(result["plugin_id"]) is str
    assert result["path"] == "subprocess_stdio"
    assert type(result["path"]) is str
    assert result["isolated"] is True
    assert result["json_envelopes"] is True
    assert result["narrow"] is True
    assert result["host_owns"] is True
    assert result["plugin_owns"] is True
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    rendered = repr(result)
    assert "bridge-secret" not in rendered
    assert "bridge-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "bridge-secret" not in dumped
    assert "bridge-unstored" not in dumped
    assert "stored" not in dumped
    assert "opens" not in dumped
    assert "plugin_creates_sandbox" not in dumped
    assert "plugin_gates" not in dumped
    assert "plugin_routes" not in dumped
    assert "plugin_executes" not in dumped
    assert "host_owns_logic" not in dumped
    assert "host_owns_state" not in dumped
    assert "joins" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "fee INTEGER" not in dumped
    assert ", fee " not in dumped


def _with(
    conn: sqlite3.Connection,
    change,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_plugin_bridge

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_bridge = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_plugin_bridge = original


def _mutate(
    conn: sqlite3.Connection,
    change,
    **overrides: object,
) -> None:
    original = live.check_plugin_bridge

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_bridge = wrapped
    try:
        try:
            _save(conn, **overrides)
        except bridge.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_bridge = original


def test_a_bridge_reading_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(conn)
    _reading(created)
    assert _rows(conn) == [ROW]
    assert _tables(conn) == ["live_plugin_bridge"]
    _stays_off(_dump(conn))


def test_the_same_plugin_id_does_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn, opens=False, joins=False, holds_sol=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_another_plugin_id_is_another_row() -> None:
    conn = _private()
    _save(conn)
    other = live.store_plugin_bridge(conn, **_fields(plugin_id="plugin-door"))
    _reading(other, plugin_id="plugin-door")
    quiet = live.store_plugin_bridge(
        conn,
        plugin_id="plugin-sign",
        path="subprocess_stdio",
        isolated=True,
        json_envelopes=True,
        narrow=True,
        host_owns=True,
        plugin_owns=True,
    )
    _reading(quiet, plugin_id="plugin-sign")
    assert _rows(conn) == [DOOR, ROW, SIGN]


def test_the_check_defaults_still_record_the_row() -> None:
    conn = _private()
    created = live.store_plugin_bridge(
        conn,
        plugin_id="plugin-lamp",
        path="subprocess_stdio",
        isolated=True,
        json_envelopes=True,
        narrow=True,
        host_owns=True,
        plugin_owns=True,
    )
    _reading(created)
    assert created["opens"] is False
    assert "plugin_creates_sandbox" not in created
    assert "host_owns_logic" not in created
    assert _rows(conn) == [ROW]


def test_an_empty_plugin_id_is_checked_before_the_path() -> None:
    conn = _private()
    _refuses(conn, "plugin_id_missing", plugin_id="", path="")
    _refuses(conn, "plugin_id_missing", plugin_id=_Text("plugin-lamp"))


def test_a_path_that_is_not_subprocess_stdio_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "bad_path", path="")
    _refuses(conn, "bad_path", path="socket")
    _refuses(conn, "bad_path", path=_Text("subprocess_stdio"))


def test_a_bridge_that_is_not_the_reference_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "isolated", isolated="yes")
    _refuses(conn, "not_isolated", isolated=False)
    _refuses(conn, "json_envelopes", json_envelopes="yes")
    _refuses(conn, "not_json", json_envelopes=False)
    _refuses(conn, "narrow", narrow="yes")
    _refuses(conn, "not_narrow", narrow=False)
    _refuses(conn, "host_owns", host_owns="yes")
    _refuses(conn, "host_owns", host_owns=False)
    _refuses(conn, "plugin_owns", plugin_owns="yes")
    _refuses(conn, "plugin_owns", plugin_owns=False)


def test_the_shared_codes_are_not_split() -> None:
    conn = _private()
    _refuses(conn, "opens", opens="no")
    _refuses(conn, "does_not_open", opens=True)
    _refuses(conn, "plugin_creates_sandbox", plugin_creates_sandbox="no")
    _refuses(conn, "host_owns", plugin_creates_sandbox=True)
    _refuses(conn, "plugin_gates", plugin_gates="no")
    _refuses(conn, "host_owns", plugin_gates=True)
    _refuses(conn, "plugin_routes", plugin_routes="no")
    _refuses(conn, "host_owns", plugin_routes=True)
    _refuses(conn, "plugin_executes", plugin_executes="no")
    _refuses(conn, "host_owns", plugin_executes=True)
    _refuses(conn, "host_owns_logic", host_owns_logic="no")
    _refuses(conn, "plugin_owns", host_owns_logic=True)
    _refuses(conn, "host_owns_state", host_owns_state="no")
    _refuses(conn, "plugin_owns", host_owns_state=True)
    _refuses(conn, "does_not_join", joins=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_missing_fixed_field_records_the_defaults() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        for name in (
            "kind",
            "readable",
            "stored",
            "accepted",
            "isolated",
            "json_envelopes",
            "narrow",
            "host_owns",
            "plugin_owns",
            "opens",
            "joins",
            "holds_sol",
            "writes_balance",
            "routes_sol",
        ):
            result.pop(name, None)

    created = _with(conn, drop)
    _reading(created)
    assert _rows(conn) == [ROW]


def test_a_missing_path_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("path"))
    assert _tables(conn) == []


def test_a_missing_plugin_id_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("plugin_id"))
    assert _tables(conn) == []


def test_a_returned_path_that_is_not_plain_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("path", ""))
    _mutate(conn, lambda result: result.__setitem__("path", "socket"))
    _mutate(
        conn,
        lambda result: result.__setitem__("path", _Text("subprocess_stdio")),
    )
    assert _tables(conn) == []


def test_a_fixed_bool_that_is_not_the_claim_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("isolated", False))
    _mutate(conn, lambda result: result.__setitem__("isolated", 1))
    _mutate(conn, lambda result: result.__setitem__("json_envelopes", False))
    _mutate(conn, lambda result: result.__setitem__("narrow", False))
    _mutate(conn, lambda result: result.__setitem__("host_owns", False))
    _mutate(conn, lambda result: result.__setitem__("plugin_owns", _Text("yes")))
    assert _tables(conn) == []


def test_a_kind_that_is_not_plugin_bridge_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_topology_view"))
    assert _tables(conn) == []


def test_a_kind_subclass_of_plugin_bridge_is_history_rewrite() -> None:
    conn = _private()
    _mutate(
        conn,
        lambda result: result.__setitem__("kind", _Text("plugin_bridge")),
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
        result["stored"] = _Text("bridge-unstored")

    created = _with(conn, named)
    assert created["stored"] == "bridge-unstored"
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("opens", True))
    _mutate(conn, lambda result: result.__setitem__("fee", _Text("bridge-secret")))
    _mutate(conn, lambda result: result.__setitem__("balance", True))
    _mutate(conn, lambda result: result.__setitem__("plugin_creates_sandbox", True))
    _mutate(conn, lambda result: result.__setitem__("joins", _Text("no")))
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["opens"] = False
        result["plugin_creates_sandbox"] = False
        result["plugin_gates"] = False
        result["plugin_routes"] = False
        result["plugin_executes"] = False
        result["host_owns_logic"] = False
        result["host_owns_state"] = False
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False

    created = _with(conn, marked)
    assert created["opens"] is False
    assert created["fee"] is False
    assert created["plugin_creates_sandbox"] is False
    assert _rows(conn) == [ROW]
    _stays_off(_dump(conn))


def test_a_false_accepted_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    assert _tables(conn) == []


def test_a_planted_different_path_leaves_the_row() -> None:
    conn = _private()
    planted = list(ROW)
    planted[2] = "socket"
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_bridge ({_COLUMNS})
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
        INSERT INTO live_plugin_bridge ({_COLUMNS})
        VALUES ({', '.join('?' for _ in ROW)})
        """,
        ROW,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ROW)
    planted[8] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_bridge ({_COLUMNS})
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
        conn.execute("UPDATE live_plugin_bridge SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_bridge")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
