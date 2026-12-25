"""A plugin transport reading is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_plugin_transport as transport  # noqa: E402
import sprawl_live_plugin_transport as live  # noqa: E402


class _Text(str):
    pass


def _row(*, plugin_id: str = "plugin-lamp") -> tuple[object, ...]:
    return (
        "plugin_transport",
        plugin_id,
        "client_node",
        1,
        1,
        0,
        0,
        0,
        0,
        1,
        1,
    )


ROW = _row()
DOOR = _row(plugin_id="plugin-door")
SIGN = _row(plugin_id="plugin-sign")

_COLUMNS = """
    kind, plugin_id, path, ordinary, default_path, plugin_specific,
    selects_relay, dedicated_relay, later_layer, accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-transport-")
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
        "path": "client_node",
        "ordinary": True,
        "default_path": True,
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_transport(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_transport
            ORDER BY plugin_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except transport.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    plugin_id: str = "plugin-lamp",
) -> None:
    assert result["kind"] == "plugin_transport"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert result["plugin_id"] == plugin_id
    assert type(result["plugin_id"]) is str
    assert result["path"] == "client_node"
    assert type(result["path"]) is str
    assert result["ordinary"] is True
    assert result["default_path"] is True
    assert result["plugin_specific"] is False
    assert result["selects_relay"] is False
    assert result["dedicated_relay"] is False
    assert result["later_layer"] is False
    assert result["opens"] is False
    assert result["joins"] is False
    assert result["installs"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    rendered = repr(result)
    assert "transport-secret" not in rendered
    assert "transport-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "transport-secret" not in dumped
    assert "transport-unstored" not in dumped
    assert "stored" not in dumped
    assert "opens" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "joins" not in dumped
    assert "installs" not in dumped
    assert "balance" not in dumped
    assert "fee" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped


def _with(
    conn: sqlite3.Connection,
    change,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_plugin_transport

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_transport = wrapped
    try:
        return _store(conn, **overrides)
    finally:
        live.check_plugin_transport = original


def _mutate(
    conn: sqlite3.Connection,
    change,
    **overrides: object,
) -> None:
    original = live.check_plugin_transport

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_transport = wrapped
    try:
        try:
            _store(conn, **overrides)
        except transport.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_transport = original


def test_a_transport_reading_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _store(conn)
    _reading(created)
    assert _rows(conn) == [ROW]
    assert _tables(conn) == ["live_plugin_transport"]
    _stays_off(_dump(conn))


def test_the_same_plugin_id_does_not_write_again() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, opens=False, joins=False, holds_sol=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_another_plugin_id_is_another_row() -> None:
    conn = _private()
    _store(conn)
    other = _store(conn, plugin_id="plugin-door")
    _reading(other, plugin_id="plugin-door")
    quiet = _store(conn, plugin_id="plugin-sign")
    _reading(quiet, plugin_id="plugin-sign")
    assert _rows(conn) == [DOOR, ROW, SIGN]


def test_the_check_defaults_still_record_the_row() -> None:
    conn = _private()
    created = live.store_plugin_transport(
        conn,
        plugin_id="plugin-lamp",
        path="client_node",
        ordinary=True,
        default_path=True,
    )
    _reading(created)
    assert created["plugin_specific"] is False
    assert created["selects_relay"] is False
    assert created["dedicated_relay"] is False
    assert created["later_layer"] is False
    assert created["opens"] is False
    assert _rows(conn) == [ROW]


def test_an_empty_plugin_id_is_checked_before_the_path() -> None:
    conn = _private()
    _refuses(conn, "plugin_id_missing", plugin_id="", path="plugin_specific")
    _refuses(conn, "plugin_id_missing", plugin_id=_Text("plugin-lamp"))


def test_a_bad_path_is_checked_before_the_bools() -> None:
    conn = _private()
    _refuses(conn, "bad_path", path="", ordinary=False)
    _refuses(conn, "bad_path", path=_Text("client_node"))
    _refuses(conn, "bad_path", path="private")
    _refuses(conn, "plugin_specific", path="plugin_specific")
    _refuses(conn, "selects_relay", path="relay_selection")
    _refuses(conn, "dedicated_relay", path="dedicated_relay")


def test_a_required_bool_that_is_false_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "ordinary", ordinary="yes")
    _refuses(conn, "not_ordinary", ordinary=False)
    _refuses(conn, "default_path", default_path="yes")
    _refuses(conn, "not_the_default", default_path=False)


def test_a_special_path_or_an_open_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "plugin_specific", plugin_specific=True)
    _refuses(conn, "plugin_specific", plugin_specific="no")
    _refuses(conn, "selects_relay", selects_relay=True)
    _refuses(conn, "dedicated_relay", dedicated_relay=True)
    _refuses(conn, "later_layer", later_layer=True)
    _refuses(conn, "opens", opens="no")
    _refuses(conn, "does_not_open", opens=True)
    _refuses(conn, "does_not_join", joins=True)
    _refuses(conn, "does_not_install", installs=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_missing_fixed_field_records_the_defaults() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        for field in (
            "kind",
            "readable",
            "stored",
            "ordinary",
            "default_path",
            "plugin_specific",
            "selects_relay",
            "dedicated_relay",
            "later_layer",
            "accepted",
            "opens",
            "joins",
            "installs",
            "holds_sol",
            "writes_balance",
            "routes_sol",
        ):
            result.pop(field, None)

    created = _with(conn, drop)
    _reading(created)
    assert _rows(conn) == [ROW]


def test_a_missing_path_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("path")

    _mutate(conn, drop)
    assert _tables(conn) == []


def test_a_missing_plugin_id_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("plugin_id")

    _mutate(conn, drop)
    assert _tables(conn) == []


def test_a_returned_path_that_is_not_plain_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("path", ""))
    _mutate(conn, lambda result: result.__setitem__("path", _Text("client_node")))
    _mutate(conn, lambda result: result.__setitem__("path", "plugin_specific"))
    _mutate(conn, lambda result: result.__setitem__("path", "relay_selection"))
    _mutate(conn, lambda result: result.__setitem__("path", "dedicated_relay"))
    _mutate(conn, lambda result: result.__setitem__("path", "private"))
    assert _tables(conn) == []


