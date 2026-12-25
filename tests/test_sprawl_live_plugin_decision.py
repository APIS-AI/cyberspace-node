"""A plugin decision is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_plugin_decision as decision  # noqa: E402
import sprawl_live_plugin_decision as live  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    plugin_id: str = "plugin-lamp",
    surface: str | None = "room",
    uses_existing: int = 1,
    plugin_owned_store: int = 1,
    inspectable_actions: int = 1,
    needs_kernel_persistence: int = 0,
    needs_kernel_enforcement: int = 0,
    normal_plugin: int = 1,
    kernel_proposal: int = 0,
    primitive: str | None = None,
) -> tuple[object, ...]:
    return (
        "plugin_decision",
        plugin_id,
        surface,
        uses_existing,
        plugin_owned_store,
        inspectable_actions,
        needs_kernel_persistence,
        needs_kernel_enforcement,
        normal_plugin,
        kernel_proposal,
        primitive,
        1,
        1,
    )


ROW = _row()
DOOR = _row(
    plugin_id="plugin-door",
    surface=None,
    uses_existing=0,
    plugin_owned_store=0,
    inspectable_actions=1,
    needs_kernel_persistence=1,
    normal_plugin=0,
    kernel_proposal=1,
    primitive="parcel_geometry",
)
SIGN = _row(
    plugin_id="plugin-sign",
    surface="object",
    plugin_owned_store=0,
    needs_kernel_persistence=1,
    normal_plugin=0,
    kernel_proposal=1,
    primitive="silence_clock",
)

_COLUMNS = """
    kind, plugin_id, surface, uses_existing, plugin_owned_store,
    inspectable_actions, needs_kernel_persistence, needs_kernel_enforcement,
    normal_plugin, kernel_proposal, primitive, accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-decision-")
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
        "plugin_id": "plugin-lamp",
        "uses_existing": True,
        "plugin_owned_store": True,
        "inspectable_actions": True,
        "needs_kernel_persistence": False,
        "needs_kernel_enforcement": False,
        "normal_plugin": True,
        "surface": "room",
    }
    fields.update(overrides)
    return fields


