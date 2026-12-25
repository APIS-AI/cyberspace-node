"""An avatar collision is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_avatar_collision as collision_check  # noqa: E402
import sprawl_live_avatar_collision as live  # noqa: E402


COLUMNS = [
    "kind",
    "room_id",
    "mode",
    "objects",
    "readable",
]

PASS = (
    "avatar_collision",
    "room-uuid",
    "avatars_pass_through",
    0,
    1,
)
COLLIDE = (
    "avatar_collision",
    "room-uuid",
    "avatars_collide",
    0,
    1,
)
BLANK = (
    "avatar_collision",
    " ",
    "avatars_pass_through",
    0,
    1,
)
OTHER = (
    "avatar_collision",
    "room-2",
    "avatars_pass_through",
    0,
    1,
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "room_id": "room-uuid",
        "mode": "avatars_pass_through",
        "object_collision": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-avatar-collision-")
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


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields = _input(**overrides)
    return live.store_avatar_collision(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, room_id, mode, objects, readable
            FROM live_avatar_collision
            ORDER BY room_id, mode
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except collision_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    room_id: str = "room-uuid",
    mode: str = "avatars_pass_through",
) -> None:
    assert result == {
        "kind": "avatar_collision",
        "readable": True,
        "stored": False,
        "objects": False,
        "mode": mode,
        "room_id": room_id,
    }
    assert "object_collision" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "session_id" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "collision-secret" not in rendered
    assert "collision-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "collision-secret" not in dumped
    assert "collision-unstored" not in dumped
    assert "object_collision" not in dumped
    assert "bad_room" not in dumped
    assert "bad_mode" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "session_id" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped
    assert "participant_positions" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "bad_room", room_id="")
    _refuses(conn, "bad_room", room_id=None)
    _refuses(conn, "bad_room", room_id=1)
    _refuses(conn, "bad_room", mode="avatars_pass_through", room_id="")
    _refuses(conn, "bad_room", mode="avatars_collide", room_id="")
    _refuses(conn, "bad_mode", mode="")
    _refuses(conn, "bad_mode", mode=None)
    _refuses(conn, "bad_mode", mode="collide")
    _refuses(conn, "bad_mode", mode="avatars_pass_through ")
    _refuses(conn, "bad_mode", mode="AVATARS_COLLIDE")
    _refuses(conn, "bad_mode", mode=1)
    _refuses(conn, "bad_mode", mode=" ")
    _refuses(
        conn,
        "object_collision",
        mode="avatars_pass_through",
        object_collision=True,
    )
    _refuses(
        conn,
        "object_collision",
        mode="avatars_collide",
        object_collision=True,
    )
    _refuses(conn, "holds_sol", mode="avatars_pass_through", holds_sol=True)
    _refuses(conn, "holds_sol", mode="avatars_collide", holds_sol=True)
    _refuses(
        conn,
        "writes_balance",
        mode="avatars_pass_through",
        writes_balance=True,
    )
    _refuses(
        conn,
        "writes_balance",
        mode="avatars_collide",
        writes_balance=True,
    )
    _refuses(conn, "routes_sol", mode="avatars_pass_through", routes_sol=True)
    _refuses(conn, "routes_sol", mode="avatars_collide", routes_sol=True)
    _refuses(conn, "dishonest_claim", object_collision=1)
    _refuses(conn, "dishonest_claim", object_collision="collision-secret")
    _refuses(conn, "dishonest_claim", object_collision=None)
    _refuses(conn, "dishonest_claim", holds_sol="yes")
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance=None)
    _refuses(conn, "dishonest_claim", writes_balance="collision-unstored")
    _refuses(conn, "dishonest_claim", routes_sol=0)
    _refuses(conn, "dishonest_claim", routes_sol=None)
    _refuses(conn, "bad_room", room_id="", mode="collide")
    _refuses(conn, "bad_mode", mode="collide", object_collision=True)
    _refuses(
        conn,
        "object_collision",
        object_collision=True,
        holds_sol=True,
    )
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(
        conn,
        "dishonest_claim",
        object_collision="collision-secret",
        holds_sol=True,
    )
    _refuses(
        conn,
        "object_collision",
        mode="avatars_collide",
        object_collision=True,
        routes_sol=False,
    )


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_avatar_collision"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_avatar_collision)")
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
        assert "sol" not in lowered
        assert "route" not in lowered
        assert "host" not in lowered
        assert "transfer" not in lowered
        assert "owner" not in lowered
        assert "required" not in lowered
        assert "eject" not in lowered
        assert "home" not in lowered
        assert "avatar" not in lowered
        assert "collision" not in lowered
        assert "private" not in lowered
    assert _rows(conn) == [PASS]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        object_collision=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_avatar_collision(
        conn,
        room_id="room-uuid",
        mode="avatars_pass_through",
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PASS]
    _stays_off(before)


def test_a_collide_claim_records_the_mode_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn, mode="avatars_collide")
    _quiet(created, mode="avatars_collide")
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        mode="avatars_collide",
        object_collision=False,
        holds_sol=False,
    )
    _quiet(again, mode="avatars_collide")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [COLLIDE]
    _stays_off(before)


def test_the_two_modes_are_different_rows() -> None:
    conn = _private()
    opened = _store(conn)
    _quiet(opened)
    collide = _store(conn, mode="avatars_collide")
    _quiet(collide, mode="avatars_collide")
    again = _store(conn, mode="avatars_collide", object_collision=False)
    _quiet(again, mode="avatars_collide")
    assert _rows(conn) == [COLLIDE, PASS]
    _stays_off(_dump(conn))


def test_refusals_write_nothing() -> None:
    conn = _private()
    _refuse_all(conn)
    assert _tables(conn) == []


def test_a_false_flag_does_not_change_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        object_collision=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_avatar_collision
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_avatar_collision = missing
    try:
        created = _store(conn)
    finally:
        live.check_avatar_collision = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_avatar_collision
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_avatar_collision = noisy
    try:
        created = _store(conn)
    finally:
        live.check_avatar_collision = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_avatar_collision_writes_nothing() -> None:
    original = live.check_avatar_collision
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "chat_binding"
        return result

    live.check_avatar_collision = other
    try:
        created = _store(conn)
    finally:
        live.check_avatar_collision = original
    assert created["kind"] == "chat_binding"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_avatar_collision
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_avatar_collision = missing
    try:
        created = _store(conn)
    finally:
        live.check_avatar_collision = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_avatar_collision
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_avatar_collision = noisy
    try:
        created = _store(conn)
    finally:
        live.check_avatar_collision = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_avatar_collision
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_avatar_collision = missing
    try:
        created = _store(conn)
    finally:
        live.check_avatar_collision = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_avatar_collision
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_avatar_collision = noisy
    try:
        created = _store(conn)
    finally:
        live.check_avatar_collision = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_avatar_collision

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_avatar_collision = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_avatar_collision = original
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


def test_a_missing_room_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["room_id"]

    _swap(conn, missing)


def test_an_empty_room_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["room_id"] = ""

    _swap(conn, empty)


def test_a_room_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("room-uuid",), b"room-uuid"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["room_id"] = value

        _swap(conn, noisy)


def test_a_missing_mode_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["mode"]

    _swap(conn, missing)


def test_an_empty_mode_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["mode"] = ""

    _swap(conn, empty)


def test_a_mode_that_is_not_a_member_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["mode"] = "collide"

    _swap(conn, other)


def test_a_mode_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("avatars_pass_through",), b"avatars_pass_through"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["mode"] = value

        _swap(conn, noisy)


def test_a_missing_objects_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["objects"]

    _swap(conn, missing)


def test_a_true_objects_bit_is_history_rewrite() -> None:
    conn = _private()

    def opened(result: dict[str, object]) -> None:
        result["objects"] = True

    _swap(conn, opened)


def test_an_objects_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["objects"] = value

        _swap(conn, noisy)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "object_collision",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    )
    for name in names:
        conn = _private()

        def named(result: dict[str, object], flag: str = name) -> None:
            result[flag] = True

        _swap(conn, named)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["object_collision"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_avatar_collision (
            kind, room_id, mode, objects, readable
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PASS)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    omitted = live.store_avatar_collision(
        conn,
        room_id="room-uuid",
        mode="avatars_pass_through",
    )
    _quiet(omitted)
    explicit = _store(conn, object_collision=False, holds_sol=False)
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PASS]
    assert "collision-secret" not in before


def test_a_planted_objects_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "avatar_collision",
        "room-uuid",
        "avatars_pass_through",
        1,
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
        "avatar_collision",
        "room-uuid",
        "avatars_pass_through",
        0,
        0,
    )
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_whitespace_room_is_another_row() -> None:
    conn = _private()
    _plant(conn, PASS)
    created = _store(conn, room_id=" ")
    _quiet(created, room_id=" ")
    again = _store(conn, room_id=" ", object_collision=False)
    _quiet(again, room_id=" ")
    assert _rows(conn) == [BLANK, PASS]
    _stays_off(_dump(conn))


def test_a_different_room_is_another_row() -> None:
    conn = _private()
    _plant(conn, PASS)
    created = _store(conn, room_id="room-2")
    _quiet(created, room_id="room-2")
    again = _store(conn, room_id="room-2", holds_sol=False)
    _quiet(again, room_id="room-2")
    assert _rows(conn) == [OTHER, PASS]
    _stays_off(_dump(conn))


def test_a_different_mode_is_another_row() -> None:
    conn = _private()
    _plant(conn, PASS)
    created = _store(conn, mode="avatars_collide")
    _quiet(created, mode="avatars_collide")
    again = _store(conn, mode="avatars_collide", routes_sol=False)
    _quiet(again, mode="avatars_collide")
    assert _rows(conn) == [COLLIDE, PASS]
    _stays_off(_dump(conn))


def test_a_returned_room_and_mode_are_the_row() -> None:
    original = live.check_avatar_collision
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["room_id"] = "room-2"
        result["mode"] = "avatars_collide"
        return result

    live.check_avatar_collision = marked
    try:
        seen = _store(conn)
        _quiet(seen, room_id="room-2", mode="avatars_collide")
    finally:
        live.check_avatar_collision = original
    assert _rows(conn) == [
        (
            "avatar_collision",
            "room-2",
            "avatars_collide",
            0,
            1,
        )
    ]
    _stays_off(_dump(conn))


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_avatar_collision
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "collision-secret"
        result["note"] = "collision-unstored"
        result["object_collision"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_avatar_collision = leaked
    try:
        created = _store(conn)
        other = _store(conn, room_id="room-2")
    finally:
        live.check_avatar_collision = original
    assert created["kind"] == "avatar_collision"
    assert created["room_id"] == "room-uuid"
    assert created["mode"] == "avatars_pass_through"
    assert created["objects"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["room_id"] == "room-2"
    assert other["objects"] is False
    assert other["stored"] is False
    assert _rows(conn) == [OTHER, PASS]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "avatar_collision" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_avatar_collision SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_avatar_collision")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PASS]


def test_a_note_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_avatar_collision(  # type: ignore[call-arg]
            conn,
            room_id="room-uuid",
            mode="avatars_pass_through",
            body="collision-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_a_missing_room_is_type_error() -> None:
    conn = _private()
    try:
        live.store_avatar_collision(  # type: ignore[call-arg]
            conn,
            mode="avatars_pass_through",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("room")
    assert _tables(conn) == []


def test_a_missing_mode_is_type_error() -> None:
    conn = _private()
    try:
        live.store_avatar_collision(  # type: ignore[call-arg]
            conn,
            room_id="room-uuid",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("mode")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_avatar_collision(  # type: ignore[misc]
            conn,
            "room-uuid",
            "avatars_pass_through",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_avatar_collision(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
