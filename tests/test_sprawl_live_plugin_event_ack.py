"""A plugin event ack is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_event_ack as live  # noqa: E402
import sprawl_plugin_event_ack as ack  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    plugin_id: str = "bouncer",
    event_id: str = "event-1",
) -> tuple[object, ...]:
    return (
        "plugin_event_ack",
        plugin_id,
        event_id,
        1,
        1,
        1,
        0,
        1,
        1,
    )


EVENT = _row()
OTHER = _row(event_id="event-2")
LAMP = _row(plugin_id="lamp")
QUIET = _row(plugin_id="door", event_id="event-9")
SPACE = _row(event_id=" ")

_COLUMNS = """
    kind, plugin_id, event_id, delivered, tolerates_duplicates,
    at_least_once, acked, accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-event-ack-")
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
        "plugin_id": "bouncer",
        "event_id": "event-1",
        "delivered": True,
        "tolerates_duplicates": True,
    }
    fields.update(overrides)
    return fields


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_event_ack(conn, **_named(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_event_ack
            ORDER BY plugin_id, event_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _save(conn, **overrides)
    except ack.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    plugin_id: str = "bouncer",
    event_id: str = "event-1",
) -> None:
    assert result["kind"] == "plugin_event_ack"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert "acks" not in result
    assert "rejects_duplicate" not in result
    assert "stores" not in result
    assert result["joins"] is False
    assert result["acked"] is False
    assert result["at_least_once"] is True
    assert result["tolerates_duplicates"] is True
    assert result["delivered"] is True
    assert result["plugin_id"] == plugin_id
    assert type(result["plugin_id"]) is str
    assert result["event_id"] == event_id
    assert type(result["event_id"]) is str
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    rendered = repr(result)
    assert "ack-secret" not in rendered
    assert "ack-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "ack-secret" not in dumped
    assert "ack-unstored" not in dumped
    assert "acks INTEGER" not in dumped
    assert "rejects_duplicate" not in dumped
    assert "joins" not in dumped
    assert "stores" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "stored" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "fee INTEGER" not in dumped
    assert ", fee " not in dumped


def _with(
    conn: sqlite3.Connection,
    change,
    save=_save,
) -> dict[str, object]:
    original = live.check_plugin_event_ack

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_event_ack = wrapped
    try:
        return save(conn)
    finally:
        live.check_plugin_event_ack = original


def _mutate(conn: sqlite3.Connection, change, save=_save) -> None:
    original = live.check_plugin_event_ack

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_event_ack = wrapped
    try:
        try:
            save(conn)
        except ack.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_event_ack = original


def test_an_ack_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(conn)
    _reading(created)
    assert _rows(conn) == [EVENT]
    assert _tables(conn) == ["live_plugin_event_ack"]
    _stays_off(_dump(conn))


def test_the_same_pair_does_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _stays_off(_dump(conn))


def test_another_event_and_another_plugin_are_other_rows() -> None:
    conn = _private()
    _save(conn)
    other = _save(conn, event_id="event-2")
    _reading(other, event_id="event-2")
    lamp = _save(conn, plugin_id="lamp")
    _reading(lamp, plugin_id="lamp")
    quiet = live.store_plugin_event_ack(
        conn,
        plugin_id="door",
        event_id="event-9",
        delivered=True,
        tolerates_duplicates=True,
    )
    _reading(quiet, plugin_id="door", event_id="event-9")
    space = _save(conn, event_id=" ")
    _reading(space, event_id=" ")
    assert space["event_id"] == " "
    assert _rows(conn) == [SPACE, EVENT, OTHER, QUIET, LAMP]
    _stays_off(_dump(conn))


def test_an_empty_plugin_id_is_checked_first() -> None:
    conn = _private()
    _refuses(conn, "plugin_id_missing", plugin_id="", event_id="")
    _refuses(conn, "plugin_id_missing", plugin_id=None, event_id=None)
    _refuses(conn, "plugin_id_missing", plugin_id=_Text("bouncer"))
    _refuses(conn, "plugin_id_missing", plugin_id="", delivered=False)


def test_an_empty_event_id_is_next() -> None:
    conn = _private()
    _refuses(conn, "event_id_missing", event_id="")
    _refuses(conn, "event_id_missing", event_id=None)
    _refuses(conn, "event_id_missing", event_id=_Text("event-1"))
    _refuses(conn, "event_id_missing", event_id="", delivered=False)


def test_a_flag_that_is_not_a_bool_is_checked_before_its_refusal() -> None:
    conn = _private()
    _refuses(
        conn,
        "delivered",
        delivered="yes",
        tolerates_duplicates=False,
    )
    _refuses(conn, "not_delivered", delivered=False)
    _refuses(
        conn,
        "tolerates_duplicates",
        tolerates_duplicates="yes",
        acks=True,
    )
    _refuses(conn, "tolerate_duplicates", tolerates_duplicates=False)
    _refuses(conn, "acks", acks="yes", rejects_duplicate=True)
    _refuses(conn, "does_not_ack", acks=True)
    _refuses(conn, "rejects_duplicate", rejects_duplicate="yes")
    _refuses(conn, "tolerate_duplicates", rejects_duplicate=True)
    _refuses(conn, "joins", joins="yes")
    _refuses(conn, "does_not_join", joins=True)
    _refuses(conn, "stores", stores="yes")
    _refuses(conn, "does_not_store", stores=True)
    _refuses(conn, "holds_sol", holds_sol="yes")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance="yes")
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol="yes")
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_missing_or_bad_plugin_id_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("plugin_id"))
    _mutate(conn, lambda result: result.__setitem__("plugin_id", ""))
    _mutate(conn, lambda result: result.__setitem__("plugin_id", _Text("bouncer")))
    _mutate(conn, lambda result: result.__setitem__("plugin_id", 1))
    assert _tables(conn) == []


