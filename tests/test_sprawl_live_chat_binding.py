"""A chat binding is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_chat_binding as binding_check  # noqa: E402
import sprawl_live_chat_binding as live  # noqa: E402


COLUMNS = [
    "kind",
    "participant_id",
    "room_id",
    "mode",
    "target",
    "direct",
    "readable",
]

ROOM = (
    "chat_binding",
    "participant-1",
    "room-1",
    "room_private",
    "room",
    0,
    1,
)
NODE_MAIN = (
    "chat_binding",
    "participant-1",
    "room-1",
    "node_main",
    "node_main",
    0,
    1,
)
BLANK_PARTICIPANT = (
    "chat_binding",
    " ",
    "room-1",
    "room_private",
    "room",
    0,
    1,
)
BLANK_ROOM = (
    "chat_binding",
    "participant-1",
    " ",
    "room_private",
    "room",
    0,
    1,
)
OTHER = (
    "chat_binding",
    "participant-2",
    "room-1",
    "room_private",
    "room",
    0,
    1,
)
OTHER_ROOM = (
    "chat_binding",
    "participant-1",
    "room-2",
    "room_private",
    "room",
    0,
    1,
)


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "participant_id": "participant-1",
        "room_id": "room-1",
        "mode": "room_private",
        "target": "room",
        "presence_confirmed": True,
        "pending_join": False,
        "session_only": False,
        "moderator": False,
        "in_node_presence": False,
        "location_shared": False,
        "dm_as_room": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-chat-binding-")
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
    return live.store_chat_binding(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, participant_id, room_id, mode, target, direct,
                   readable
            FROM live_chat_binding
            ORDER BY participant_id, room_id, mode
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except binding_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    participant_id: str = "participant-1",
    room_id: str = "room-1",
    mode: str = "room_private",
    target: str = "room",
) -> None:
    assert result == {
        "kind": "chat_binding",
        "readable": True,
        "stored": False,
        "direct": False,
        "mode": mode,
        "target": target,
        "participant_id": participant_id,
        "room_id": room_id,
    }
    assert "presence_confirmed" not in result
    assert "pending_join" not in result
    assert "session_only" not in result
    assert "moderator" not in result
    assert "in_node_presence" not in result
    assert "location_shared" not in result
    assert "dm_as_room" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "session_id" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "binding-secret" not in rendered
    assert "binding-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "binding-secret" not in dumped
    assert "binding-unstored" not in dumped
    assert "presence_confirmed" not in dumped
    assert "pending_join" not in dumped
    assert "session_only" not in dumped
    assert "moderator" not in dumped
    assert "in_node_presence" not in dumped
    assert "location_shared" not in dumped
    assert "dm_as_room" not in dumped
    assert "no_presence" not in dumped
    assert "pending_delivery" not in dumped
    assert "location_leak" not in dumped
    assert "hidden_mod" not in dumped
    assert "bad_participant" not in dumped
    assert "bad_room" not in dumped
    assert "bad_mode" not in dumped
    assert "bad_target" not in dumped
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
    _refuses(conn, "bad_participant", participant_id="")
    _refuses(conn, "bad_participant", participant_id=None)
    _refuses(conn, "bad_participant", participant_id=1)
    _refuses(conn, "bad_room", room_id="")
    _refuses(conn, "bad_room", room_id=None)
    _refuses(conn, "bad_room", room_id=1)
    _refuses(conn, "bad_mode", mode="dm")
    _refuses(conn, "bad_mode", mode="")
    _refuses(conn, "bad_mode", mode=None)
    _refuses(conn, "bad_mode", mode=1)
    _refuses(conn, "bad_mode", mode=" ")
    _refuses(conn, "bad_target", mode="room_private", target="node_main")
    _refuses(conn, "bad_target", mode="room_private", target="dm")
    _refuses(conn, "bad_target", mode="node_main", target="room")
    _refuses(conn, "bad_target", target="")
    _refuses(conn, "bad_target", target=None)
    _refuses(conn, "bad_target", target=1)
    _refuses(conn, "dm_as_room", dm_as_room=True)
    _refuses(conn, "no_presence", presence_confirmed=False)
    _refuses(conn, "pending_delivery", pending_join=True)
    _refuses(conn, "session_only", session_only=True)
    _refuses(conn, "location_leak", location_shared=True, moderator=False)
    _refuses(conn, "hidden_mod", moderator=True, in_node_presence=False)
    _refuses(
        conn,
        "hidden_mod",
        moderator=True,
        in_node_presence=False,
        location_shared=True,
    )
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "dishonest_claim", presence_confirmed=1)
    _refuses(conn, "dishonest_claim", presence_confirmed=None)
    _refuses(conn, "dishonest_claim", pending_join=1)
    _refuses(conn, "dishonest_claim", pending_join=0)
    _refuses(conn, "dishonest_claim", session_only=1)
    _refuses(conn, "dishonest_claim", session_only=None)
    _refuses(conn, "dishonest_claim", moderator="binding-secret")
    _refuses(conn, "dishonest_claim", moderator=1)
    _refuses(conn, "dishonest_claim", in_node_presence=1)
    _refuses(conn, "dishonest_claim", in_node_presence=None)
    _refuses(conn, "dishonest_claim", location_shared="binding-unstored")
    _refuses(conn, "dishonest_claim", location_shared=1)
    _refuses(conn, "dishonest_claim", location_shared=None)
    _refuses(conn, "dishonest_claim", dm_as_room=1)
    _refuses(conn, "dishonest_claim", dm_as_room=0)
    _refuses(conn, "dishonest_claim", holds_sol=1)
    _refuses(conn, "dishonest_claim", writes_balance=None)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "bad_participant", participant_id="", mode="dm")
    _refuses(conn, "bad_room", room_id="", target="node_main")
    _refuses(conn, "bad_mode", mode="dm", holds_sol=True)
    _refuses(conn, "bad_target", target="dm", dm_as_room=True)
    _refuses(conn, "dm_as_room", dm_as_room=True, presence_confirmed=False)
    _refuses(conn, "no_presence", presence_confirmed=False, pending_join=True)
    _refuses(conn, "pending_delivery", pending_join=True, session_only=True)
    _refuses(
        conn,
        "session_only",
        session_only=True,
        moderator="binding-secret",
    )
    _refuses(
        conn,
        "dishonest_claim",
        moderator="binding-secret",
        holds_sol=True,
    )
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(
        conn,
        "location_leak",
        location_shared=True,
        moderator=False,
        holds_sol=False,
    )


def test_a_claim_records_the_outcome_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_chat_binding"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_chat_binding)")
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
        assert "presence" not in lowered
        assert "pending" not in lowered
        assert "moderator" not in lowered
        assert "location" not in lowered
        assert "private" not in lowered
        assert "sol" not in lowered
        assert "route" not in lowered
        assert "host" not in lowered
        assert "transfer" not in lowered
        assert "owner" not in lowered
        assert "required" not in lowered
        assert "eject" not in lowered
        assert "home" not in lowered
    assert _rows(conn) == [ROOM]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    explicit = _store(
        conn,
        presence_confirmed=True,
        pending_join=False,
        session_only=False,
        moderator=False,
        in_node_presence=False,
        location_shared=False,
        dm_as_room=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(explicit)
    omitted = live.store_chat_binding(
        conn,
        participant_id="participant-1",
        room_id="room-1",
        mode="room_private",
        target="room",
        presence_confirmed=True,
    )
    _quiet(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROOM]
    _stays_off(before)


def test_a_node_main_claim_records_the_mode_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn, mode="node_main", target="node_main")
    _quiet(created, mode="node_main", target="node_main")
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        mode="node_main",
        target="node_main",
        moderator=False,
        holds_sol=False,
    )
    _quiet(again, mode="node_main", target="node_main")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [NODE_MAIN]
    _stays_off(before)


def test_a_visible_moderator_does_not_change_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        moderator=True,
        in_node_presence=True,
        location_shared=True,
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROOM]
    _stays_off(before)


def test_the_two_modes_are_different_rows() -> None:
    conn = _private()
    room = _store(conn)
    _quiet(room)
    main = _store(conn, mode="node_main", target="node_main")
    _quiet(main, mode="node_main", target="node_main")
    again = _store(
        conn,
        mode="node_main",
        target="node_main",
        moderator=True,
        in_node_presence=True,
        location_shared=True,
    )
    _quiet(again, mode="node_main", target="node_main")
    assert _rows(conn) == [NODE_MAIN, ROOM]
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
        pending_join=False,
        session_only=False,
        dm_as_room=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_missing_kind_writes_nothing() -> None:
    original = live.check_chat_binding
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["kind"]
        return result

    live.check_chat_binding = missing
    try:
        created = _store(conn)
    finally:
        live.check_chat_binding = original
    assert "kind" not in created
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_chat_binding
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_chat_binding = noisy
    try:
        created = _store(conn)
    finally:
        live.check_chat_binding = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_chat_binding_writes_nothing() -> None:
    original = live.check_chat_binding
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "node_edge"
        return result

    live.check_chat_binding = other
    try:
        created = _store(conn)
    finally:
        live.check_chat_binding = original
    assert created["kind"] == "node_edge"
    assert _tables(conn) == []


def test_a_missing_stored_bit_writes_nothing() -> None:
    original = live.check_chat_binding
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["stored"]
        return result

    live.check_chat_binding = missing
    try:
        created = _store(conn)
    finally:
        live.check_chat_binding = original
    assert "stored" not in created
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_chat_binding
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_chat_binding = noisy
    try:
        created = _store(conn)
    finally:
        live.check_chat_binding = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_chat_binding
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_chat_binding = missing
    try:
        created = _store(conn)
    finally:
        live.check_chat_binding = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_chat_binding
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_chat_binding = noisy
    try:
        created = _store(conn)
    finally:
        live.check_chat_binding = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_chat_binding

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_chat_binding = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_chat_binding = original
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


def test_a_missing_participant_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["participant_id"]

    _swap(conn, missing)


def test_an_empty_participant_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["participant_id"] = ""

    _swap(conn, empty)


def test_a_participant_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("participant-1",), b"participant-1"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["participant_id"] = value

        _swap(conn, noisy)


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
    for bad in (None, 1, True, ("room-1",), b"room-1"):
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
        result["mode"] = "dm"

    _swap(conn, other)


def test_a_mode_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("room_private",), b"room_private"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["mode"] = value

        _swap(conn, noisy)


def test_a_missing_target_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["target"]

    _swap(conn, missing)


def test_an_empty_target_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["target"] = ""

    _swap(conn, empty)


def test_a_target_that_does_not_match_the_mode_is_history_rewrite() -> None:
    conn = _private()

    def mismatched(result: dict[str, object]) -> None:
        result["target"] = "node_main"

    _swap(conn, mismatched)


def test_a_target_that_is_not_a_string_is_history_rewrite() -> None:
    for bad in (None, 1, True, ("room",), b"room"):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["target"] = value

        _swap(conn, noisy)


def test_a_missing_direct_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["direct"]

    _swap(conn, missing)


def test_a_true_direct_bit_is_history_rewrite() -> None:
    conn = _private()

    def opened(result: dict[str, object]) -> None:
        result["direct"] = True

    _swap(conn, opened)


def test_a_direct_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for bad in (0, 1, "yes", None):
        conn = _private()

        def noisy(result: dict[str, object], value: object = bad) -> None:
            result["direct"] = value

        _swap(conn, noisy)


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "presence_confirmed",
        "pending_join",
        "session_only",
        "moderator",
        "in_node_presence",
        "location_shared",
        "dm_as_room",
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
        result["dm_as_room"] = 0

    _swap(conn, noisy)


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_chat_binding (
            kind, participant_id, room_id, mode, target, direct, readable
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, ROOM)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    omitted = live.store_chat_binding(
        conn,
        participant_id="participant-1",
        room_id="room-1",
        mode="room_private",
        target="room",
        presence_confirmed=True,
    )
    _quiet(omitted)
    explicit = _store(
        conn,
        moderator=True,
        in_node_presence=True,
        location_shared=True,
        holds_sol=False,
    )
    _quiet(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROOM]
    assert "binding-secret" not in before


def test_a_planted_target_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "chat_binding",
        "participant-1",
        "room-1",
        "room_private",
        "node_main",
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


def test_a_planted_direct_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "chat_binding",
        "participant-1",
        "room-1",
        "room_private",
        "room",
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
        "chat_binding",
        "participant-1",
        "room-1",
        "room_private",
        "room",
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


def test_a_whitespace_participant_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROOM)
    created = _store(conn, participant_id=" ")
    _quiet(created, participant_id=" ")
    again = _store(conn, participant_id=" ", dm_as_room=False)
    _quiet(again, participant_id=" ")
    assert _rows(conn) == [BLANK_PARTICIPANT, ROOM]
    _stays_off(_dump(conn))


def test_a_whitespace_room_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROOM)
    created = _store(conn, room_id=" ")
    _quiet(created, room_id=" ")
    again = _store(conn, room_id=" ", holds_sol=False)
    _quiet(again, room_id=" ")
    assert _rows(conn) == [BLANK_ROOM, ROOM]
    _stays_off(_dump(conn))


def test_a_different_participant_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROOM)
    created = _store(conn, participant_id="participant-2")
    _quiet(created, participant_id="participant-2")
    again = _store(
        conn,
        participant_id="participant-2",
        moderator=False,
        routes_sol=False,
    )
    _quiet(again, participant_id="participant-2")
    assert _rows(conn) == [ROOM, OTHER]
    _stays_off(_dump(conn))


def test_a_different_room_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROOM)
    created = _store(conn, room_id="room-2")
    _quiet(created, room_id="room-2")
    again = _store(conn, room_id="room-2", session_only=False)
    _quiet(again, room_id="room-2")
    assert _rows(conn) == [ROOM, OTHER_ROOM]
    _stays_off(_dump(conn))


def test_a_different_mode_is_another_row() -> None:
    conn = _private()
    _plant(conn, ROOM)
    created = _store(conn, mode="node_main", target="node_main")
    _quiet(created, mode="node_main", target="node_main")
    again = _store(
        conn,
        mode="node_main",
        target="node_main",
        in_node_presence=False,
        location_shared=False,
    )
    _quiet(again, mode="node_main", target="node_main")
    assert _rows(conn) == [NODE_MAIN, ROOM]
    _stays_off(_dump(conn))


def test_a_returned_participant_room_and_mode_are_the_row() -> None:
    original = live.check_chat_binding
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["participant_id"] = "participant-2"
        result["room_id"] = "room-2"
        result["mode"] = "node_main"
        result["target"] = "node_main"
        return result

    live.check_chat_binding = marked
    try:
        seen = _store(conn)
        _quiet(
            seen,
            participant_id="participant-2",
            room_id="room-2",
            mode="node_main",
            target="node_main",
        )
    finally:
        live.check_chat_binding = original
    assert _rows(conn) == [
        (
            "chat_binding",
            "participant-2",
            "room-2",
            "node_main",
            "node_main",
            0,
            1,
        )
    ]
    _stays_off(_dump(conn))


def test_a_leaked_note_stays_off_the_row() -> None:
    original = live.check_chat_binding
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "binding-secret"
        result["note"] = "binding-unstored"
        result["presence_confirmed"] = False
        result["pending_join"] = False
        result["session_only"] = False
        result["moderator"] = False
        result["in_node_presence"] = False
        result["location_shared"] = False
        result["dm_as_room"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        return result

    live.check_chat_binding = leaked
    try:
        created = _store(conn)
        other = _store(conn, participant_id="participant-2")
    finally:
        live.check_chat_binding = original
    assert created["kind"] == "chat_binding"
    assert created["participant_id"] == "participant-1"
    assert created["room_id"] == "room-1"
    assert created["mode"] == "room_private"
    assert created["target"] == "room"
    assert created["direct"] is False
    assert created["readable"] is True
    assert created["stored"] is False
    assert other["participant_id"] == "participant-2"
    assert other["direct"] is False
    assert other["stored"] is False
    assert _rows(conn) == [ROOM, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "chat_binding" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_chat_binding SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_chat_binding")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROOM]


def test_a_note_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_chat_binding(  # type: ignore[call-arg]
            conn,
            participant_id="participant-1",
            room_id="room-1",
            mode="room_private",
            target="room",
            presence_confirmed=True,
            body="binding-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    assert _tables(conn) == []


def test_an_omitted_presence_writes_nothing() -> None:
    conn = _private()
    try:
        live.store_chat_binding(
            conn,
            participant_id="participant-1",
            room_id="room-1",
            mode="room_private",
            target="room",
        )
    except binding_check.ObservationError as exc:
        assert exc.code == "no_presence"
    else:
        raise AssertionError("presence")
    assert _tables(conn) == []


def test_a_missing_mode_is_type_error() -> None:
    conn = _private()
    try:
        live.store_chat_binding(  # type: ignore[call-arg]
            conn,
            participant_id="participant-1",
            room_id="room-1",
            target="room",
            presence_confirmed=True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("mode")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_chat_binding(  # type: ignore[misc]
            conn,
            "participant-1",
            "room-1",
            "room_private",
            "room",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_chat_binding(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
