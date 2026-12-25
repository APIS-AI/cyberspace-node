"""A plugin topology view is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_plugin_topology_view as topology  # noqa: E402
import sprawl_live_plugin_topology_view as live  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    plugin_id: str = "plugin-lamp",
    field: str = "room_geometry",
) -> tuple[object, ...]:
    return (
        "plugin_topology_view",
        plugin_id,
        field,
        1,
        1,
        0,
        0,
        1,
        1,
    )


ROW = _row()
DOOR = _row(plugin_id="plugin-door", field="portal_fee")
SIGN = _row(plugin_id="plugin-sign", field="portal_visibility")

_COLUMNS = """
    kind, plugin_id, field, through_host, permission_checked, authority,
    collects_fee, accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-topology-view-")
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
        "field": "room_geometry",
        "through_host": True,
        "permission_checked": True,
    }
    fields.update(overrides)
    return fields


def _door(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "plugin_id": "plugin-door",
        "field": "portal_fee",
        "through_host": True,
        "permission_checked": True,
    }
    fields.update(overrides)
    return fields


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_topology_view(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_topology_view
            ORDER BY plugin_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _save(conn, **overrides)
    except topology.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    plugin_id: str = "plugin-lamp",
    field: str = "room_geometry",
) -> None:
    assert result["kind"] == "plugin_topology_view"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert "bypass" not in result
    assert result["plugin_id"] == plugin_id
    assert type(result["plugin_id"]) is str
    assert result["field"] == field
    assert type(result["field"]) is str
    assert result["through_host"] is True
    assert result["permission_checked"] is True
    assert result["authority"] is False
    assert result["collects_fee"] is False
    assert result["reads"] is False
    assert result["joins"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    rendered = repr(result)
    assert "topology-secret" not in rendered
    assert "topology-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "topology-secret" not in dumped
    assert "topology-unstored" not in dumped
    assert "stored" not in dumped
    assert "bypass" not in dumped
    assert "reads" not in dumped
    assert "joins" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "fee INTEGER" not in dumped.replace("collects_fee INTEGER", "")
    assert ", fee " not in dumped


def _with(
    conn: sqlite3.Connection,
    change,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_plugin_topology_view

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_topology_view = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_plugin_topology_view = original


def _mutate(
    conn: sqlite3.Connection,
    change,
    **overrides: object,
) -> None:
    original = live.check_plugin_topology_view

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_topology_view = wrapped
    try:
        try:
            _save(conn, **overrides)
        except topology.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_topology_view = original


def test_a_topology_view_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(conn)
    _reading(created)
    assert _rows(conn) == [ROW]
    assert _tables(conn) == ["live_plugin_topology_view"]
    _stays_off(_dump(conn))


def test_the_same_plugin_id_does_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn, reads=False, joins=False, holds_sol=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_another_plugin_id_is_another_row() -> None:
    conn = _private()
    _save(conn)
    other = live.store_plugin_topology_view(conn, **_door())
    _reading(other, plugin_id="plugin-door", field="portal_fee")
    quiet = live.store_plugin_topology_view(
        conn,
        plugin_id="plugin-sign",
        field="portal_visibility",
        through_host=True,
        permission_checked=True,
    )
    _reading(quiet, plugin_id="plugin-sign", field="portal_visibility")
    assert _rows(conn) == [DOOR, ROW, SIGN]


def test_the_check_defaults_still_record_the_row() -> None:
    conn = _private()
    created = live.store_plugin_topology_view(
        conn,
        plugin_id="plugin-lamp",
        field="room_geometry",
        through_host=True,
        permission_checked=True,
    )
    _reading(created)
    assert created["authority"] is False
    assert created["collects_fee"] is False
    assert created["reads"] is False
    assert "bypass" not in created
    assert _rows(conn) == [ROW]


def test_an_empty_plugin_id_is_checked_before_the_field() -> None:
    conn = _private()
    _refuses(conn, "plugin_id_missing", plugin_id="", field="")
    _refuses(conn, "plugin_id_missing", plugin_id=_Text("plugin-lamp"))


def test_a_field_outside_the_nine_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "bad_field", field="")
    _refuses(conn, "bad_field", field="portal")
    _refuses(conn, "bad_field", field=_Text("room_geometry"))


def test_a_view_that_is_not_a_host_surface_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "through_host", through_host="yes")
    _refuses(conn, "not_a_host_surface", through_host=False)
    _refuses(conn, "permission_checked", permission_checked="yes")
    _refuses(conn, "permission_unchecked", permission_checked=False)


def test_authority_or_a_collected_fee_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "bypass", bypass="no")
    _refuses(conn, "permission_bypass", bypass=True)
    _refuses(conn, "authority", authority="no")
    _refuses(conn, "no_authority", authority=True)
    _refuses(conn, "collects_fee", collects_fee="no")
    _refuses(conn, "does_not_collect", collects_fee=True)
    _refuses(conn, "reads", reads="no")
    _refuses(conn, "does_not_read", reads=True)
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
            "through_host",
            "permission_checked",
            "authority",
            "collects_fee",
            "reads",
            "joins",
            "holds_sol",
            "writes_balance",
            "routes_sol",
        ):
            result.pop(name, None)

    created = _with(conn, drop)
    _reading(created)
    assert _rows(conn) == [ROW]


def test_a_missing_field_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("field"))
    assert _tables(conn) == []


def test_a_missing_plugin_id_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("plugin_id"))
    assert _tables(conn) == []


def test_a_returned_field_that_is_not_plain_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("field", ""))
    _mutate(conn, lambda result: result.__setitem__("field", "portal"))
    _mutate(
        conn,
        lambda result: result.__setitem__("field", _Text("room_geometry")),
    )
    assert _tables(conn) == []


def test_a_fixed_bool_that_is_not_the_claim_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("through_host", False))
    _mutate(conn, lambda result: result.__setitem__("through_host", 1))
    _mutate(conn, lambda result: result.__setitem__("permission_checked", False))
    _mutate(conn, lambda result: result.__setitem__("authority", True))
    _mutate(conn, lambda result: result.__setitem__("collects_fee", _Text("no")))
    assert _tables(conn) == []


def test_a_kind_that_is_not_plugin_topology_view_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_practical"))
    assert _tables(conn) == []


def test_a_kind_subclass_of_plugin_topology_view_is_history_rewrite() -> None:
    conn = _private()
    _mutate(
        conn,
        lambda result: result.__setitem__("kind", _Text("plugin_topology_view")),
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
        result["stored"] = _Text("topology-unstored")

    created = _with(conn, named)
    assert created["stored"] == "topology-unstored"
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("reads", True))
    _mutate(conn, lambda result: result.__setitem__("fee", _Text("topology-secret")))
    _mutate(conn, lambda result: result.__setitem__("balance", True))
    _mutate(conn, lambda result: result.__setitem__("bypass", True))
    _mutate(conn, lambda result: result.__setitem__("joins", _Text("no")))
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["bypass"] = False
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False

    created = _with(conn, marked)
    assert created["bypass"] is False
    assert created["fee"] is False
    assert _rows(conn) == [ROW]
    _stays_off(_dump(conn))


def test_a_false_accepted_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    assert _tables(conn) == []


def test_a_planted_different_field_leaves_the_row() -> None:
    conn = _private()
    planted = list(ROW)
    planted[2] = "portal_fee"
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_topology_view ({_COLUMNS})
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
        INSERT INTO live_plugin_topology_view ({_COLUMNS})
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
    planted[7] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_topology_view ({_COLUMNS})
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
        conn.execute("UPDATE live_plugin_topology_view SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_topology_view")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
