"""A skeleton scene is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_skeleton_scene as live  # noqa: E402
import sprawl_skeleton_scene as scene  # noqa: E402


class _Text(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "form",
    "accepted",
    "readable",
]

PRESENCE = (
    "has_room",
    "has_participants",
    "has_portals",
    "has_objects",
    "has_occupancy",
)

FORMS = ("counts", "summary", "changed_items", "transition")

COUNTS = (
    "skeleton_scene",
    "counts",
    1,
    1,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-skeleton-scene-")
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
        "has_room": True,
        "has_participants": True,
        "has_portals": True,
        "has_objects": True,
        "has_occupancy": True,
        "form": "counts",
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_skeleton_scene(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, form, accepted, readable
            FROM live_skeleton_scene
            ORDER BY form
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except scene.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(result: dict[str, object], form: str = "counts") -> None:
    assert result == {
        "accepted": True,
        "form": form,
    }
    assert type(result["form"]) is str
    assert type(result["accepted"]) is bool
    assert result["accepted"] is True
    assert "kind" not in result
    assert "has_room" not in result
    assert "has_participants" not in result
    assert "has_portals" not in result
    assert "has_objects" not in result
    assert "has_occupancy" not in result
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
    assert "scene-secret" not in rendered
    assert "scene-unstored" not in rendered
    assert "scene-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "scene-secret" not in dumped
    assert "scene-unstored" not in dumped
    assert "scene-subclass-print" not in dumped
    assert "scene_incomplete" not in dumped
    assert "raw_dump" not in dumped
    assert "render_state" not in dumped
    assert "plugin_meaning" not in dumped
    assert "form_unknown" not in dumped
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
    assert "has_room" not in dumped
    assert "has_participants" not in dumped
    assert "has_portals" not in dumped
    assert "has_objects" not in dumped
    assert "has_occupancy" not in dumped
    assert "fee" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    for flag in PRESENCE:
        for value in (False, 0, 1, None, "true", _Text("scene-subclass-print")):
            _refuses(conn, "scene_incomplete", **{flag: value, "form": "raw_dump"})
    _refuses(conn, "raw_dump", form="raw_dump")
    _refuses(conn, "raw_dump", form=_Text("raw_dump"))
    _refuses(conn, "render_state", form="render_state")
    _refuses(conn, "render_state", form=_Text("render_state"))
    _refuses(conn, "plugin_meaning", form="plugin_meaning")
    _refuses(conn, "plugin_meaning", form=_Text("plugin_meaning"))
    _refuses(conn, "form_unknown", form="")
    _refuses(conn, "form_unknown", form=_Text(""))
    _refuses(conn, "form_unknown", form=" ")
    _refuses(conn, "form_unknown", form="COUNTS")
    _refuses(conn, "form_unknown", form="counts ")
    _refuses(conn, "form_unknown", form="snapshot")
    _refuses(conn, "form_unknown", form="scene-secret")
    _refuses(conn, "form_unknown", form=None)
    _refuses(conn, "form_unknown", form=0)
    _refuses(conn, "form_unknown", form=True)
    _refuses(conn, "form_unknown", form=b"counts")
    _refuses(conn, "history_rewrite", form=_Text("counts"))
    _refuses(conn, "history_rewrite", form=_Text("summary"))
    _refuses(conn, "history_rewrite", form=_Text("changed_items"))
    _refuses(conn, "history_rewrite", form=_Text("transition"))


def test_a_scene_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _rows(conn) == [COUNTS]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [COUNTS]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_skeleton_scene)")
    ]
    assert columns == COLUMNS
    _stays_off(before)
    assert _tables(conn) == ["live_skeleton_scene"]


def test_each_form_is_another_row() -> None:
    conn = _private()
    seen = []
    for form in FORMS:
        created = _store(conn, form=form)
        _claim(created, form)
        seen.append(("skeleton_scene", form, 1, 1))
        again = _store(conn, form=form)
        _claim(again, form)
    assert _rows(conn) == sorted(seen)
    before = _dump(conn)
    changes = conn.total_changes
    for form in FORMS:
        _store(conn, form=form)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_presence_subclass_is_scene_incomplete() -> None:
    conn = _private()
    for flag in PRESENCE:
        _refuses(
            conn,
            "scene_incomplete",
            **{flag: _Text("scene-subclass-print")},
        )
    assert _tables(conn) == []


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
    assert _rows(conn) == [COUNTS]


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_skeleton_scene
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_skeleton_scene = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_scene = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_skeleton_scene_writes_nothing() -> None:
    original = live.check_skeleton_scene
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "skeleton_goal"
        return result

    live.check_skeleton_scene = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_scene = original
    assert created["kind"] == "skeleton_goal"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(conn) == [COUNTS]


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_skeleton_scene
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_skeleton_scene = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_scene = original
    assert "stored" not in created
    _claim(created)
    assert _rows(conn) == [COUNTS]


def test_a_stored_bit_that_is_false_still_records_the_row() -> None:
    original = live.check_skeleton_scene
    conn = _private()

    def clear(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = False
        return result

    live.check_skeleton_scene = clear
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_scene = original
    assert created["stored"] is False
    assert created["form"] == "counts"
    assert created["accepted"] is True
    assert _rows(conn) == [COUNTS]


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_skeleton_scene
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_skeleton_scene = noisy
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_scene = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_still_records_the_row() -> None:
    original = live.check_skeleton_scene
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("readable", None)
        return result

    live.check_skeleton_scene = missing
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_scene = original
    assert "readable" not in created
    _claim(created)
    assert _rows(conn) == [COUNTS]


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_skeleton_scene
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_skeleton_scene = noisy
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_scene = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_skeleton_scene

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_skeleton_scene = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_skeleton_scene = original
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

    def named(result: dict[str, object]) -> None:
        result["kind"] = _KindName("skeleton_scene")

    _swap(conn, named)


def test_a_kind_subclass_that_is_not_the_scene_writes_nothing() -> None:
    original = live.check_skeleton_scene
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("skeleton_goal")
        return result

    live.check_skeleton_scene = other
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_scene = original
    assert created["kind"] == "skeleton_goal"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_form_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("form", None)

    _swap(conn, dropped)


def test_an_empty_form_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["form"] = ""

    _swap(conn, empty)


def test_a_form_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def number(result: dict[str, object]) -> None:
        result["form"] = 1

    _swap(conn, number)


def test_a_returned_form_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["form"] = _Text("counts")

    _swap(conn, named)


def test_a_form_outside_the_set_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["form"] = "snapshot"

    _swap(conn, other)


def test_a_missing_accepted_bit_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    _swap(conn, dropped)


def test_a_false_accepted_bit_is_history_rewrite() -> None:
    conn = _private()

    def denied(result: dict[str, object]) -> None:
        result["accepted"] = False

    _swap(conn, denied)


def test_an_accepted_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def number(result: dict[str, object]) -> None:
        result["accepted"] = 1

    _swap(conn, number)


def test_a_named_closed_flag_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    for name in (
        "has_room",
        "has_participants",
        "has_portals",
        "has_objects",
        "has_occupancy",
        "balance",
        "holds_sol",
        "writes_balance",
        "routes_sol",
        "internal_economy",
        "plugin_object_semantics",
        "fee",
    ):

        def present(result: dict[str, object], flag: str = name) -> None:
            result[flag] = True

        _swap(conn, present)


def test_a_presence_string_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["has_room"] = "scene-secret"

    _swap(conn, named)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["holds_sol"] = 0

    _swap(conn, noisy)


def test_a_closed_flag_subclass_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["fee"] = _Text("scene-subclass-print")

    _swap(conn, named)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_skeleton_scene
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["has_room"] = False
        result["has_participants"] = False
        result["has_portals"] = False
        result["has_objects"] = False
        result["has_occupancy"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        result["fee"] = False
        return result

    live.check_skeleton_scene = marked
    try:
        created = _store(conn)
    finally:
        live.check_skeleton_scene = original
    assert created["has_room"] is False
    assert created["holds_sol"] is False
    assert created["fee"] is False
    assert created["form"] == "counts"
    assert created["accepted"] is True
    assert _rows(conn) == [COUNTS]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "has_room" not in dumped
    assert "fee" not in dumped
    assert "scene-secret" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_skeleton_scene (
            kind, form, accepted, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_form_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, COUNTS)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    explicit = live.store_skeleton_scene(conn, **_fields())
    _claim(explicit)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [COUNTS]
    _stays_off(before)


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = (
        "skeleton_scene",
        "counts",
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
        "skeleton_scene",
        "counts",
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
    original = live.check_skeleton_scene
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "scene-secret"
        result["note"] = "scene-unstored"
        result["has_room"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        result["fee"] = False
        return result

    live.check_skeleton_scene = leaked
    try:
        created = _store(conn, form="summary")
        other = _store(conn, form="transition")
    finally:
        live.check_skeleton_scene = original
    assert created["form"] == "summary"
    assert created["accepted"] is True
    assert other["form"] == "transition"
    assert _rows(conn) == [
        ("skeleton_scene", "summary", 1, 1),
        ("skeleton_scene", "transition", 1, 1),
    ]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "skeleton_scene" in dumped


def test_a_rewritten_result_after_a_row_leaves_the_row() -> None:
    original = live.check_skeleton_scene
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes

    def denied(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepted"] = False
        result["fee"] = "scene-secret"
        return result

    live.check_skeleton_scene = denied
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_skeleton_scene = original
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [COUNTS]
    _stays_off(before)


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_skeleton_scene SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_skeleton_scene")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [COUNTS]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_skeleton_scene(  # type: ignore[call-arg]
            conn,
            **_fields(body="scene-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_skeleton_scene(  # type: ignore[call-arg]
            conn,
            **_fields(holds_sol=True),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("holds_sol")
    try:
        live.store_skeleton_scene(  # type: ignore[call-arg]
            conn,
            **_fields(fee="1"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("fee")
    try:
        live.store_skeleton_scene(  # type: ignore[call-arg]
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
        live.store_skeleton_scene(  # type: ignore[misc]
            conn,
            True,
            True,
            True,
            True,
            True,
            "counts",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_skeleton_scene(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
