"""A skeleton plugin-boundary feature is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_skeleton_plugin_boundary as live  # noqa: E402
import sprawl_skeleton_plugin_boundary as boundary  # noqa: E402


class _FeatureName(str):
    pass


class _KindName(str):
    pass


class _LayerName(str):
    pass


COLUMNS = [
    "kind",
    "feature",
    "layer",
    "accepted",
    "readable",
]

FEATURES = (
    ("advanced_physics", "plugin"),
    ("building_helper", "plugin"),
    ("building_ux", "plugin"),
    ("construction_assistant", "plugin"),
    ("crafting", "plugin"),
    ("game_logic", "plugin"),
    ("movement", "core"),
    ("pathing_assistant", "plugin"),
    ("permission", "core"),
    ("portal", "core"),
    ("room_automation", "plugin"),
    ("room_geometry", "core"),
    ("room_policy", "plugin"),
    ("scaffold", "plugin"),
    ("scene_annotation", "plugin"),
    ("scene_envelope", "core"),
    ("visual_theme", "plugin"),
)

ECONOMY = (
    "balance",
    "internal_economy",
    "economy",
    "commerce_balance",
    "core_commerce_balance",
    "core_balance",
    "writes_balance",
    "sol_balance",
)


def _row(
    feature: str = "scaffold",
    layer: str = "plugin",
) -> tuple:
    return (
        "skeleton_plugin_boundary",
        feature,
        layer,
        1,
        1,
    )


PAIR = _row()
OTHER = _row("movement", "core")


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-skeleton-plugin-boundary-")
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
    feature = overrides.get("feature", "scaffold")
    return live.store_skeleton_plugin_boundary(conn, feature=feature)


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, feature, layer, accepted, readable
            FROM live_skeleton_plugin_boundary
            ORDER BY feature
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except boundary.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(
    result: dict[str, object],
    feature: str = "scaffold",
    layer: str = "plugin",
) -> None:
    assert result == {
        "accepted": True,
        "layer": layer,
        "feature": feature,
    }
    assert type(result["feature"]) is str
    assert type(result["layer"]) is str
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
    assert "economy" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "boundary-secret" not in rendered
    assert "boundary-unstored" not in rendered
    assert "boundary-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "boundary-secret" not in dumped
    assert "boundary-unstored" not in dumped
    assert "boundary-subclass-print" not in dumped
    assert "feature_missing" not in dumped
    assert "feature_unknown" not in dumped
    assert "economy_refused" not in dumped
    assert "stays_plugin" not in dumped
    assert "logic_over_substrate" not in dumped
    assert "internal_economy" not in dumped
    assert "commerce_balance" not in dumped
    assert "core_commerce_balance" not in dumped
    assert "core_balance" not in dumped
    assert "sol_payment" not in dumped
    assert "sol_balance" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "combat" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "commerce_accounts" not in dumped
    assert "commerce_transfers" not in dumped
    assert "commerce_escrows" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "feature_missing", feature="")
    _refuses(conn, "feature_missing", feature=None)
    _refuses(conn, "feature_missing", feature=0)
    _refuses(conn, "feature_missing", feature=1)
    _refuses(conn, "feature_missing", feature=True)
    _refuses(conn, "feature_missing", feature=False)
    _refuses(conn, "feature_missing", feature=b"scaffold")
    _refuses(conn, "feature_missing", feature=_FeatureName(""))
    _refuses(conn, "feature_missing", feature=_FeatureName("scaffold"))
    _refuses(conn, "feature_missing", feature=_FeatureName("balance"))
    _refuses(conn, "feature_missing", feature=_FeatureName("boundary-subclass-print"))
    _refuses(conn, "feature_unknown", feature=" ")
    _refuses(conn, "feature_unknown", feature=" scaffold")
    _refuses(conn, "feature_unknown", feature="SCAFFOLD")
    _refuses(conn, "feature_unknown", feature="MOVEMENT")
    _refuses(conn, "feature_unknown", feature="combat")
    _refuses(conn, "feature_unknown", feature="sol_payment")
    _refuses(conn, "feature_unknown", feature="weather")
    _refuses(conn, "feature_unknown", feature="holds_sol")
    _refuses(conn, "feature_unknown", feature="boundary-secret")
    _refuses(conn, "feature_unknown", feature="boundary-unstored")
    _refuses(conn, "stays_plugin", feature="logic_over_substrate")
    for feature in ECONOMY:
        _refuses(conn, "economy_refused", feature=feature)


def test_a_feature_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _tables(conn) == ["live_skeleton_plugin_boundary"]
    names = [
        row[1]
        for row in conn.execute(
            "PRAGMA table_info(live_skeleton_plugin_boundary)"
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
    assert _rows(conn) == [PAIR]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    explicit = live.store_skeleton_plugin_boundary(conn, feature="scaffold")
    _claim(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_the_features_are_different_rows() -> None:
    conn = _private()
    for feature, layer in FEATURES:
        seen = _store(conn, feature=feature)
        _claim(seen, feature, layer)
        again = _store(conn, feature=feature)
        _claim(again, feature, layer)
    assert _rows(conn) == [_row(feature, layer) for feature, layer in FEATURES]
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
    original = live.check_skeleton_plugin_boundary
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_skeleton_plugin_boundary = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_plugin_boundary = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_the_boundary_writes_nothing() -> None:
    original = live.check_skeleton_plugin_boundary
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "skeleton_goal"
        return result

    live.check_skeleton_plugin_boundary = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_plugin_boundary = original
    assert created["kind"] == "skeleton_goal"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    created_conn = _private()
    created = _store(created_conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(created_conn) == [PAIR]


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_skeleton_plugin_boundary
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_skeleton_plugin_boundary = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_plugin_boundary = original
    assert "stored" not in created
    _claim(created)
    assert _rows(conn) == [PAIR]


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_skeleton_plugin_boundary
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_skeleton_plugin_boundary = noisy
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_plugin_boundary = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_still_records_the_row() -> None:
    original = live.check_skeleton_plugin_boundary
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("readable", None)
        return result

    live.check_skeleton_plugin_boundary = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_plugin_boundary = original
    assert "readable" not in created
    _claim(created)
    assert _rows(conn) == [PAIR]


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_skeleton_plugin_boundary
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_skeleton_plugin_boundary = noisy
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_plugin_boundary = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_skeleton_plugin_boundary

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_skeleton_plugin_boundary = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_skeleton_plugin_boundary = original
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
        result["kind"] = _KindName("skeleton_plugin_boundary")

    _swap(conn, marked)


def test_a_kind_subclass_that_is_not_the_boundary_writes_nothing() -> None:
    original = live.check_skeleton_plugin_boundary
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("skeleton_goal")
        return result

    live.check_skeleton_plugin_boundary = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_plugin_boundary = original
    assert created["kind"] == "skeleton_goal"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_feature_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["feature"]

    _swap(conn, missing)


def test_an_empty_feature_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["feature"] = ""

    _swap(conn, empty)


def test_a_feature_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["feature"] = 1

    _swap(conn, marked)


def test_a_returned_feature_subclass_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["feature"] = _FeatureName("scaffold")

    _swap(conn, marked)


def test_a_string_subclass_feature_is_feature_missing() -> None:
    conn = _private()
    _refuses(conn, "feature_missing", feature=_FeatureName("scaffold"))
    assert _tables(conn) == []


def test_a_feature_outside_the_known_set_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["feature"] = "sol_payment"

    _swap(conn, marked)


def test_logic_over_substrate_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["feature"] = "logic_over_substrate"
        result["layer"] = "plugin"

    _swap(conn, marked)


def test_a_missing_layer_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["layer"]

    _swap(conn, missing)


def test_an_empty_layer_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["layer"] = ""

    _swap(conn, empty)


def test_a_layer_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["layer"] = 1

    _swap(conn, marked)


def test_a_returned_layer_subclass_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["layer"] = _LayerName("plugin")

    _swap(conn, marked)


def test_a_layer_that_does_not_match_the_feature_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["layer"] = "core"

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
        "economy",
        "commerce_balance",
        "core_commerce_balance",
        "core_balance",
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
    original = live.check_skeleton_plugin_boundary
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["economy"] = False
        return result

    live.check_skeleton_plugin_boundary = marked
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_plugin_boundary = original
    assert created["holds_sol"] is False
    assert created["economy"] is False
    assert created["feature"] == "scaffold"
    assert created["layer"] == "plugin"
    assert created["accepted"] is True
    assert _rows(conn) == [PAIR]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "internal_economy" not in dumped
    assert "boundary-secret" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_skeleton_plugin_boundary (
            kind, feature, layer, accepted, readable
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_feature_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, PAIR)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    explicit = live.store_skeleton_plugin_boundary(conn, feature="scaffold")
    _claim(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PAIR]
    _stays_off(before)


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "skeleton_plugin_boundary",
        "scaffold",
        "plugin",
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
        "skeleton_plugin_boundary",
        "scaffold",
        "plugin",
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


def test_a_planted_layer_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "skeleton_plugin_boundary",
        "scaffold",
        "core",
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


def test_a_different_feature_is_another_row() -> None:
    conn = _private()
    _plant(conn, PAIR)
    created = _store(conn, feature="movement")
    _claim(created, "movement", "core")
    again = _store(conn, feature="movement")
    _claim(again, "movement", "core")
    assert _rows(conn) == [OTHER, PAIR]
    _stays_off(_dump(conn))


def test_a_returned_feature_is_the_row() -> None:
    original = live.check_skeleton_plugin_boundary
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(feature="movement")
        return result

    live.check_skeleton_plugin_boundary = marked
    try:
        seen = _store(conn)
        _claim(seen, "movement", "core")
    finally:
        live.check_skeleton_plugin_boundary = original
    assert _rows(conn) == [OTHER]
    _stays_off(_dump(conn))


def test_a_leaked_flag_stays_off_the_row() -> None:
    original = live.check_skeleton_plugin_boundary
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "boundary-secret"
        result["note"] = "boundary-unstored"
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["economy"] = False
        return result

    live.check_skeleton_plugin_boundary = leaked
    try:
        created = _store(conn)
        other = _store(conn, feature="movement")
    finally:
        live.check_skeleton_plugin_boundary = original
    assert created["feature"] == "scaffold"
    assert created["layer"] == "plugin"
    assert created["accepted"] is True
    assert other["feature"] == "movement"
    assert other["layer"] == "core"
    assert _rows(conn) == [OTHER, PAIR]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "skeleton_plugin_boundary" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute(
            "UPDATE live_skeleton_plugin_boundary SET readable = 0"
        )
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_skeleton_plugin_boundary")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [PAIR]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_skeleton_plugin_boundary(  # type: ignore[call-arg]
            conn,
            feature="scaffold",
            body="boundary-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_skeleton_plugin_boundary(  # type: ignore[call-arg]
            conn,
            feature="scaffold",
            holds_sol=True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("holds_sol")
    try:
        live.store_skeleton_plugin_boundary(  # type: ignore[call-arg]
            conn,
            feature="scaffold",
            writes_balance=True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("writes_balance")
    try:
        live.store_skeleton_plugin_boundary(  # type: ignore[call-arg]
            conn,
            feature="scaffold",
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
        live.store_skeleton_plugin_boundary(conn, "scaffold")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_skeleton_plugin_boundary(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