def test_a_false_required_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("ordinary", False))
    _mutate(conn, lambda result: result.__setitem__("default_path", 1))
    _mutate(conn, lambda result: result.__setitem__("ordinary", _Text("1")))
    assert _tables(conn) == []


def test_a_true_closed_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("plugin_specific", True))
    _mutate(conn, lambda result: result.__setitem__("selects_relay", True))
    _mutate(conn, lambda result: result.__setitem__("dedicated_relay", True))
    _mutate(conn, lambda result: result.__setitem__("later_layer", "no"))
    assert _tables(conn) == []


def test_a_kind_that_is_not_plugin_transport_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_reference"))
    assert _tables(conn) == []


def test_a_kind_subclass_of_plugin_transport_is_history_rewrite() -> None:
    conn = _private()
    _mutate(
        conn,
        lambda result: result.__setitem__("kind", _Text("plugin_transport")),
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
        result["stored"] = _Text("transport-unstored")

    created = _with(conn, named)
    assert created["stored"] == "transport-unstored"
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("opens", True))
    _mutate(conn, lambda result: result.__setitem__("fee", _Text("transport-secret")))
    _mutate(conn, lambda result: result.__setitem__("balance", True))
    _mutate(conn, lambda result: result.__setitem__("joins", _Text("no")))
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False

    created = _with(conn, marked)
    assert created["balance"] is False
    assert created["fee"] is False
    assert _rows(conn) == [ROW]
    _stays_off(_dump(conn))


def test_a_false_accepted_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    assert _tables(conn) == []


def test_a_planted_different_path_leaves_the_row() -> None:
    conn = _private()
    planted = list(ROW)
    planted[2] = "plugin_specific"
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_transport ({_COLUMNS})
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
        INSERT INTO live_plugin_transport ({_COLUMNS})
        VALUES ({', '.join('?' for _ in ROW)})
        """,
        ROW,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ROW)
    planted[9] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_transport ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_path_for_the_same_plugin_leaves_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)

    def renamed(result: dict[str, object]) -> None:
        result["path"] = "relay_selection"

    _mutate(conn, renamed)
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_transport SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_transport")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