def test_a_missing_or_bad_event_id_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("event_id"))
    _mutate(conn, lambda result: result.__setitem__("event_id", ""))
    _mutate(conn, lambda result: result.__setitem__("event_id", _Text("event-1")))
    _mutate(conn, lambda result: result.__setitem__("event_id", 1))
    assert _tables(conn) == []


def test_a_true_bit_that_is_not_true_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("delivered", False))
    _mutate(conn, lambda result: result.__setitem__("delivered", 1))
    _mutate(conn, lambda result: result.__setitem__("delivered", _Text("yes")))
    _mutate(conn, lambda result: result.__setitem__("tolerates_duplicates", False))
    _mutate(conn, lambda result: result.__setitem__("tolerates_duplicates", "yes"))
    _mutate(conn, lambda result: result.__setitem__("at_least_once", False))
    _mutate(conn, lambda result: result.__setitem__("at_least_once", 1))
    assert _tables(conn) == []


def test_a_false_bit_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("acked", True))
    _mutate(conn, lambda result: result.__setitem__("acked", 0))
    _mutate(conn, lambda result: result.__setitem__("acked", _Text("no")))
    assert _tables(conn) == []


def test_a_missing_bit_records_the_row_default() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("delivered")
        result.pop("tolerates_duplicates")
        result.pop("at_least_once")
        result.pop("acked")

    created = _with(conn, dropped)
    assert "delivered" not in created
    assert "tolerates_duplicates" not in created
    assert "at_least_once" not in created
    assert "acked" not in created
    assert _rows(conn) == [EVENT]


def test_a_kind_that_is_not_plugin_event_ack_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_action_execute"))
    assert _tables(conn) == []


def test_a_kind_subclass_of_plugin_event_ack_is_history_rewrite() -> None:
    conn = _private()
    _mutate(
        conn,
        lambda result: result.__setitem__("kind", _Text("plugin_event_ack")),
    )
    assert _tables(conn) == []


def test_a_kind_subclass_of_another_word_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("other")))
    assert _tables(conn) == []


def test_a_missing_kind_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("kind"))
    assert "kind" not in created
    assert _rows(conn) == [EVENT]


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", False))
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", 1))
    assert _tables(conn) == []


def test_a_missing_readable_bit_records_true() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("readable"))
    assert "readable" not in created
    assert _rows(conn) == [EVENT]


def test_a_stored_bit_that_is_true_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("stored", True))
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("ack-unstored")

    created = _with(conn, named)
    assert created["stored"] == "ack-unstored"
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("joins", True))
    _mutate(conn, lambda result: result.__setitem__("acks", True))
    _mutate(conn, lambda result: result.__setitem__("rejects_duplicate", True))
    _mutate(conn, lambda result: result.__setitem__("stores", True))
    _mutate(conn, lambda result: result.__setitem__("holds_sol", _Text("no")))
    _mutate(conn, lambda result: result.__setitem__("fee", _Text("ack-secret")))
    _mutate(conn, lambda result: result.__setitem__("balance", True))
    _mutate(conn, lambda result: result.__setitem__("internal_economy", True))
    _mutate(conn, lambda result: result.__setitem__("plugin_object_semantics", True))
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["acks"] = False
        result["rejects_duplicate"] = False
        result["stores"] = False
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False

    created = _with(conn, marked)
    assert created["acks"] is False
    assert created["fee"] is False
    assert created["kind"] == "plugin_event_ack"
    assert _rows(conn) == [EVENT]
    _stays_off(_dump(conn))


def test_a_missing_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("joins")
        result.pop("holds_sol")
        result.pop("writes_balance")
        result.pop("routes_sol")
        result.pop("stored")

    created = _with(conn, dropped)
    assert "joins" not in created
    assert "stored" not in created
    assert _rows(conn) == [EVENT]


def test_a_present_accepted_bit_that_is_true_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.__setitem__("accepted", True))
    assert created["accepted"] is True
    assert _rows(conn) == [EVENT]


def test_a_false_accepted_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    _mutate(conn, lambda result: result.__setitem__("accepted", 1))
    assert _tables(conn) == []


def test_a_different_acked_bit_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    _mutate(conn, lambda result: result.__setitem__("acked", True))
    assert _dump(conn) == before
    assert _rows(conn) == [EVENT]


def test_a_planted_delivered_bit_that_differs_leaves_the_row() -> None:
    conn = _private()
    planted = list(EVENT)
    planted[3] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_event_ack ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_planted_tolerates_duplicates_bit_that_differs_leaves_the_row() -> None:
    conn = _private()
    planted = list(EVENT)
    planted[4] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_event_ack ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_planted_at_least_once_bit_that_differs_leaves_the_row() -> None:
    conn = _private()
    planted = list(EVENT)
    planted[5] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_event_ack ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_planted_acked_bit_that_differs_leaves_the_row() -> None:
    conn = _private()
    planted = list(EVENT)
    planted[6] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_event_ack ({_COLUMNS})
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
        INSERT INTO live_plugin_event_ack ({_COLUMNS})
        VALUES ({', '.join('?' for _ in EVENT)})
        """,
        EVENT,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(EVENT)
    planted[7] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_event_ack ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_event_ack SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_event_ack")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before


def test_positional_arguments_are_refused() -> None:
    conn = _private()
    try:
        live.store_plugin_event_ack(conn, "bouncer")
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