def _proposal(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "plugin_id": "plugin-door",
        "uses_existing": False,
        "plugin_owned_store": False,
        "inspectable_actions": True,
        "needs_kernel_persistence": True,
        "needs_kernel_enforcement": False,
        "normal_plugin": False,
        "primitive": "parcel_geometry",
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_decision(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_decision
            ORDER BY plugin_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except decision.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    plugin_id: str = "plugin-lamp",
    surface: str | None = "room",
    primitive: str | None = None,
    normal: bool = True,
) -> None:
    assert result["kind"] == "plugin_decision"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert result["plugin_id"] == plugin_id
    assert type(result["plugin_id"]) is str
    assert result["surface"] == surface
    assert result["primitive"] is primitive or result["primitive"] == primitive
    assert result["normal_plugin"] is normal
    assert result["kernel_proposal"] is (not normal)
    assert result["builds"] is False
    assert result["promotes"] is False
    assert result["joins"] is False
    assert result["installs"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    rendered = repr(result)
    assert "decision-secret" not in rendered
    assert "decision-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "decision-secret" not in dumped
    assert "decision-unstored" not in dumped
    assert "stored" not in dumped
    assert "builds" not in dumped
    assert "promotes" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "joins" not in dumped
    assert "installs" not in dumped
    assert "balance" not in dumped
    assert "fee" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped


def _with(
    conn: sqlite3.Connection,
    change,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_plugin_decision

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_decision = wrapped
    try:
        return _store(conn, **overrides)
    finally:
        live.check_plugin_decision = original


def _mutate(
    conn: sqlite3.Connection,
    change,
    **overrides: object,
) -> None:
    original = live.check_plugin_decision

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_decision = wrapped
    try:
        try:
            _store(conn, **overrides)
        except decision.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_decision = original


def test_a_decision_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _store(conn)
    _reading(created)
    assert created["uses_existing"] is True
    assert created["plugin_owned_store"] is True
    assert created["inspectable_actions"] is True
    assert created["needs_kernel_persistence"] is False
    assert created["needs_kernel_enforcement"] is False
    assert _rows(conn) == [ROW]
    assert _tables(conn) == ["live_plugin_decision"]
    _stays_off(_dump(conn))


def test_the_same_plugin_id_does_not_write_again() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, builds=False, promotes=False, holds_sol=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_another_plugin_id_is_another_row() -> None:
    conn = _private()
    _store(conn)
    other = live.store_plugin_decision(conn, **_proposal())
    _reading(
        other,
        plugin_id="plugin-door",
        surface=None,
        primitive="parcel_geometry",
        normal=False,
    )
    quiet = live.store_plugin_decision(
        conn,
        plugin_id="plugin-sign",
        uses_existing=True,
        plugin_owned_store=False,
        inspectable_actions=True,
        needs_kernel_persistence=True,
        needs_kernel_enforcement=False,
        normal_plugin=False,
        surface="object",
        primitive="silence_clock",
    )
    _reading(
        quiet,
        plugin_id="plugin-sign",
        surface="object",
        primitive="silence_clock",
        normal=False,
    )
    assert _rows(conn) == [DOOR, ROW, SIGN]


def test_the_check_defaults_still_record_the_row() -> None:
    conn = _private()
    created = live.store_plugin_decision(
        conn,
        plugin_id="plugin-lamp",
        uses_existing=True,
        plugin_owned_store=True,
        inspectable_actions=True,
        needs_kernel_persistence=False,
        needs_kernel_enforcement=False,
        normal_plugin=True,
        surface="room",
    )
    _reading(created)
    assert created["primitive"] is None
    assert created["builds"] is False
    assert created["promotes"] is False
    assert _rows(conn) == [ROW]


def test_an_empty_plugin_id_is_checked_before_the_surface() -> None:
    conn = _private()
    _refuses(conn, "plugin_id_missing", plugin_id="", surface="")
    _refuses(conn, "plugin_id_missing", plugin_id=_Text("plugin-lamp"))


def test_a_bool_is_checked_before_the_surface() -> None:
    conn = _private()
    _refuses(conn, "uses_existing", uses_existing="yes", surface="")
    _refuses(conn, "plugin_owned_store", plugin_owned_store="yes")
    _refuses(conn, "inspectable_actions", inspectable_actions="yes")
    _refuses(conn, "needs_kernel_persistence", needs_kernel_persistence="yes")
    _refuses(conn, "needs_kernel_enforcement", needs_kernel_enforcement="yes")
    _refuses(conn, "normal_plugin", normal_plugin="yes")


def test_a_normal_plugin_that_also_needs_the_kernel_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "already_a_plugin", needs_kernel_persistence=True)
    _refuses(conn, "normal_plugin", normal_plugin=False)
    _refuses(conn, "no_primitive", primitive="parcel_geometry")
    _refuses(conn, "bad_surface", surface="")
    _refuses(conn, "bad_surface", surface=_Text("room"))
    _refuses(conn, "bad_surface", surface="parcel")


def test_a_proposal_that_is_not_a_kernel_need_writes_nothing() -> None:
    conn = _private()
    _refuses(
        conn,
        "reason_missing",
        uses_existing=False,
        plugin_owned_store=False,
        inspectable_actions=False,
        normal_plugin=False,
        surface=None,
        primitive="parcel_geometry",
    )
    _refuses(
        conn,
        "store_already_owned",
        uses_existing=False,
        plugin_owned_store=True,
        needs_kernel_persistence=True,
        normal_plugin=False,
        surface=None,
        primitive="parcel_geometry",
    )
    _refuses(
        conn,
        "not_just_a_plugin",
        uses_existing=False,
        plugin_owned_store=False,
        needs_kernel_persistence=True,
        normal_plugin=True,
        surface=None,
        primitive="parcel_geometry",
    )
    _refuses(
        conn,
        "not_existing",
        uses_existing=False,
        plugin_owned_store=False,
        needs_kernel_persistence=True,
        normal_plugin=False,
        surface="room",
        primitive="parcel_geometry",
    )
    _refuses(
        conn,
        "primitive_missing",
        uses_existing=False,
        plugin_owned_store=False,
        needs_kernel_persistence=True,
        normal_plugin=False,
        surface=None,
        primitive="",
    )
    _refuses(
        conn,
        "existing_surface",
        uses_existing=False,
        plugin_owned_store=False,
        needs_kernel_persistence=True,
        normal_plugin=False,
        surface=None,
        primitive="room",
    )
    _refuses(
        conn,
        "not_just_a_plugin",
        uses_existing=False,
        plugin_owned_store=False,
        needs_kernel_persistence=True,
        normal_plugin=False,
        surface=None,
        primitive="just a plugin",
    )
    _refuses(
        conn,
        "bad_surface",
        uses_existing=True,
        plugin_owned_store=False,
        needs_kernel_persistence=True,
        normal_plugin=False,
        surface="parcel",
        primitive="silence_clock",
    )


def test_a_build_or_a_grant_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "builds", builds="no")
    _refuses(conn, "does_not_build", builds=True)
    _refuses(conn, "does_not_promote", promotes=True)
    _refuses(conn, "does_not_join", joins=True)
    _refuses(conn, "does_not_install", installs=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_missing_fixed_field_records_the_defaults() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        for field in (
            "kind",
            "readable",
            "stored",
            "accepted",
            "builds",
            "promotes",
            "joins",
            "installs",
            "holds_sol",
            "writes_balance",
            "routes_sol",
        ):
            result.pop(field, None)

    created = _with(conn, drop)
    _reading(created)
    assert _rows(conn) == [ROW]


def test_a_missing_surface_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("surface"))
    assert _tables(conn) == []


def test_a_missing_primitive_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("primitive"))
    assert _tables(conn) == []


