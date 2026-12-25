"""A plugin host summary is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_host_summary as live  # noqa: E402
import sprawl_plugin_host_summary as host_summary  # noqa: E402


class _Text(str):
    pass


_ITEMS = (
    "buffered event intake",
    "declared action execution",
    "explicit permissions",
    "inspect surfaces",
    "lifecycle and termination events",
    "plugin-local storage",
    "scoped signal subscriptions",
    "trust-tier visibility",
)


def _row(item: str = "scoped signal subscriptions") -> tuple[object, ...]:
    return (
        "plugin_host_summary",
        item,
        1,
        0,
        0,
        1,
        1,
    )


LINE = _row()
INTAKE = _row("buffered event intake")

_COLUMNS = """
    kind, item, narrow, adds_surface, future, accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-host-summary-")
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


def _named(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "item": "scoped signal subscriptions",
    }
    fields.update(overrides)
    return fields


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_host_summary(conn, **_named(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_host_summary
            ORDER BY item
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _save(conn, **overrides)
    except host_summary.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    item: str = "scoped signal subscriptions",
) -> None:
    assert result["kind"] == "plugin_host_summary"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert result["narrow"] is True
    assert result["adds_surface"] is False
    assert result["future"] is False
    assert result["joins"] is False
    assert result["item"] == item
    assert type(result["item"]) is str
    assert result["sections"] == "4-12"
    assert result["items"] == host_summary._ITEMS
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "carries_future" not in result
    assert "denies_narrow" not in result
    assert "summary-secret" not in repr(result)


def _stays_off(dumped: str) -> None:
    assert "summary-secret" not in dumped
    assert "joins" not in dumped
    assert "items" not in dumped
    assert "sections" not in dumped
    assert "4-12" not in dumped
    assert "carries_future" not in dumped
    assert "denies_narrow" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "stored" not in dumped
    assert "balance" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "fee" not in dumped
    assert "lamport" not in dumped
    assert "solana" not in dumped


def _with(
    conn: sqlite3.Connection,
    change,
    save=_save,
) -> dict[str, object]:
    original = live.check_plugin_host_summary

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_host_summary = wrapped
    try:
        return save(conn)
    finally:
        live.check_plugin_host_summary = original


def _mutate(conn: sqlite3.Connection, change, save=_save) -> None:
    original = live.check_plugin_host_summary

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_host_summary = wrapped
    try:
        try:
            save(conn)
        except host_summary.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_host_summary = original


def test_a_summary_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(conn)
    _reading(created)
    assert _rows(conn) == [LINE]
    assert _tables(conn) == ["live_plugin_host_summary"]
    _stays_off(_dump(conn))


def test_the_same_item_does_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn, adds_surface=False, carries_future=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_another_item_is_another_row() -> None:
    conn = _private()
    _save(conn)
    other = _save(conn, item="buffered event intake")
    _reading(other, item="buffered event intake")
    assert _rows(conn) == [INTAKE, LINE]


def test_each_line_records_the_check() -> None:
    conn = _private()
    for item in _ITEMS:
        seen = _save(conn, item=item)
        _reading(seen, item=item)
    assert _rows(conn) == [_row(item) for item in _ITEMS]
    assert len(_rows(conn)) == 8


def test_the_defaults_record_one_line() -> None:
    conn = _private()
    created = live.store_plugin_host_summary(
        conn,
        item="trust-tier visibility",
    )
    _reading(created, item="trust-tier visibility")
    assert _rows(conn) == [_row("trust-tier visibility")]


def test_a_bad_item_writes_nothing() -> None:
    _refuses(_private(), "bad_item", item="")
    _refuses(_private(), "bad_item", item="   ")
    _refuses(_private(), "bad_item", item=" scoped signal subscriptions")
    _refuses(_private(), "bad_item", item="scoped signal subscriptions ")
    _refuses(_private(), "bad_item", item="not-a-line ")
    _refuses(_private(), "bad_item", item=1)
    _refuses(_private(), "bad_item", item=None)
    _refuses(
        _private(),
        "bad_item",
        item=_Text("scoped signal subscriptions"),
    )
    _refuses(
        _private(),
        "bad_item",
        item=_Text("summary-secret"),
    )
    _refuses(_private(), "bad_item", item="", adds_surface=True)
    _refuses(
        _private(),
        "bad_item",
        item="   ",
        adds_surface="yes",
    )


def test_a_line_outside_the_eight_writes_nothing() -> None:
    _refuses(
        _private(),
        "not_in_summary",
        item="summary-secret",
        adds_surface=True,
    )
    _refuses(_private(), "not_in_summary", item="poa_reputation")
    _refuses(_private(), "not_in_summary", item="not-a-line")


def test_the_quiet_flags_are_checked_in_order() -> None:
    _refuses(
        _private(),
        "adds_surface",
        adds_surface="yes",
        carries_future=True,
    )
    _refuses(
        _private(),
        "does_not_add",
        adds_surface=True,
        carries_future=True,
    )
    _refuses(
        _private(),
        "carries_future",
        carries_future="yes",
        denies_narrow=True,
    )
    _refuses(
        _private(),
        "not_the_future",
        carries_future=True,
        denies_narrow=True,
    )
    _refuses(
        _private(),
        "denies_narrow",
        denies_narrow="yes",
        joins=True,
    )
    _refuses(
        _private(),
        "is_narrow",
        denies_narrow=True,
        joins=True,
    )
    _refuses(_private(), "joins", joins="yes", holds_sol=True)
    _refuses(_private(), "does_not_join", joins=True, holds_sol=True)
    _refuses(_private(), "holds_sol", holds_sol="yes")
    _refuses(_private(), "holds_sol", holds_sol=True)
    _refuses(
        _private(),
        "writes_balance",
        writes_balance="yes",
        routes_sol=True,
    )
    _refuses(_private(), "writes_balance", writes_balance=True)
    _refuses(_private(), "routes_sol", routes_sol="yes")
    _refuses(_private(), "routes_sol", routes_sol=True)


def test_item_has_no_default() -> None:
    conn = _private()
    try:
        live.store_plugin_host_summary(conn)
    except TypeError:
        pass
    else:
        raise AssertionError("item")
    assert _tables(conn) == []


def test_positional_arguments_are_refused() -> None:
    conn = _private()
    try:
        live.store_plugin_host_summary(conn, "scoped signal subscriptions")
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_plugin_id_is_not_this_store() -> None:
    conn = _private()
    try:
        live.store_plugin_host_summary(
            conn,
            item="scoped signal subscriptions",
            plugin_id="summary-secret",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("plugin_id")
    assert _tables(conn) == []


def test_a_deferral_field_is_not_this_store() -> None:
    conn = _private()
    try:
        live.store_plugin_host_summary(
            conn,
            item="scoped signal subscriptions",
            implements=False,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("implements")
    assert _tables(conn) == []


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("accepted", None))
    _reading(created)
    assert "accepted" not in created
    assert _rows(conn) == [LINE]


def test_a_false_accepted_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    _mutate(conn, lambda result: result.__setitem__("accepted", "yes"))
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.__setitem__("stored", _Text("no")))
    assert type(created["stored"]) is _Text
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    created = _with(conn, lambda result: result.__setitem__("stored", _Text("no")))
    assert type(created["stored"]) is _Text
    assert _dump(conn) == before


def test_a_true_stored_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("stored", True))
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("kind"))
    assert "kind" not in created
    assert _rows(conn) == [LINE]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_host_deferral"))
    _mutate(
        conn,
        lambda result: result.__setitem__("kind", _Text("plugin_host_summary")),
    )
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("other")))
    assert _tables(conn) == []


