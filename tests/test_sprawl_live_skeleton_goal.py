"""A skeleton goal concern is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_skeleton_goal as live  # noqa: E402
import sprawl_skeleton_goal as goal  # noqa: E402


class _ConcernName(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "concern",
    "accepted",
    "readable",
]

CONCERNS = (
    "movement",
    "portal_edge",
    "room_building",
    "skeleton_scene",
)

NOT_CORE = (
    "decorative_rendering",
    "crafting",
    "item_catalog",
    "scaffold_automation",
    "heavy_physics",
    "combat",
    "internal_economy",
    "plugin_object_semantics",
)


def _row(concern: str = "movement") -> tuple:
    return (
        "skeleton_goal",
        concern,
        1,
        1,
    )


PAIR = _row()
OTHER = _row("portal_edge")


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-skeleton-goal-")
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
    concern = overrides.get("concern", "movement")
    return live.store_skeleton_goal(conn, concern=concern)


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, concern, accepted, readable
            FROM live_skeleton_goal
            ORDER BY concern
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except goal.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(result: dict[str, object], concern: str = "movement") -> None:
    assert result == {
        "accepted": True,
        "concern": concern,
    }
    assert type(result["concern"]) is str
    assert type(result["accepted"]) is bool
    assert result["accepted"] is True
    assert "kind" not in result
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
    assert "goal-secret" not in rendered
    assert "goal-unstored" not in rendered
    assert "goal-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "goal-secret" not in dumped
    assert "goal-unstored" not in dumped
    assert "goal-subclass-print" not in dumped
    assert "concern_missing" not in dumped
    assert "concern_unknown" not in dumped
    assert "not_core" not in dumped
    assert "decorative_rendering" not in dumped
    assert "crafting" not in dumped
    assert "item_catalog" not in dumped
    assert "scaffold_automation" not in dumped
    assert "heavy_physics" not in dumped
    assert "combat" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "sol_payment" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "concern_missing", concern="")
    _refuses(conn, "concern_missing", concern=None)
    _refuses(conn, "concern_missing", concern=0)
    _refuses(conn, "concern_missing", concern=1)
    _refuses(conn, "concern_missing", concern=True)
    _refuses(conn, "concern_missing", concern=False)
    _refuses(conn, "concern_missing", concern=b"movement")
    _refuses(conn, "concern_missing", concern=_ConcernName(""))
    _refuses(conn, "concern_missing", concern=_ConcernName("movement"))
    _refuses(conn, "concern_missing", concern=_ConcernName("internal_economy"))
    _refuses(conn, "concern_missing", concern=_ConcernName("goal-subclass-print"))
    _refuses(conn, "concern_unknown", concern=" ")
    _refuses(conn, "concern_unknown", concern=" movement")
    _refuses(conn, "concern_unknown", concern="MOVEMENT")
    _refuses(conn, "concern_unknown", concern="sol_payment")
    _refuses(conn, "concern_unknown", concern="weather")
    _refuses(conn, "concern_unknown", concern="goal-secret")
    _refuses(conn, "concern_unknown", concern="goal-unstored")
    for concern in NOT_CORE:
        _refuses(conn, "not_core", concern=concern)


def test_a_concern_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _tables(conn) == ["live_skeleton_goal"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_skeleton_goal)")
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
    assert _rows(conn) == [PAIR]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    explicit = live.store_skeleton_goal(conn, concern="movement")
    _claim(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_the_concerns_are_different_rows() -> None:
    conn = _private()
    for concern in (
        "movement",
        "room_building",
        "portal_edge",
        "skeleton_scene",
    ):
        seen = _store(conn, concern=concern)
        _claim(seen, concern)
        again = _store(conn, concern=concern)
        _claim(again, concern)
    assert _rows(conn) == [_row(concern) for concern in CONCERNS]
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
    original = live.check_skeleton_goal
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_skeleton_goal = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_goal = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_skeleton_goal_writes_nothing() -> None:
    original = live.check_skeleton_goal
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "skeleton_core"
        return result

    live.check_skeleton_goal = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_goal = original
    assert created["kind"] == "skeleton_core"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    created_conn = _private()
    created = _store(created_conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(created_conn) == [PAIR]


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_skeleton_goal
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_skeleton_goal = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_goal = original
    assert "stored" not in created
    _claim(created)
    assert _rows(conn) == [PAIR]


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_skeleton_goal
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_skeleton_goal = noisy
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_goal = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_still_records_the_row() -> None:
    original = live.check_skeleton_goal
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("readable", None)
        return result

    live.check_skeleton_goal = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_goal = original
    assert "readable" not in created
    _claim(created)
    assert _rows(conn) == [PAIR]


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_skeleton_goal
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_skeleton_goal = noisy
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_goal = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_skeleton_goal

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_skeleton_goal = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_skeleton_goal = original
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
        result["kind"] = _KindName("skeleton_goal")

    _swap(conn, marked)


def test_a_kind_subclass_that_is_not_the_goal_writes_nothing() -> None:
    original = live.check_skeleton_goal
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("skeleton_core")
        return result

    live.check_skeleton_goal = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_goal = original
    assert created["kind"] == "skeleton_core"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_concern_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["concern"]

    _swap(conn, missing)


def test_an_empty_concern_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["concern"] = ""

    _swap(conn, empty)


def test_a_concern_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["concern"] = 1

    _swap(conn, marked)


def test_a_returned_concern_subclass_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["concern"] = _ConcernName("movement")

    _swap(conn, marked)


def test_a_string_subclass_concern_is_concern_missing() -> None:
    conn = _private()
    _refuses(conn, "concern_missing", concern=_ConcernName("movement"))
    assert _tables(conn) == []


def test_a_concern_outside_the_core_set_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["concern"] = "sol_payment"

    _swap(conn, marked)


def test_a_not_core_concern_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["concern"] = "crafting"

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
    original = live.check_skeleton_goal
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

    live.check_skeleton_goal = marked
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_goal = original
    assert created["holds_sol"] is False
    assert created["plugin_object_semantics"] is False
    assert created["concern"] == "movement"
    assert created["accepted"] is True
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "balance" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "internal_economy" not in dumped
    assert "goal-secret" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_skeleton_goal (
            kind, concern, accepted, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_concern_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PAIR)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    explicit = live.store_skeleton_goal(conn, concern="movement")
    _claim(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "skeleton_goal",
        "movement",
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
        "skeleton_goal",
        "movement",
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


def test_a_different_concern_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, concern="portal_edge")
    _claim(created, "portal_edge")
    again = _store(conn, concern="portal_edge")
    _claim(again, "portal_edge")
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_returned_concern_is_the_row() -> None:
    original = live.check_skeleton_goal
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["concern"] = "portal_edge"
        return result

    live.check_skeleton_goal = marked
    try:
        seen = _store(conn)
        _claim(seen, "portal_edge")
    finally:
        live.check_skeleton_goal = original
    assert _rows(conn) == [OTHER]
    _stays_off(_dump(conn))


def test_a_leaked_flag_stays_off_the_row() -> None:
    original = live.check_skeleton_goal
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "goal-secret"
        result["note"] = "goal-unstored"
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        return result

    live.check_skeleton_goal = leaked
    try:
        created = _store(conn)
        other = _store(conn, concern="portal_edge")
    finally:
        live.check_skeleton_goal = original
    assert created["concern"] == "movement"
    assert created["accepted"] is True
    assert other["concern"] == "portal_edge"
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "skeleton_goal" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_skeleton_goal SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_skeleton_goal")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_skeleton_goal(  # type: ignore[call-arg]
            conn,
            concern="movement",
            body="goal-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_skeleton_goal(  # type: ignore[call-arg]
            conn,
            concern="movement",
            holds_sol=True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("holds_sol")
    try:
        live.store_skeleton_goal(  # type: ignore[call-arg]
            conn,
            concern="movement",
            writes_balance=True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("writes_balance")
    try:
        live.store_skeleton_goal(  # type: ignore[call-arg]
            conn,
            concern="movement",
            routes_sol=True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("routes_sol")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_skeleton_goal(conn, "movement")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_skeleton_goal(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
