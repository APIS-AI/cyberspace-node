"""A skeleton core truth is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_skeleton_core as live  # noqa: E402
import sprawl_skeleton_core as core  # noqa: E402


class _TruthName(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "truth",
    "accepted",
    "readable",
]

TRUTHS = (
    "absolute_position",
    "boundary_traversal",
    "movement_decision",
    "overlap_rejection",
    "portal_placement",
    "portal_traversal",
    "room_geometry",
    "room_resolution",
    "scene_envelope",
    "scene_inspection",
    "topology_event",
)


def _row(truth: str = "absolute_position") -> tuple:
    return (
        "skeleton_core",
        truth,
        1,
        1,
    )


PAIR = _row()
OTHER = _row("portal_traversal")


def _input(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "truth": "absolute_position",
        "deterministic": True,
        "agent_legible": True,
        "bounded": True,
        "permission_safe": True,
        "low_noise": True,
    }
    fields.update(overrides)
    return fields


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-skeleton-core-")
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
    return live.store_skeleton_core(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, truth, accepted, readable
            FROM live_skeleton_core
            ORDER BY truth
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except core.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(result: dict[str, object], truth: str = "absolute_position") -> None:
    assert result == {
        "accepted": True,
        "truth": truth,
    }
    assert type(result["truth"]) is str
    assert type(result["accepted"]) is bool
    assert result["accepted"] is True
    assert "kind" not in result
    assert "readable" not in result
    assert "stored" not in result
    assert "deterministic" not in result
    assert "agent_legible" not in result
    assert "bounded" not in result
    assert "permission_safe" not in result
    assert "low_noise" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "internal_economy" not in result
    assert "plugin_movement" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "core-secret" not in rendered
    assert "core-unstored" not in rendered
    assert "core-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "core-secret" not in dumped
    assert "core-unstored" not in dumped
    assert "core-subclass-print" not in dumped
    assert "deterministic" not in dumped
    assert "agent_legible" not in dumped
    assert "bounded" not in dumped
    assert "permission_safe" not in dumped
    assert "low_noise" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_movement" not in dumped
    assert "quality_missing" not in dumped
    assert "truth_unknown" not in dumped
    assert "truth_missing" not in dumped
    assert "economy_refused" not in dumped
    assert "portal_not_plugin" not in dumped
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
    _refuses(conn, "truth_missing", truth="")
    _refuses(conn, "truth_missing", truth="", deterministic=False)
    _refuses(conn, "truth_missing", truth=_TruthName(""))
    _refuses(conn, "truth_unknown", truth=None)
    _refuses(conn, "truth_unknown", truth=1)
    _refuses(conn, "truth_unknown", truth=True)
    _refuses(conn, "truth_unknown", truth=False)
    _refuses(conn, "truth_unknown", truth=b"absolute_position")
    _refuses(conn, "truth_unknown", truth=" ")
    _refuses(conn, "truth_unknown", truth=" absolute_position")
    _refuses(conn, "truth_unknown", truth="ABSOLUTE_POSITION")
    _refuses(conn, "truth_unknown", truth="weather")
    _refuses(conn, "truth_unknown", truth="weather", deterministic=False)
    _refuses(conn, "truth_unknown", truth=_TruthName("core-subclass-print"))
    _refuses(conn, "truth_unknown", truth=_TruthName(" "))
    _refuses(conn, "economy_refused", truth="internal_economy")
    _refuses(conn, "economy_refused", truth="balance")
    _refuses(conn, "economy_refused", truth="internal_economy", deterministic=False)
    _refuses(conn, "economy_refused", truth=_TruthName("balance"))
    _refuses(conn, "economy_refused", truth=_TruthName("internal_economy"))
    _refuses(conn, "portal_not_plugin", truth="plugin_movement")
    _refuses(conn, "portal_not_plugin", truth="plugin_movement", low_noise=False)
    _refuses(conn, "portal_not_plugin", truth=_TruthName("plugin_movement"))
    _refuses(conn, "quality_missing", deterministic=False)
    _refuses(conn, "quality_missing", agent_legible=False)
    _refuses(conn, "quality_missing", bounded=False)
    _refuses(conn, "quality_missing", permission_safe=False)
    _refuses(conn, "quality_missing", low_noise=False)
    _refuses(conn, "quality_missing", deterministic=0)
    _refuses(conn, "quality_missing", deterministic=None)
    _refuses(conn, "quality_missing", agent_legible="")
    _refuses(conn, "history_rewrite", truth=_TruthName("absolute_position"))
    _refuses(
        conn,
        "history_rewrite",
        truth=_TruthName("portal_traversal"),
    )


def test_a_truth_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _tables(conn) == ["live_skeleton_core"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_skeleton_core)")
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
    explicit = _store(
        conn,
        deterministic=True,
        agent_legible=True,
        bounded=True,
        permission_safe=True,
        low_noise=True,
    )
    _claim(explicit)
    omitted = live.store_skeleton_core(conn, truth="absolute_position")
    _claim(omitted)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_the_truths_are_different_rows() -> None:
    conn = _private()
    for truth in (
        "absolute_position",
        "room_resolution",
        "movement_decision",
        "room_geometry",
        "boundary_traversal",
        "overlap_rejection",
        "portal_placement",
        "portal_traversal",
        "scene_envelope",
        "scene_inspection",
        "topology_event",
    ):
        seen = _store(conn, truth=truth)
        _claim(seen, truth)
        again = _store(conn, truth=truth, deterministic=True, low_noise=True)
        _claim(again, truth)
    assert _rows(conn) == [_row(truth) for truth in TRUTHS]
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


def test_a_truthy_quality_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn, deterministic=1, agent_legible="core-secret")
    _claim(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        bounded="yes",
        permission_safe="core-unstored",
        low_noise=1,
    )
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_skeleton_core
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_skeleton_core = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_core = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_skeleton_core_writes_nothing() -> None:
    original = live.check_skeleton_core
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "skeleton_goal"
        return result

    live.check_skeleton_core = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_core = original
    assert created["kind"] == "skeleton_goal"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    created_conn = _private()
    created = _store(created_conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(created_conn) == [PAIR]


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_skeleton_core
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_skeleton_core = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_core = original
    assert "stored" not in created
    _claim(created)
    assert _rows(conn) == [PAIR]


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_skeleton_core
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_skeleton_core = noisy
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_core = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_still_records_the_row() -> None:
    original = live.check_skeleton_core
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("readable", None)
        return result

    live.check_skeleton_core = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_core = original
    assert "readable" not in created
    _claim(created)
    assert _rows(conn) == [PAIR]


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_skeleton_core
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_skeleton_core = noisy
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_core = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_skeleton_core

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_skeleton_core = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_skeleton_core = original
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
        result["kind"] = _KindName("skeleton_core")

    _swap(conn, marked)


def test_a_missing_truth_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["truth"]

    _swap(conn, missing)


def test_an_empty_truth_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["truth"] = ""

    _swap(conn, empty)


def test_a_truth_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["truth"] = 1

    _swap(conn, marked)


def test_a_returned_truth_subclass_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["truth"] = _TruthName("absolute_position")

    _swap(conn, marked)


def test_a_string_subclass_truth_is_history_rewrite() -> None:
    conn = _private()
    _refuses(conn, "history_rewrite", truth=_TruthName("absolute_position"))
    assert _tables(conn) == []


def test_a_truth_outside_the_owned_set_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["truth"] = "weather"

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


def test_a_named_input_on_the_result_is_history_rewrite() -> None:
    names = (
        "balance",
        "holds_sol",
        "writes_balance",
        "routes_sol",
        "internal_economy",
        "plugin_movement",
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


def test_a_false_quality_on_the_result_is_history_rewrite() -> None:
    for name in (
        "deterministic",
        "agent_legible",
        "bounded",
        "permission_safe",
        "low_noise",
    ):
        conn = _private()

        def marked(result: dict[str, object], flag: str = name) -> None:
            result[flag] = False

        _swap(conn, marked)


def test_a_quality_that_is_not_a_bool_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["deterministic"] = "core-secret"

    _swap(conn, noisy)


def test_a_missing_quality_still_records_the_row() -> None:
    original = live.check_skeleton_core
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        for name in (
            "deterministic",
            "agent_legible",
            "bounded",
            "permission_safe",
            "low_noise",
        ):
            result.pop(name, None)
        return result

    live.check_skeleton_core = missing
    try:
        created = _store(conn, deterministic=True)
    finally:
        live.check_skeleton_core = original
    assert "deterministic" not in created
    _claim(created)
    assert _rows(conn) == [PAIR]
    assert "deterministic" not in _dump(conn)


def test_a_true_quality_on_the_result_still_records_the_row() -> None:
    original = live.check_skeleton_core
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["deterministic"] = True
        result["agent_legible"] = True
        result["bounded"] = True
        result["permission_safe"] = True
        result["low_noise"] = True
        return result

    live.check_skeleton_core = marked
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_core = original
    assert created["deterministic"] is True
    assert created["low_noise"] is True
    assert created["truth"] == "absolute_position"
    assert created["accepted"] is True
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    assert "deterministic" not in dumped
    assert "agent_legible" not in dumped
    assert "bounded" not in dumped
    assert "permission_safe" not in dumped
    assert "low_noise" not in dumped


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_skeleton_core
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_movement"] = False
        return result

    live.check_skeleton_core = marked
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_core = original
    assert created["holds_sol"] is False
    assert created["plugin_movement"] is False
    assert created["truth"] == "absolute_position"
    assert created["accepted"] is True
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "balance" not in dumped
    assert "plugin_movement" not in dumped
    assert "internal_economy" not in dumped
    assert "core-secret" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_skeleton_core (
            kind, truth, accepted, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_truth_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PAIR)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, deterministic=True)
    _claim(again)
    omitted = live.store_skeleton_core(conn, truth="absolute_position")
    _claim(omitted)
    explicit = _store(conn, agent_legible=True, low_noise=True)
    _claim(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "skeleton_core",
        "absolute_position",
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
        "skeleton_core",
        "absolute_position",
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


def test_a_different_truth_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, truth="portal_traversal")
    _claim(created, "portal_traversal")
    again = _store(conn, truth="portal_traversal", deterministic=True)
    _claim(again, "portal_traversal")
    assert _rows(conn) == [PAIR, OTHER]
    _stays_off(_dump(conn))


def test_a_returned_truth_is_the_row() -> None:
    original = live.check_skeleton_core
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["truth"] = "portal_traversal"
        return result

    live.check_skeleton_core = marked
    try:
        seen = _store(conn)
        _claim(seen, "portal_traversal")
    finally:
        live.check_skeleton_core = original
    assert _rows(conn) == [OTHER]
    _stays_off(_dump(conn))


def test_a_leaked_flag_stays_off_the_row() -> None:
    original = live.check_skeleton_core
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "core-secret"
        result["note"] = "core-unstored"
        result["deterministic"] = True
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_movement"] = False
        return result

    live.check_skeleton_core = leaked
    try:
        created = _store(conn)
        other = _store(conn, truth="portal_traversal")
    finally:
        live.check_skeleton_core = original
    assert created["truth"] == "absolute_position"
    assert created["accepted"] is True
    assert other["truth"] == "portal_traversal"
    assert _rows(conn) == [PAIR, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "skeleton_core" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_skeleton_core SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_skeleton_core")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_skeleton_core(  # type: ignore[call-arg]
            conn,
            truth="absolute_position",
            body="core-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_skeleton_core(  # type: ignore[call-arg]
            conn,
            truth="absolute_position",
            holds_sol=True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("holds_sol")
    try:
        live.store_skeleton_core(  # type: ignore[call-arg]
            conn,
            truth="absolute_position",
            writes_balance=True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("writes_balance")
    try:
        live.store_skeleton_core(  # type: ignore[call-arg]
            conn,
            truth="absolute_position",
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
        live.store_skeleton_core(conn, "absolute_position")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_skeleton_core(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