def test_a_missing_readable_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("readable"))
    assert "readable" not in created
    assert _rows(conn) == [LINE]


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", False))
    _mutate(conn, lambda result: result.__setitem__("readable", "yes"))
    assert _tables(conn) == []


def test_a_missing_item_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("item"))
    _mutate(conn, lambda result: result.__setitem__("item", ""))
    _mutate(conn, lambda result: result.__setitem__("item", "   "))
    _mutate(
        conn,
        lambda result: result.__setitem__("item", " scoped signal subscriptions"),
    )
    _mutate(conn, lambda result: result.__setitem__("item", "summary-secret"))
    _mutate(
        conn,
        lambda result: result.__setitem__(
            "item",
            _Text("scoped signal subscriptions"),
        ),
    )
    _mutate(conn, lambda result: result.__setitem__("item", 1))
    assert _tables(conn) == []


def test_a_missing_narrow_bit_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("narrow"))
    assert "narrow" not in created
    assert _rows(conn) == [LINE]


def test_a_false_narrow_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("narrow", False))
    _mutate(conn, lambda result: result.__setitem__("narrow", "yes"))
    assert _tables(conn) == []


def test_a_missing_adds_surface_bit_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("adds_surface"))
    assert "adds_surface" not in created
    assert _rows(conn) == [LINE]


