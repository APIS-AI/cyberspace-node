"""A stream grant is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_stream_grant as live  # noqa: E402
import sprawl_stream_grant as grant  # noqa: E402


class _Text(str):
    pass


class _Whole(int):
    pass


def _row(
    *,
    node_id: str = "node-1",
    owner_id: str = "owner-1",
    plugin_id: str = "plugin-1",
    order: int = 0,
    next_pass: int = 1,
    proposes_speed: int = 0,
    issued_by: str = "node",
    covers_stream: int = 1,
    writes_position: int = 0,
) -> tuple[object, ...]:
    return (
        "stream_grant",
        node_id,
        owner_id,
        plugin_id,
        order,
        next_pass,
        proposes_speed,
        issued_by,
        covers_stream,
        writes_position,
        1,
        1,
    )


GRANT = _row()
REVOKED = _row(next_pass=0)
SPEED = _row(proposes_speed=1)
LATER = _row(order=1)
OTHER_PLUGIN = _row(plugin_id="plugin-2")
OTHER_OWNER = _row(owner_id="owner-2")
OTHER_NODE = _row(node_id="node-2")

_COLUMNS = """
    kind, node_id, owner_id, plugin_id, "order",
    next_pass, proposes_speed, issued_by, covers_stream,
    writes_position, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "owner_id": "owner-1",
        "plugin_id": "plugin-1",
        "order": 0,
        "covers_stream": True,
        "live": True,
        "proposes_speed": False,
        "inside_grant": True,
    }
    fields.update(overrides)
    return live.store_stream_grant(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_stream_grant'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_stream_grant
            ORDER BY node_id, owner_id, plugin_id, "order",
                next_pass, proposes_speed
            """
        )
    ]


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[0])
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
    ]


def _mutate(conn: sqlite3.Connection, edit) -> None:
    original = live.check_stream_grant

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_grant = wrapped
    try:
        with pytest.raises(grant.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_stream_grant = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_stream_grant

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_grant = wrapped
    try:
        return _save(conn)
    finally:
        live.check_stream_grant = original


def test_one_grant_covers_the_stream_and_does_not_issue_it() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "stream_grant"
    assert created["stored"] is False
    assert created["joins"] is False
    assert created["covers_stream"] is True
    assert created["next_pass"] is True
    assert created["proposes_speed"] is False
    assert created["writes_position"] is False
    assert created["issued_by"] == "node"
    assert type(created["issued_by"]) is str
    assert created["order"] == 0
    assert created["owner_id"] == "owner-1"
    assert created["plugin_id"] == "plugin-1"
    assert "live" not in created
    assert "inside_grant" not in created
    again = _save(conn)
    assert again["stored"] is False
    assert again["next_pass"] is True
    assert _rows(conn) == [GRANT]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_stream_grant)")
    ]
    assert names == [
        "kind",
        "node_id",
        "owner_id",
        "plugin_id",
        "order",
        "next_pass",
        "proposes_speed",
        "issued_by",
        "covers_stream",
        "writes_position",
        "accepted",
        "readable",
    ]
    assert "balance" not in names
    assert "fee" not in names
    assert "live" not in names
    assert "inside_grant" not in names


def test_a_revoke_does_not_rewrite_a_live_row() -> None:
    conn = _private()
    living = _save(conn)
    revoked = _save(conn, live=False)
    assert living["next_pass"] is True
    assert revoked["next_pass"] is False
    assert revoked["proposes_speed"] is False
    assert revoked["covers_stream"] is True
    assert revoked["stored"] is False
    again = _save(conn, live=False)
    assert again["stored"] is False
    assert _rows(conn) == [REVOKED, GRANT]


def test_a_speed_proposal_is_another_row() -> None:
    conn = _private()
    quiet = _save(conn)
    proposed = _save(conn, proposes_speed=True)
    assert quiet["proposes_speed"] is False
    assert proposed["proposes_speed"] is True
    assert proposed["next_pass"] is True
    assert proposed["order"] == 0
    assert proposed["stored"] is False
    again = _save(conn, proposes_speed=True)
    assert again["stored"] is False
    assert _rows(conn) == [GRANT, SPEED]


def test_a_different_order_is_another_row() -> None:
    conn = _private()
    first = _save(conn, order=0)
    later = _save(conn, order=1)
    assert first["order"] == 0
    assert type(first["order"]) is int
    assert later["order"] == 1
    assert later["next_pass"] is True
    assert later["stored"] is False
    assert _rows(conn) == [GRANT, LATER]


def test_another_owner_plugin_and_node_are_other_rows() -> None:
    conn = _private()
    first = _save(conn)
    plugin = _save(conn, plugin_id="plugin-2")
    owner = _save(conn, owner_id="owner-2")
    node = _save(conn, node_id="node-2")
    assert first["plugin_id"] == "plugin-1"
    assert plugin["plugin_id"] == "plugin-2"
    assert owner["owner_id"] == "owner-2"
    assert node["node_id"] == "node-2"
    assert node["stored"] is False
    assert _rows(conn) == [GRANT, OTHER_PLUGIN, OTHER_OWNER, OTHER_NODE]


def test_a_string_subclass_issued_by_still_records_as_node() -> None:
    conn = _private()
    created = _save(conn, issued_by=_Text("node"))
    assert created["issued_by"] == "node"
    assert type(created["issued_by"]) is str
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [GRANT]


def test_inside_grant_stays_off_the_row() -> None:
    conn = _private()
    inside = _save(conn, inside_grant=True)
    outside = _save(conn, inside_grant=False)
    assert inside["next_pass"] is True
    assert outside["stored"] is False
    assert outside["proposes_speed"] is False
    assert "inside_grant" not in inside
    assert "inside_grant" not in outside
    assert "live" not in outside
    assert _rows(conn) == [GRANT]


def test_a_non_bool_write_that_the_check_accepts_still_records() -> None:
    conn = _private()
    created = _save(conn, writes_position=1)
    assert created["writes_position"] is False
    assert _rows(conn) == [GRANT]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"node_id": ""}, "id_missing"),
        ({"node_id": None}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"owner_id": ""}, "id_missing"),
        ({"owner_id": None}, "id_missing"),
        ({"owner_id": _Text("owner-1")}, "id_missing"),
        ({"plugin_id": ""}, "id_missing"),
        ({"plugin_id": None}, "id_missing"),
        ({"plugin_id": _Text("plugin-1")}, "id_missing"),
        ({"order": -1}, "bad_order"),
        ({"order": True}, "bad_order"),
        ({"order": False}, "bad_order"),
        ({"order": 1.0}, "bad_order"),
        ({"order": "0"}, "bad_order"),
        ({"order": _Whole(0)}, "bad_order"),
        ({"order": None}, "bad_order"),
        ({"covers_stream": False}, "one_grant"),
        ({"covers_stream": None}, "one_grant"),
        ({"covers_stream": 1}, "one_grant"),
        ({"live": None}, "bad_grant"),
        ({"live": 1}, "bad_grant"),
        ({"live": "yes"}, "bad_grant"),
        ({"proposes_speed": 1}, "bad_grant"),
        ({"proposes_speed": None}, "bad_grant"),
        ({"proposes_speed": "yes"}, "bad_grant"),
        ({"inside_grant": 1}, "bad_grant"),
        ({"inside_grant": None}, "bad_grant"),
        ({"inside_grant": "yes"}, "bad_grant"),
        ({"proposes_speed": True, "live": False}, "revoked"),
        ({"proposes_speed": True, "inside_grant": False}, "grant_required"),
        ({"issued_by": "registry"}, "not_node"),
        ({"issued_by": ""}, "not_node"),
        ({"issued_by": None}, "not_node"),
        ({"issued_by": _Text("registry")}, "not_node"),
        ({"issued_by": 1}, "not_node"),
        ({"joins": True}, "does_not_join"),
        ({"writes_position": True}, "does_not_write"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
    )
    for overrides, code in refusals:
        with pytest.raises(grant.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(grant.ObservationError) as bad_store:
        live.store_stream_grant(
            None,
            node_id="node-1",
            owner_id="owner-1",
            plugin_id="grant-secret",
            order="nope",
            covers_stream=False,
            live=True,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert _rows(conn) == [GRANT]


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [GRANT]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [GRANT]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [GRANT]


def test_a_missing_covers_stream_still_records_as_true() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["covers_stream"]

    created = _with(conn, drop)
    assert "covers_stream" not in created
    assert _rows(conn) == [GRANT]


def test_a_missing_writes_position_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["writes_position"]

    created = _with(conn, drop)
    assert "writes_position" not in created
    assert _rows(conn) == [GRANT]


def test_a_missing_issued_by_still_records_as_node() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["issued_by"]

    created = _with(conn, drop)
    assert "issued_by" not in created
    assert _rows(conn) == [GRANT]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "stream_sight"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("stream_grant")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_id_is_history_rewrite() -> None:
    conn = _private()
    for field in ("node_id", "owner_id", "plugin_id"):

        def missing(result: dict[str, object], name: str = field) -> None:
            del result[name]

        _mutate(conn, missing)

        def empty(result: dict[str, object], name: str = field) -> None:
            result[name] = ""

        _mutate(conn, empty)

        def subclass(result: dict[str, object], name: str = field) -> None:
            result[name] = _Text("kept")

        _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_order_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["order"]

    _mutate(conn, missing)

    def flagged(result: dict[str, object]) -> None:
        result["order"] = True

    _mutate(conn, flagged)

    def floated(result: dict[str, object]) -> None:
        result["order"] = 0.0

    _mutate(conn, floated)

    def negative(result: dict[str, object]) -> None:
        result["order"] = -1

    _mutate(conn, negative)

    def named(result: dict[str, object]) -> None:
        result["order"] = "0"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["order"] = _Whole(0)

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_next_pass_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["next_pass"]

    _mutate(conn, missing)

    def counted(result: dict[str, object]) -> None:
        result["next_pass"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_proposes_speed_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["proposes_speed"]

    _mutate(conn, missing)

    def counted(result: dict[str, object]) -> None:
        result["proposes_speed"] = 0

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_bad_issued_by_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["issued_by"] = "registry"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["issued_by"] = _Text("node")

    _mutate(conn, subclass)

    def counted(result: dict[str, object]) -> None:
        result["issued_by"] = 1

    _mutate(conn, counted)

    def empty(result: dict[str, object]) -> None:
        result["issued_by"] = ""

    _mutate(conn, empty)
    assert _tables(conn) == []


def test_a_false_covers_stream_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["covers_stream"] = False

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["covers_stream"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_true_writes_position_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["writes_position"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["writes_position"] = 0

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_planted_live_flag_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["live"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["inside_grant"] = False

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_null_live_flag_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["live"] = None
        result["inside_grant"] = None

    created = _with(conn, named)
    assert created["live"] is None
    assert created["inside_grant"] is None
    assert _rows(conn) == [GRANT]
    dumped = repr(_rows(conn))
    assert "live" not in dumped
    assert "inside_grant" not in dumped


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("grant-unstored")

    created = _with(conn, named)
    assert created["stored"] == "grant-unstored"
    assert _tables(conn) == []


def test_a_true_stored_bit_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["closed"] = False

    created = _with(conn, named)
    assert created["closed"] is False
    assert _rows(conn) == [GRANT]
    assert "closed" not in repr(_rows(conn))


def test_a_true_stores_flag_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stores"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_false_stores_flag_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stores"] = False

    created = _with(conn, named)
    assert created["stores"] is False
    assert _rows(conn) == [GRANT]
    assert "stores" not in repr(_rows(conn))


def test_a_different_issued_by_for_the_same_six_is_history_rewrite() -> None:
    conn = _private()
    planted = list(GRANT)
    planted[7] = "registry"
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_stream_grant ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    before = "\n".join(conn.iterdump())
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_covers_stream_for_the_same_six_is_history_rewrite() -> None:
    conn = _private()
    planted = list(GRANT)
    planted[8] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_stream_grant ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    before = "\n".join(conn.iterdump())
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_writes_position_for_the_same_six_is_history_rewrite() -> None:
    conn = _private()
    planted = list(GRANT)
    planted[9] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_stream_grant ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    before = "\n".join(conn.iterdump())
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())

    def named(result: dict[str, object]) -> None:
        result["readable"] = False

    _mutate(conn, named)
    assert "\n".join(conn.iterdump()) == before


def test_the_same_six_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["stored"] is False
    assert again["next_pass"] is True
    assert again["covers_stream"] is True
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_stream_grant SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_stream_grant")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
