"""A skeleton portal crossing is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_skeleton_portal as live  # noqa: E402
import sprawl_skeleton_portal as portal  # noqa: E402


class _Text(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "crossing",
    "portal_id",
    "accepted",
    "readable",
]

TEXT_FIELDS = (
    "portal_id",
    "portal_pair_id",
    "source_room_id",
    "destination_ref",
    "source_anchor",
    "destination_anchor",
    "shape_type",
    "shape_payload",
    "activation_state",
    "access_mode",
    "status",
    "crossing",
)

PAIR = (
    "skeleton_portal",
    "portal",
    "portal-1",
    1,
    1,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-skeleton-portal-")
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
        "portal_id": "portal-1",
        "portal_pair_id": "pair-1",
        "source_room_id": "room-a",
        "destination_ref": "room-b",
        "source_anchor": "east",
        "destination_anchor": "west",
        "shape_type": "door",
        "shape_payload": "matched",
        "activation_state": "active",
        "access_mode": "open",
        "status": "placed",
        "boundary_passable": True,
        "both_ends_placed": True,
        "destination_open": True,
        "crossing": "portal",
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_skeleton_portal(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, crossing, portal_id, accepted, readable
            FROM live_skeleton_portal
            ORDER BY crossing, portal_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except portal.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(
    result: dict[str, object],
    crossing: str = "portal",
    portal_id: str = "portal-1",
) -> None:
    assert result == {
        "accepted": True,
        "crossing": crossing,
        "portal_id": portal_id,
    }
    assert type(result["crossing"]) is str
    assert type(result["portal_id"]) is str
    assert type(result["accepted"]) is bool
    assert result["accepted"] is True
    assert "kind" not in result
    assert "portal_pair_id" not in result
    assert "source_room_id" not in result
    assert "destination_ref" not in result
    assert "source_anchor" not in result
    assert "destination_anchor" not in result
    assert "shape_type" not in result
    assert "shape_payload" not in result
    assert "activation_state" not in result
    assert "access_mode" not in result
    assert "status" not in result
    assert "boundary_passable" not in result
    assert "both_ends_placed" not in result
    assert "destination_open" not in result
    assert "readable" not in result
    assert "stored" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "internal_economy" not in result
    assert "plugin_object_semantics" not in result
    assert "fee" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "portal-secret" not in rendered
    assert "portal-unstored" not in rendered
    assert "portal-subclass-print" not in rendered
    assert "pair-1" not in rendered
    assert "room-a" not in rendered
    assert "door" not in rendered


def _stays_off(dumped: str) -> None:
    assert "portal-secret" not in dumped
    assert "portal-unstored" not in dumped
    assert "portal-subclass-print" not in dumped
    assert "pair-1" not in dumped
    assert "room-a" not in dumped
    assert "room-b" not in dumped
    assert "east" not in dumped
    assert "west" not in dumped
    assert "door" not in dumped
    assert "matched" not in dumped
    assert "field_missing" not in dumped
    assert "field_unknown" not in dumped
    assert "adjacency_not_traversal" not in dumped
    assert "boundary_denied" not in dumped
    assert "pair_incomplete" not in dumped
    assert "portal_inactive" not in dumped
    assert "portal_access_denied" not in dumped
    assert "destination_blocked" not in dumped
    assert "crossing_unknown" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "portal_pair_id" not in dumped
    assert "source_room_id" not in dumped
    assert "destination_ref" not in dumped
    assert "source_anchor" not in dumped
    assert "destination_anchor" not in dumped
    assert "shape_type" not in dumped
    assert "shape_payload" not in dumped
    assert "activation_state" not in dumped
    assert "access_mode" not in dumped
    assert "boundary_passable" not in dumped
    assert "both_ends_placed" not in dumped
    assert "destination_open" not in dumped
    assert "fee" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    for field in TEXT_FIELDS:
        _refuses(conn, "field_missing", **{field: ""})
        _refuses(conn, "field_missing", **{field: _Text("")})
        _refuses(conn, "field_missing", **{field: None})
        _refuses(conn, "field_missing", **{field: 0})
        _refuses(conn, "field_missing", **{field: True})
        _refuses(conn, "field_missing", **{field: b"portal"})
    _refuses(conn, "field_missing", portal_id=_Text("portal-1"))
    _refuses(conn, "field_missing", crossing=_Text("portal"))
    _refuses(conn, "field_missing", shape_type=_Text("door"))
    _refuses(conn, "field_missing", shape_payload=_Text("portal-subclass-print"))
    _refuses(conn, "field_unknown", activation_state=" ")
    _refuses(conn, "field_unknown", activation_state="ACTIVE")
    _refuses(conn, "field_unknown", activation_state="active ")
    _refuses(conn, "field_unknown", access_mode=" ")
    _refuses(conn, "field_unknown", access_mode="OPEN")
    _refuses(conn, "field_unknown", status=" ")
    _refuses(conn, "field_unknown", status="PLACED")
    _refuses(conn, "field_unknown", crossing="adjacent", activation_state="no")
    _refuses(conn, "adjacency_not_traversal", crossing="adjacent")
    _refuses(conn, "crossing_unknown", crossing=" ")
    _refuses(conn, "crossing_unknown", crossing="PORTAL")
    _refuses(conn, "crossing_unknown", crossing="teleport")
    _refuses(conn, "crossing_unknown", crossing="passable_boundary ")
    _refuses(conn, "crossing_unknown", crossing="portal-secret")
    for boundary in (False, 0, 1, None, "true", _Text("portal-subclass-print")):
        _refuses(
            conn,
            "boundary_denied",
            crossing="passable_boundary",
            boundary_passable=boundary,
        )
    _refuses(conn, "pair_incomplete", both_ends_placed=False)
    _refuses(
        conn,
        "pair_incomplete",
        both_ends_placed=False,
        activation_state="inactive",
    )
    _refuses(conn, "pair_incomplete", status="incomplete")
    _refuses(
        conn,
        "pair_incomplete",
        status="incomplete",
        activation_state="inactive",
    )
    _refuses(conn, "pair_incomplete", both_ends_placed=1)
    _refuses(conn, "portal_inactive", activation_state="inactive")
    _refuses(conn, "portal_access_denied", access_mode="denied")
    for destination in (False, 0, 1, None):
        _refuses(conn, "destination_blocked", destination_open=destination)


def test_a_crossing_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(
        conn,
        shape_payload="portal-secret",
        destination_ref="portal-unstored",
        boundary_passable=_Text("portal-subclass-print"),
    )
    _claim(created)
    assert _tables(conn) == ["live_skeleton_portal"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_skeleton_portal)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "signature" not in lowered
        assert "key" not in lowered
        assert "balance" not in lowered
        assert "solana" not in lowered
        assert "session" not in lowered
        assert "sale" not in lowered
        assert "pending" not in lowered
        assert "sol" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        portal_pair_id="pair-2",
        shape_type="arch",
        source_room_id="room-c",
    )
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_each_crossing_and_portal_is_another_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    other = _store(conn, portal_id="portal-2", shape_payload="portal-secret")
    _claim(other, portal_id="portal-2")
    spaces = _store(conn, portal_id=" ", destination_ref="portal-unstored")
    _claim(spaces, portal_id=" ")
    boundary = _store(
        conn,
        crossing="passable_boundary",
        activation_state="inactive",
        access_mode="denied",
        status="incomplete",
        both_ends_placed=False,
        destination_open=False,
        shape_payload="portal-secret",
    )
    _claim(boundary, crossing="passable_boundary")
    loose = _store(
        conn,
        crossing="passable_boundary",
        boundary_passable=True,
        both_ends_placed=_Text("portal-subclass-print"),
        destination_open=0,
    )
    _claim(loose, crossing="passable_boundary")
    same_portal = _store(
        conn,
        boundary_passable=False,
        shape_payload="portal-unstored",
    )
    _claim(same_portal)
    assert _rows(conn) == [
        ("skeleton_portal", "passable_boundary", "portal-1", 1, 1),
        ("skeleton_portal", "portal", " ", 1, 1),
        ("skeleton_portal", "portal", "portal-1", 1, 1),
        ("skeleton_portal", "portal", "portal-2", 1, 1),
    ]
    _stays_off(_dump(conn))


def test_a_string_subclass_text_field_is_field_missing() -> None:
    conn = _private()
    _refuses(conn, "field_missing", portal_id=_Text("portal-1"))
    _refuses(conn, "field_missing", crossing=_Text("portal"))
    _refuses(conn, "field_missing", crossing=_Text("passable_boundary"))
    _refuses(conn, "field_missing", portal_pair_id=_Text("pair-1"))
    assert _tables(conn) == []


def test_a_subclass_bit_the_check_does_not_read_still_records() -> None:
    conn = _private()
    created = _store(
        conn,
        boundary_passable=_Text("portal-secret"),
    )
    _claim(created)
    boundary = _store(
        conn,
        crossing="passable_boundary",
        both_ends_placed=_Text("portal-unstored"),
        destination_open=_Text("portal-subclass-print"),
    )
    _claim(boundary, crossing="passable_boundary")
    assert _rows(conn) == [
        ("skeleton_portal", "passable_boundary", "portal-1", 1, 1),
        PAIR,
    ]
    _stays_off(_dump(conn))


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []


def test_a_refusal_after_a_row_leaves_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    before = _dump(conn)
    changes = conn.total_changes
    _refuse_all(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_skeleton_portal
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_skeleton_portal = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_portal = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_skeleton_portal_writes_nothing() -> None:
    original = live.check_skeleton_portal
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "skeleton_goal"
        return result

    live.check_skeleton_portal = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_portal = original
    assert created["kind"] == "skeleton_goal"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(conn) == [PAIR]


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_skeleton_portal
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_skeleton_portal = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_portal = original
    assert "stored" not in created
    _claim(created)
    assert _rows(conn) == [PAIR]


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_skeleton_portal
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_skeleton_portal = noisy
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_portal = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_still_records_the_row() -> None:
    original = live.check_skeleton_portal
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("readable", None)
        return result

    live.check_skeleton_portal = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_portal = original
    assert "readable" not in created
    _claim(created)
    assert _rows(conn) == [PAIR]


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_skeleton_portal
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_skeleton_portal = noisy
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_portal = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_skeleton_portal

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_skeleton_portal = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_skeleton_portal = original
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    conn = _private()

    def unreadable(result: dict[str, object]) -> None:
        result["readable"] = False

    _swap(conn, unreadable)


def test_a_stored_result_is_history_rewrite() -> None:
    conn = _private()

    def stored(result: dict[str, object]) -> None:
        result["stored"] = True

    _swap(conn, stored)


def test_a_kind_that_is_a_string_subclass_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["kind"] = _KindName("skeleton_portal")

    _swap(conn, marked)


def test_a_kind_subclass_that_is_not_the_portal_writes_nothing() -> None:
    original = live.check_skeleton_portal
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("skeleton_goal")
        return result

    live.check_skeleton_portal = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_portal = original
    assert created["kind"] == "skeleton_goal"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_crossing_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("crossing")

    _swap(conn, missing)


def test_an_empty_crossing_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["crossing"] = ""

    _swap(conn, empty)


def test_a_crossing_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["crossing"] = 1

    _swap(conn, noisy)


def test_a_returned_crossing_subclass_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["crossing"] = _Text("portal")

    _swap(conn, marked)


def test_a_crossing_outside_the_set_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["crossing"] = "adjacent"

    _swap(conn, other)


def test_a_missing_portal_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("portal_id")

    _swap(conn, missing)


def test_an_empty_portal_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["portal_id"] = ""

    _swap(conn, empty)


def test_a_portal_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["portal_id"] = None

    _swap(conn, noisy)


def test_a_returned_portal_subclass_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["portal_id"] = _Text("portal-1")

    _swap(conn, marked)


def test_a_missing_accepted_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("accepted")

    _swap(conn, missing)


def test_a_false_accepted_bit_is_history_rewrite() -> None:
    conn = _private()

    def denied(result: dict[str, object]) -> None:
        result["accepted"] = False

    _swap(conn, denied)


def test_an_accepted_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["accepted"] = 1

    _swap(conn, noisy)


def test_a_named_closed_flag_on_the_result_is_history_rewrite() -> None:
    names = (
        "portal_pair_id",
        "source_room_id",
        "destination_ref",
        "source_anchor",
        "destination_anchor",
        "shape_type",
        "shape_payload",
        "activation_state",
        "access_mode",
        "status",
        "boundary_passable",
        "both_ends_placed",
        "destination_open",
        "balance",
        "holds_sol",
        "writes_balance",
        "routes_sol",
        "internal_economy",
        "plugin_object_semantics",
        "fee",
    )
    for name in names:
        conn = _private()

        def named(result: dict[str, object], flag: str = name) -> None:
            result[flag] = True

        _swap(conn, named)


def test_a_shape_string_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["shape_payload"] = "portal-secret"

    _swap(conn, marked)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["holds_sol"] = 0

    _swap(conn, noisy)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_skeleton_portal
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["portal_pair_id"] = False
        result["source_room_id"] = False
        result["destination_ref"] = False
        result["source_anchor"] = False
        result["destination_anchor"] = False
        result["shape_type"] = False
        result["shape_payload"] = False
        result["activation_state"] = False
        result["access_mode"] = False
        result["status"] = False
        result["boundary_passable"] = False
        result["both_ends_placed"] = False
        result["destination_open"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        result["fee"] = False
        return result

    live.check_skeleton_portal = marked
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_portal = original
    assert created["shape_payload"] is False
    assert created["holds_sol"] is False
    assert created["fee"] is False
    assert created["crossing"] == "portal"
    assert created["portal_id"] == "portal-1"
    assert created["accepted"] is True
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "shape_payload" not in dumped
    assert "fee" not in dumped
    assert "portal-secret" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_skeleton_portal (
            kind, crossing, portal_id, accepted, readable
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_crossing_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PAIR)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, shape_payload="portal-secret")
    _claim(again)
    explicit = live.store_skeleton_portal(conn, **_fields())
    _claim(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "skeleton_portal",
        "portal",
        "portal-1",
        0,
        1,
    )
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "skeleton_portal",
        "portal",
        "portal-1",
        1,
        0,
    )
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_leaked_flag_stays_off_the_row() -> None:
    original = live.check_skeleton_portal
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "portal-secret"
        result["note"] = "portal-unstored"
        result["shape_payload"] = False
        result["boundary_passable"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        result["fee"] = False
        return result

    live.check_skeleton_portal = leaked
    try:
        created = _store(conn, shape_payload="portal-subclass-print")
        other = _store(conn, destination_ref="portal-secret")
    finally:
        live.check_skeleton_portal = original
    assert created["crossing"] == "portal"
    assert created["accepted"] is True
    assert other["portal_id"] == "portal-1"
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "skeleton_portal" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_skeleton_portal SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_skeleton_portal")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_skeleton_portal(  # type: ignore[call-arg]
            conn,
            **_fields(body="portal-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_skeleton_portal(  # type: ignore[call-arg]
            conn,
            **_fields(holds_sol=True),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("holds_sol")
    try:
        live.store_skeleton_portal(  # type: ignore[call-arg]
            conn,
            **_fields(fee="1"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("fee")
    try:
        live.store_skeleton_portal(  # type: ignore[call-arg]
            conn,
            **_fields(routes_sol=True),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("routes_sol")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_skeleton_portal(  # type: ignore[misc]
            conn,
            "portal-1",
            "pair-1",
            "room-a",
            "room-b",
            "east",
            "west",
            "door",
            "matched",
            "active",
            "open",
            "placed",
            True,
            True,
            True,
            "portal",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_skeleton_portal(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
