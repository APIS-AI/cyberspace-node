"""A skeleton movement determinism claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_skeleton_determinism as live  # noqa: E402
import sprawl_skeleton_determinism as determinism  # noqa: E402


class _KindName(str):
    pass


class _RoomName(str):
    pass


COLUMNS = [
    "kind",
    "current_room",
    "prior_room",
    "transition",
    "accepted",
    "readable",
]


def _row(
    kind: str = "ordinary",
    current_room: str | None = "lobby",
    prior_room: str | None = "lobby",
    transition: int = 0,
) -> tuple:
    return (
        kind,
        current_room,
        prior_room,
        transition,
        1,
        1,
    )


PAIR = _row()


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-skeleton-determinism-")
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
    fields: dict[str, object] = {
        "current_room": "lobby",
        "prior_room": "lobby",
        "transition": False,
        "kind": "ordinary",
    }
    fields.update(overrides)
    return live.store_skeleton_determinism(
        conn,
        current_room=fields["current_room"],
        prior_room=fields["prior_room"],
        transition=fields["transition"],
        kind=fields["kind"],
    )


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, current_room, prior_room, transition, accepted, readable
            FROM live_skeleton_determinism
            ORDER BY kind, current_room, prior_room, transition
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except determinism.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(
    result: dict[str, object],
    *,
    kind: str = "ordinary",
    current_room: str | None = "lobby",
    prior_room: str | None = "lobby",
    transition: bool = False,
) -> None:
    assert result == {
        "accepted": True,
        "current_room": current_room,
        "prior_room": prior_room,
        "transition": transition,
        "kind": kind,
    }
    assert type(result["kind"]) is str
    assert type(result["accepted"]) is bool
    assert result["accepted"] is True
    assert type(result["transition"]) is bool
    if current_room is not None:
        assert type(result["current_room"]) is str
    if prior_room is not None:
        assert type(result["prior_room"]) is str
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
    assert "determinism-secret" not in rendered
    assert "determinism-unstored" not in rendered
    assert "determinism-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "determinism-secret" not in dumped
    assert "determinism-unstored" not in dumped
    assert "determinism-subclass-print" not in dumped
    assert "kind_unknown" not in dumped
    assert "kind_mismatch" not in dumped
    assert "transition_mismatch" not in dumped
    assert "no_transition" not in dumped
    assert "room_missing" not in dumped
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
    assert "warp" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "kind_unknown", kind="")
    _refuses(conn, "kind_unknown", kind=" ")
    _refuses(conn, "kind_unknown", kind="Ordinary")
    _refuses(conn, "kind_unknown", kind="PORTAL")
    _refuses(conn, "kind_unknown", kind="warp")
    _refuses(conn, "kind_unknown", kind="skeleton_determinism")
    _refuses(conn, "kind_unknown", kind=None)
    _refuses(conn, "kind_unknown", kind=1)
    _refuses(conn, "kind_unknown", kind=True)
    _refuses(conn, "kind_unknown", kind=b"ordinary")
    _refuses(conn, "kind_unknown", kind=_KindName("ordinary"))
    _refuses(conn, "kind_unknown", kind=_KindName(""))
    _refuses(conn, "kind_unknown", kind=_KindName("determinism-subclass-print"))
    _refuses(conn, "kind_mismatch", kind="portal", transition=False)
    _refuses(conn, "kind_mismatch", kind="portal", transition=None)
    _refuses(conn, "kind_mismatch", kind="portal", transition=1)
    _refuses(
        conn,
        "no_transition",
        current_room="lobby",
        prior_room="lobby",
        transition=True,
        kind="ordinary",
    )
    _refuses(
        conn,
        "no_transition",
        current_room=None,
        prior_room=None,
        transition=True,
        kind="ordinary",
    )
    _refuses(
        conn,
        "transition_mismatch",
        current_room="hall",
        prior_room="lobby",
        transition=False,
        kind="ordinary",
    )
    _refuses(
        conn,
        "transition_mismatch",
        current_room=None,
        prior_room="lobby",
        transition=False,
        kind="ordinary",
    )
    _refuses(conn, "room_missing", current_room="")
    _refuses(conn, "room_missing", prior_room="")
    _refuses(conn, "room_missing", current_room="", prior_room="")
    _refuses(conn, "room_missing", current_room=_RoomName("lobby"))
    _refuses(conn, "room_missing", prior_room=_RoomName("lobby"))
    _refuses(conn, "room_missing", current_room=_RoomName(""))
    _refuses(conn, "room_missing", current_room=1)
    _refuses(conn, "room_missing", current_room=True)
    _refuses(conn, "room_missing", current_room=b"lobby")
    _refuses(
        conn,
        "history_rewrite",
        current_room="hall",
        prior_room="lobby",
        transition=1,
        kind="ordinary",
    )
    _refuses(
        conn,
        "history_rewrite",
        current_room="lobby",
        prior_room="lobby",
        transition=0,
        kind="ordinary",
    )
    _refuses(
        conn,
        "history_rewrite",
        current_room="hall",
        prior_room="lobby",
        transition=None,
        kind="ordinary",
    )


def test_a_stay_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _tables(conn) == ["live_skeleton_determinism"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_skeleton_determinism)")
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
        assert "form" not in lowered
    assert _rows(conn) == [PAIR]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    explicit = live.store_skeleton_determinism(
        conn,
        current_room="lobby",
        prior_room="lobby",
        transition=False,
        kind="ordinary",
    )
    _claim(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_the_claims_are_different_rows() -> None:
    conn = _private()
    calls = (
        ("ordinary", None, None, False),
        ("ordinary", "hall", "lobby", True),
        ("ordinary", "lobby", "lobby", False),
        ("ordinary", "hall", None, True),
        ("portal", None, None, True),
        ("portal", "vault", "hall", True),
        ("portal", "vault", "vault", True),
        ("ordinary", " ", " ", False),
    )
    for kind, current_room, prior_room, transition in calls:
        seen = _store(
            conn,
            kind=kind,
            current_room=current_room,
            prior_room=prior_room,
            transition=transition,
        )
        _claim(
            seen,
            kind=kind,
            current_room=current_room,
            prior_room=prior_room,
            transition=transition,
        )
        again = live.store_skeleton_determinism(
            conn,
            kind=kind,
            current_room=current_room,
            prior_room=prior_room,
            transition=transition,
        )
        _claim(
            again,
            kind=kind,
            current_room=current_room,
            prior_room=prior_room,
            transition=transition,
        )
    assert _rows(conn) == [
        _row("ordinary", None, None, 0),
        _row("ordinary", " ", " ", 0),
        _row("ordinary", "hall", None, 1),
        _row("ordinary", "hall", "lobby", 1),
        _row("ordinary", "lobby", "lobby", 0),
        _row("portal", None, None, 1),
        _row("portal", "vault", "hall", 1),
        _row("portal", "vault", "vault", 1),
    ]
    _stays_off(_dump(conn))


def test_a_missing_room_stay_does_not_write_again() -> None:
    conn = _private()
    seen = _store(conn, current_room=None, prior_room=None)
    _claim(seen, current_room=None, prior_room=None)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, current_room=None, prior_room=None)
    _claim(again, current_room=None, prior_room=None)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [_row("ordinary", None, None, 0)]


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


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_skeleton_determinism
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_skeleton_determinism = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_determinism = original
    assert "stored" not in created
    _claim(created)
    assert _rows(conn) == [PAIR]


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_skeleton_determinism
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_skeleton_determinism = noisy
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_determinism = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_still_records_the_row() -> None:
    original = live.check_skeleton_determinism
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("readable", None)
        return result

    live.check_skeleton_determinism = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_determinism = original
    assert "readable" not in created
    _claim(created)
    assert _rows(conn) == [PAIR]


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_skeleton_determinism
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_skeleton_determinism = noisy
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_determinism = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_skeleton_determinism

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_skeleton_determinism = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_skeleton_determinism = original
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


def test_a_missing_kind_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["kind"]

    _swap(conn, missing)


def test_an_empty_kind_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["kind"] = ""

    _swap(conn, empty)


def test_a_kind_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["kind"] = 1

    _swap(conn, marked)


def test_a_returned_kind_subclass_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["kind"] = _KindName("ordinary")

    _swap(conn, marked)


def test_a_kind_outside_the_set_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["kind"] = "skeleton_determinism"

    _swap(conn, marked)


def test_a_missing_current_room_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["current_room"]

    _swap(conn, missing)


def test_an_empty_room_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["prior_room"] = ""

    _swap(conn, empty)


def test_a_room_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["current_room"] = 1

    _swap(conn, marked)


def test_a_returned_room_subclass_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["current_room"] = _RoomName("lobby")

    _swap(conn, marked)


def test_a_missing_transition_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["transition"]

    _swap(conn, missing)


def test_a_transition_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["transition"] = 0

    _swap(conn, noisy)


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


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["holds_sol"] = 0

    _swap(conn, noisy)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_skeleton_determinism
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        return result

    live.check_skeleton_determinism = marked
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_determinism = original
    assert created["holds_sol"] is False
    assert created["kind"] == "ordinary"
    assert created["accepted"] is True
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "balance" not in dumped
    assert "determinism-secret" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_skeleton_determinism (
            kind, current_room, prior_room, transition, accepted, readable
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PAIR)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    explicit = live.store_skeleton_determinism(
        conn,
        current_room="lobby",
        prior_room="lobby",
        transition=False,
        kind="ordinary",
    )
    _claim(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = ("ordinary", "lobby", "lobby", 0, 0, 1)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = ("ordinary", "lobby", "lobby", 0, 1, 0)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_planted_missing_room_does_not_write_again() -> None:
    conn = _private()
    planted = _row("ordinary", None, None, 0)
    _plant(conn, planted)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, current_room=None, prior_room=None)
    _claim(again, current_room=None, prior_room=None)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [planted]


def test_a_different_room_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(
        conn,
        current_room="hall",
        prior_room="lobby",
        transition=True,
        kind="ordinary",
    )
    _claim(
        created,
        kind="ordinary",
        current_room="hall",
        prior_room="lobby",
        transition=True,
    )
    assert _rows(conn) == [
        _row("ordinary", "hall", "lobby", 1),
        PAIR,
    ]
    _stays_off(_dump(conn))


def test_a_returned_room_is_the_row() -> None:
    original = live.check_skeleton_determinism
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["current_room"] = "yard"
        result["prior_room"] = "yard"
        return result

    live.check_skeleton_determinism = marked
    try:
        seen = _store(conn)
        _claim(seen, current_room="yard", prior_room="yard")
    finally:
        live.check_skeleton_determinism = original
    assert _rows(conn) == [_row("ordinary", "yard", "yard", 0)]
    _stays_off(_dump(conn))


def test_a_leaked_flag_stays_off_the_row() -> None:
    original = live.check_skeleton_determinism
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "determinism-secret"
        result["note"] = "determinism-unstored"
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        return result

    live.check_skeleton_determinism = leaked
    try:
        created = _store(conn)
        other = _store(
            conn,
            current_room="hall",
            prior_room="lobby",
            transition=True,
        )
    finally:
        live.check_skeleton_determinism = original
    assert created["kind"] == "ordinary"
    assert created["accepted"] is True
    assert other["current_room"] == "hall"
    assert _rows(conn) == [
        _row("ordinary", "hall", "lobby", 1),
        PAIR,
    ]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "ordinary" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_skeleton_determinism SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_skeleton_determinism")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_skeleton_determinism(  # type: ignore[call-arg]
            conn,
            current_room="lobby",
            prior_room="lobby",
            transition=False,
            kind="ordinary",
            body="determinism-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_skeleton_determinism(  # type: ignore[call-arg]
            conn,
            current_room="lobby",
            prior_room="lobby",
            transition=False,
            kind="ordinary",
            holds_sol=True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("holds_sol")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_skeleton_determinism(  # type: ignore[misc]
            conn,
            "lobby",
            "lobby",
            False,
            "ordinary",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_skeleton_determinism(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
