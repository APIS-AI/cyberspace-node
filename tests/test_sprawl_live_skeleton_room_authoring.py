"""A skeleton room authoring step is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_skeleton_room_authoring as live  # noqa: E402
import sprawl_skeleton_room_authoring as authoring  # noqa: E402


class _Text(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "operation",
    "room_id",
    "accepted",
    "readable",
]

OPS = (
    "create_seed",
    "grow",
    "edit_metadata",
    "inspect_geometry",
)

TEXT_FIELDS = (
    "operation",
    "room_id",
    "node_id",
    "title",
    "authority",
    "geometry",
    "access_envelope",
    "created_at",
    "updated_at",
)

PAIR = (
    "skeleton_room_authoring",
    "create_seed",
    "room-1",
    1,
    1,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-skeleton-room-authoring-")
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
        "operation": "create_seed",
        "room_id": "room-1",
        "node_id": "node-1",
        "title": "Seed hall",
        "authority": "owner-1",
        "geometry": "box",
        "access_envelope": "open",
        "created_at": "2026-10-07T00:00:00Z",
        "updated_at": "2026-10-07T00:00:00Z",
        "legal": True,
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_skeleton_room_authoring(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, operation, room_id, accepted, readable
            FROM live_skeleton_room_authoring
            ORDER BY operation, room_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except authoring.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(
    result: dict[str, object],
    operation: str = "create_seed",
    room_id: str = "room-1",
) -> None:
    assert result == {
        "accepted": True,
        "operation": operation,
        "room_id": room_id,
    }
    assert type(result["operation"]) is str
    assert type(result["room_id"]) is str
    assert type(result["accepted"]) is bool
    assert result["accepted"] is True
    assert "kind" not in result
    assert "node_id" not in result
    assert "title" not in result
    assert "authority" not in result
    assert "geometry" not in result
    assert "access_envelope" not in result
    assert "created_at" not in result
    assert "updated_at" not in result
    assert "legal" not in result
    assert "overlap" not in result
    assert "readable" not in result
    assert "stored" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "internal_economy" not in result
    assert "plugin_object_semantics" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "authoring-secret" not in rendered
    assert "authoring-unstored" not in rendered
    assert "authoring-subclass-print" not in rendered
    assert "Seed hall" not in rendered
    assert "owner-1" not in rendered


def _stays_off(dumped: str) -> None:
    assert "authoring-secret" not in dumped
    assert "authoring-unstored" not in dumped
    assert "authoring-subclass-print" not in dumped
    assert "Seed hall" not in dumped
    assert "owner-1" not in dumped
    assert "node-1" not in dumped
    assert "field_missing" not in dumped
    assert "op_unknown" not in dumped
    assert "overlap_rejected" not in dumped
    assert "seed_rejected" not in dumped
    assert "growth_rejected" not in dumped
    assert "edit_rejected" not in dumped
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
    assert "node_id" not in dumped
    assert "title" not in dumped
    assert "authority" not in dumped
    assert "box" not in dumped
    assert "access_envelope" not in dumped
    assert "created_at" not in dumped
    assert "updated_at" not in dumped
    assert "legal" not in dumped
    assert "overlap" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    for field in TEXT_FIELDS:
        _refuses(conn, "field_missing", **{field: ""})
        _refuses(conn, "field_missing", **{field: _Text("")})
        _refuses(conn, "field_missing", **{field: None})
        _refuses(conn, "field_missing", **{field: 0})
        _refuses(conn, "field_missing", **{field: True})
        _refuses(conn, "field_missing", **{field: b"create_seed"})
    _refuses(conn, "field_missing", legal=1)
    _refuses(conn, "field_missing", legal="true")
    _refuses(conn, "field_missing", legal=None)
    _refuses(conn, "field_missing", overlap=1)
    _refuses(conn, "field_missing", overlap="false")
    _refuses(conn, "field_missing", overlap=None)
    _refuses(conn, "op_unknown", operation=" ")
    _refuses(conn, "op_unknown", operation=" create_seed")
    _refuses(conn, "op_unknown", operation="CREATE_SEED")
    _refuses(conn, "op_unknown", operation="teleport")
    _refuses(conn, "op_unknown", operation="sol_payment")
    _refuses(conn, "op_unknown", operation="internal_economy")
    _refuses(conn, "op_unknown", operation="authoring-secret")
    _refuses(conn, "op_unknown", operation="authoring-unstored")
    _refuses(conn, "op_unknown", operation=_Text("authoring-subclass-print"))
    _refuses(conn, "op_unknown", operation=_Text("teleport"))
    for operation in ("create_seed", "grow"):
        _refuses(conn, "overlap_rejected", operation=operation, overlap=True)
        _refuses(
            conn,
            "overlap_rejected",
            operation=operation,
            legal=False,
            overlap=True,
        )
        _refuses(
            conn,
            "overlap_rejected",
            operation=_Text(operation),
            overlap=True,
        )
    _refuses(conn, "seed_rejected", legal=False)
    _refuses(conn, "seed_rejected", operation=_Text("create_seed"), legal=False)
    _refuses(conn, "growth_rejected", operation="grow", legal=False)
    _refuses(
        conn,
        "growth_rejected",
        operation=_Text("grow"),
        legal=False,
    )
    for operation in ("edit_metadata", "inspect_geometry"):
        _refuses(conn, "edit_rejected", operation=operation, legal=False)
        _refuses(
            conn,
            "edit_rejected",
            operation=operation,
            legal=False,
            overlap=True,
        )


def test_a_step_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(
        conn,
        title="authoring-secret",
        authority="authoring-unstored",
        node_id=_Text("authoring-subclass-print"),
    )
    _claim(created)
    assert _tables(conn) == ["live_skeleton_room_authoring"]
    names = [
        row[1]
        for row in conn.execute(
            "PRAGMA table_info(live_skeleton_room_authoring)"
        )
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
        assert "route" not in lowered
        assert "host" not in lowered
        assert "transfer" not in lowered
        assert "owner" not in lowered
        assert "hold" not in lowered
        assert "public" not in lowered
        assert "reason" not in lowered
    assert _rows(conn) == [PAIR]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, title="Other hall", node_id="node-2")
    _claim(again)
    explicit = live.store_skeleton_room_authoring(
        conn,
        **_fields(authority="other-owner", geometry="hall", overlap=False),
    )
    _claim(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_each_operation_and_room_is_another_row() -> None:
    conn = _private()
    expected = []
    for operation in OPS:
        created = _store(conn, operation=operation)
        _claim(created, operation=operation)
        expected.append(
            ("skeleton_room_authoring", operation, "room-1", 1, 1)
        )
        again = _store(
            conn,
            operation=operation,
            title="authoring-secret",
            overlap=False,
        )
        _claim(again, operation=operation)
    other = _store(conn, room_id="room-2", title="authoring-unstored")
    _claim(other, room_id="room-2")
    expected.append(
        ("skeleton_room_authoring", "create_seed", "room-2", 1, 1)
    )
    spaces = _store(conn, room_id=" ")
    _claim(spaces, room_id=" ")
    expected.append(("skeleton_room_authoring", "create_seed", " ", 1, 1))
    edited = _store(conn, operation="edit_metadata", overlap=True)
    _claim(edited, operation="edit_metadata")
    inspected = _store(conn, operation="inspect_geometry", overlap=True)
    _claim(inspected, operation="inspect_geometry")
    assert _rows(conn) == sorted(expected, key=lambda row: (row[1], row[2]))
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_string_subclass_operation_is_history_rewrite() -> None:
    conn = _private()
    _refuses(conn, "history_rewrite", operation=_Text("create_seed"))
    _refuses(conn, "history_rewrite", room_id=_Text("room-1"))
    _refuses(
        conn,
        "history_rewrite",
        operation=_Text("grow"),
        room_id=_Text("room-2"),
    )
    assert _tables(conn) == []


def test_a_subclass_field_that_stays_off_the_row_still_records() -> None:
    conn = _private()
    created = _store(
        conn,
        node_id=_Text("authoring-secret"),
        title=_Text("authoring-unstored"),
        authority=_Text("authoring-subclass-print"),
        geometry=_Text("box"),
        access_envelope=_Text("open"),
        created_at=_Text("2026-10-07T00:00:00Z"),
        updated_at=_Text("2026-10-07T00:00:00Z"),
    )
    _claim(created)
    assert _rows(conn) == [PAIR]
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
    _refuses(conn, "history_rewrite", operation=_Text("create_seed"))
    _refuses(conn, "history_rewrite", room_id=_Text("room-9"))
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_skeleton_room_authoring
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_skeleton_room_authoring = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_room_authoring = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_skeleton_room_authoring_writes_nothing() -> None:
    original = live.check_skeleton_room_authoring
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "skeleton_goal"
        return result

    live.check_skeleton_room_authoring = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_room_authoring = original
    assert created["kind"] == "skeleton_goal"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    created_conn = _private()
    created = _store(created_conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(created_conn) == [PAIR]


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_skeleton_room_authoring
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_skeleton_room_authoring = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_room_authoring = original
    assert "stored" not in created
    _claim(created)
    assert _rows(conn) == [PAIR]


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_skeleton_room_authoring
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_skeleton_room_authoring = noisy
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_room_authoring = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_still_records_the_row() -> None:
    original = live.check_skeleton_room_authoring
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("readable", None)
        return result

    live.check_skeleton_room_authoring = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_room_authoring = original
    assert "readable" not in created
    _claim(created)
    assert _rows(conn) == [PAIR]


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_skeleton_room_authoring
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_skeleton_room_authoring = noisy
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_room_authoring = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_skeleton_room_authoring

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_skeleton_room_authoring = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_skeleton_room_authoring = original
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
        result["kind"] = _KindName("skeleton_room_authoring")

    _swap(conn, marked)


def test_a_kind_subclass_that_is_not_the_authoring_writes_nothing() -> None:
    original = live.check_skeleton_room_authoring
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("skeleton_goal")
        return result

    live.check_skeleton_room_authoring = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_room_authoring = original
    assert created["kind"] == "skeleton_goal"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_operation_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["operation"]

    _swap(conn, missing)


def test_an_empty_operation_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["operation"] = ""

    _swap(conn, empty)


def test_an_operation_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["operation"] = 1

    _swap(conn, marked)


def test_a_returned_operation_subclass_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["operation"] = _Text("create_seed")

    _swap(conn, marked)


def test_an_operation_outside_the_set_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["operation"] = "teleport"

    _swap(conn, marked)


def test_a_missing_room_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["room_id"]

    _swap(conn, missing)


def test_an_empty_room_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["room_id"] = ""

    _swap(conn, empty)


def test_a_room_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["room_id"] = 1

    _swap(conn, marked)


def test_a_returned_room_subclass_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["room_id"] = _Text("room-1")

    _swap(conn, marked)


def test_a_missing_accepted_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["accepted"]

    _swap(conn, missing)


def test_a_false_accepted_bit_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["accepted"] = False

    _swap(conn, marked)


def test_an_accepted_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["accepted"] = 1

    _swap(conn, noisy)


def test_a_named_closed_flag_on_the_result_is_history_rewrite() -> None:
    names = (
        "node_id",
        "title",
        "authority",
        "geometry",
        "access_envelope",
        "created_at",
        "updated_at",
        "legal",
        "overlap",
        "balance",
        "holds_sol",
        "writes_balance",
        "routes_sol",
        "internal_economy",
        "plugin_object_semantics",
    )
    for name in names:
        conn = _private()

        def named(result: dict[str, object], flag: str = name) -> None:
            result[flag] = True

        _swap(conn, named)


def test_a_title_string_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["title"] = "authoring-secret"

    _swap(conn, marked)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["holds_sol"] = 0

    _swap(conn, noisy)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_skeleton_room_authoring
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["node_id"] = False
        result["title"] = False
        result["authority"] = False
        result["geometry"] = False
        result["access_envelope"] = False
        result["created_at"] = False
        result["updated_at"] = False
        result["legal"] = False
        result["overlap"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        return result

    live.check_skeleton_room_authoring = marked
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_room_authoring = original
    assert created["title"] is False
    assert created["holds_sol"] is False
    assert created["operation"] == "create_seed"
    assert created["room_id"] == "room-1"
    assert created["accepted"] is True
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "title" not in dumped
    assert "authoring-secret" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_skeleton_room_authoring (
            kind, operation, room_id, accepted, readable
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_step_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PAIR)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, title="authoring-secret")
    _claim(again)
    explicit = live.store_skeleton_room_authoring(conn, **_fields(overlap=False))
    _claim(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "skeleton_room_authoring",
        "create_seed",
        "room-1",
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
        "skeleton_room_authoring",
        "create_seed",
        "room-1",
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
    original = live.check_skeleton_room_authoring
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "authoring-secret"
        result["note"] = "authoring-unstored"
        result["title"] = False
        result["authority"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        return result

    live.check_skeleton_room_authoring = leaked
    try:
        created = _store(conn, title="authoring-subclass-print")
        other = _store(conn, authority="authoring-secret")
    finally:
        live.check_skeleton_room_authoring = original
    assert created["operation"] == "create_seed"
    assert created["accepted"] is True
    assert other["room_id"] == "room-1"
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "skeleton_room_authoring" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute(
            "UPDATE live_skeleton_room_authoring SET readable = 0"
        )
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_skeleton_room_authoring")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_skeleton_room_authoring(  # type: ignore[call-arg]
            conn,
            **_fields(body="authoring-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_skeleton_room_authoring(  # type: ignore[call-arg]
            conn,
            **_fields(holds_sol=True),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("holds_sol")
    try:
        live.store_skeleton_room_authoring(  # type: ignore[call-arg]
            conn,
            **_fields(writes_balance=True),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("writes_balance")
    try:
        live.store_skeleton_room_authoring(  # type: ignore[call-arg]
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
        live.store_skeleton_room_authoring(  # type: ignore[misc]
            conn,
            "create_seed",
            "room-1",
            "node-1",
            "Seed hall",
            "owner-1",
            "box",
            "open",
            "2026-10-07T00:00:00Z",
            "2026-10-07T00:00:00Z",
            True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_skeleton_room_authoring(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