def test_a_missing_decision_bool_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("uses_existing"))
    _mutate(conn, lambda result: result.pop("kernel_proposal"))
    _mutate(conn, lambda result: result.pop("normal_plugin"))
    assert _tables(conn) == []


def test_a_returned_surface_that_is_not_plain_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("surface", ""))
    _mutate(conn, lambda result: result.__setitem__("surface", _Text("room")))
    _mutate(conn, lambda result: result.__setitem__("surface", "parcel"))
    assert _tables(conn) == []


def test_a_returned_primitive_that_is_not_plain_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("primitive", ""))
    _mutate(conn, lambda result: result.__setitem__("primitive", "room"))
    _mutate(conn, lambda result: result.__setitem__("primitive", "plugin"))
    _mutate(conn, lambda result: result.__setitem__("primitive", "just_a_plugin"))
    _mutate(
        conn,
        lambda result: result.__setitem__("primitive", _Text("parcel_geometry")),
    )
    assert _tables(conn) == []


def test_a_decision_bool_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("uses_existing", 1))
    _mutate(conn, lambda result: result.__setitem__("normal_plugin", _Text("1")))
    assert _tables(conn) == []


def test_a_kind_that_is_not_plugin_decision_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_transport"))
    assert _tables(conn) == []


def test_a_kind_subclass_of_plugin_decision_is_history_rewrite() -> None:
    conn = _private()
    _mutate(
        conn,
        lambda result: result.__setitem__("kind", _Text("plugin_decision")),
    )
    assert _tables(conn) == []


def test_a_kind_subclass_of_another_word_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("other")))
    assert _tables(conn) == []


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", False))
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", 1))
    assert _tables(conn) == []


def test_a_stored_bit_that_is_true_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("stored", True))
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("decision-unstored")

    created = _with(conn, named)
    assert created["stored"] == "decision-unstored"
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("builds", True))
    _mutate(conn, lambda result: result.__setitem__("fee", _Text("decision-secret")))
    _mutate(conn, lambda result: result.__setitem__("balance", True))
    _mutate(conn, lambda result: result.__setitem__("promotes", _Text("no")))
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False

    created = _with(conn, marked)
    assert created["balance"] is False
    assert created["fee"] is False
    assert _rows(conn) == [ROW]
    _stays_off(_dump(conn))


def test_a_false_accepted_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    assert _tables(conn) == []


def test_a_planted_different_surface_leaves_the_row() -> None:
    conn = _private()
    planted = list(ROW)
    planted[2] = "object"
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_decision ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_same_planted_key_does_not_write_again() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_decision ({_COLUMNS})
        VALUES ({', '.join('?' for _ in ROW)})
        """,
        ROW,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ROW)
    planted[11] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_decision ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_surface_for_the_same_plugin_leaves_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)

    def renamed(result: dict[str, object]) -> None:
        result["surface"] = "channel"

    _mutate(conn, renamed)
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_decision SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_decision")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