def test_a_true_adds_surface_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("adds_surface", True))
    _mutate(conn, lambda result: result.__setitem__("adds_surface", "yes"))
    assert _tables(conn) == []


def test_a_missing_future_bit_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("future"))
    assert "future" not in created
    assert _rows(conn) == [LINE]


def test_a_true_future_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("future", True))
    _mutate(conn, lambda result: result.__setitem__("future", 1))
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_writes_nothing() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("holds_sol", True))
    _mutate(conn, lambda result: result.__setitem__("holds_sol", _Text("no")))
    _mutate(conn, lambda result: result.__setitem__("writes_balance", True))
    _mutate(conn, lambda result: result.__setitem__("routes_sol", True))
    _mutate(conn, lambda result: result.__setitem__("joins", True))
    _mutate(conn, lambda result: result.__setitem__("joins", _Text("no")))
    _mutate(conn, lambda result: result.__setitem__("balance", True))
    _mutate(conn, lambda result: result.__setitem__("internal_economy", True))
    _mutate(conn, lambda result: result.__setitem__("plugin_object_semantics", True))
    _mutate(conn, lambda result: result.__setitem__("fee", _Text("summary-secret")))
    _mutate(conn, lambda result: result.__setitem__("carries_future", True))
    _mutate(conn, lambda result: result.__setitem__("denies_narrow", True))
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["joins"] = False
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        result["carries_future"] = False
        result["denies_narrow"] = False

    created = _with(conn, marked)
    assert created["joins"] is False
    assert created["fee"] is False
    assert created["kind"] == "plugin_host_summary"
    assert _rows(conn) == [LINE]
    _stays_off(_dump(conn))


def test_a_missing_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("holds_sol")
        result.pop("writes_balance")
        result.pop("routes_sol")
        result.pop("stored")
        result.pop("joins")
        result.pop("items")
        result.pop("sections")

    created = _with(conn, dropped)
    assert "holds_sol" not in created
    assert "stored" not in created
    assert "joins" not in created
    assert "items" not in created
    assert "sections" not in created
    assert _rows(conn) == [LINE]


def test_the_catalog_stays_off_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["items"] = ("summary-secret",)
        result["sections"] = "summary-secret"

    created = _with(conn, marked)
    assert created["items"] == ("summary-secret",)
    assert created["sections"] == "summary-secret"
    assert _rows(conn) == [LINE]
    _stays_off(_dump(conn))


def test_a_different_narrow_bit_leaves_the_row() -> None:
    conn = _private()
    planted = list(LINE)
    planted[2] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_host_summary ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_adds_surface_bit_leaves_the_row() -> None:
    conn = _private()
    planted = list(LINE)
    planted[3] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_host_summary ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_future_bit_leaves_the_row() -> None:
    conn = _private()
    planted = list(LINE)
    planted[4] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_host_summary ({_COLUMNS})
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
        INSERT INTO live_plugin_host_summary ({_COLUMNS})
        VALUES ({', '.join('?' for _ in LINE)})
        """,
        LINE,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn, joins=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    _save(conn, item="buffered event intake")
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_host_summary SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_host_summary")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [INTAKE, LINE]
    _stays_off(_dump(conn))


def test_ensure_schema_creates_no_other_table() -> None:
    conn = _private()
    live.ensure_schema(conn)
    live.ensure_schema(conn)
    assert _tables(conn) == ["live_plugin_host_summary"]
    assert _rows(conn) == []
