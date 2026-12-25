"""A runtime required-plugin claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_runtime_required_plugin as live  # noqa: E402
import sprawl_runtime_required_plugin as required  # noqa: E402


class _Text(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "enforcement",
    "accepted",
    "readable",
]

OFF = (
    "runtime_required_plugin",
    "off",
    1,
    1,
)

ACTIVE = (
    "runtime_required_plugin",
    "active",
    1,
    1,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-runtime-required-plugin-")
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
        "enforcement": "off",
        "installed": True,
        "trusted": True,
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_runtime_required_plugin(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, enforcement, accepted, readable
            FROM live_runtime_required_plugin
            ORDER BY enforcement
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except required.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(result: dict[str, object], enforcement: str = "off") -> None:
    assert result == {
        "accepted": True,
        "enforcement": enforcement,
        "blocked": False,
    }
    assert type(result["enforcement"]) is str
    assert type(result["accepted"]) is bool
    assert type(result["blocked"]) is bool
    assert result["accepted"] is True
    assert result["blocked"] is False
    assert "stored" not in result
    assert "kind" not in result
    assert "readable" not in result
    assert "installed" not in result
    assert "trusted" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "writes_balance" not in result
    assert "routes_sol" not in result
    assert "internal_economy" not in result
    assert "plugin_object_semantics" not in result
    assert "fee" not in result
    assert "private_key" not in result
    rendered = repr(result)
    assert "plugin-secret" not in rendered
    assert "plugin-unstored" not in rendered
    assert "plugin-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "plugin-secret" not in dumped
    assert "plugin-unstored" not in dumped
    assert "plugin-subclass-print" not in dumped
    assert "enforcement_missing" not in dumped
    assert "dishonest_claim" not in dumped
    assert "enforcement_unknown" not in dumped
    assert "missing_required_plugins" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "fee" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "blocked" not in dumped
    assert "installed" not in dumped
    assert "trusted" not in dumped
    assert "stored" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "enforcement_missing", enforcement="")
    _refuses(conn, "enforcement_missing", enforcement=_Text(""))
    _refuses(
        conn,
        "enforcement_missing",
        enforcement=_Text(""),
        installed=1,
        trusted=1,
    )
    _refuses(conn, "enforcement_missing", enforcement="", installed=1, trusted=0)
    _refuses(conn, "enforcement_missing", enforcement=None)
    _refuses(conn, "enforcement_missing", enforcement=None, installed=None)
    _refuses(conn, "enforcement_missing", enforcement=0)
    _refuses(conn, "enforcement_missing", enforcement=True)
    _refuses(conn, "enforcement_missing", enforcement=b"off")
    _refuses(conn, "dishonest_claim", installed=1)
    _refuses(conn, "dishonest_claim", installed=0)
    _refuses(conn, "dishonest_claim", installed=None)
    _refuses(conn, "dishonest_claim", installed="true")
    _refuses(conn, "dishonest_claim", enforcement="paused", installed=1, trusted=0)
    _refuses(
        conn,
        "dishonest_claim",
        enforcement="active",
        installed=1,
        trusted=0,
    )
    _refuses(conn, "dishonest_claim", trusted=1)
    _refuses(conn, "dishonest_claim", trusted=0)
    _refuses(conn, "dishonest_claim", trusted=None)
    _refuses(conn, "dishonest_claim", enforcement="paused", trusted=1)
    _refuses(
        conn,
        "dishonest_claim",
        enforcement="active",
        installed=False,
        trusted=1,
    )
    _refuses(conn, "dishonest_claim", installed=1, trusted=1)
    _refuses(conn, "enforcement_unknown", enforcement="paused")
    _refuses(conn, "enforcement_unknown", enforcement=_Text("paused"))
    _refuses(conn, "enforcement_unknown", enforcement="off ")
    _refuses(conn, "enforcement_unknown", enforcement=" ")
    _refuses(conn, "enforcement_unknown", enforcement="Off")
    _refuses(
        conn,
        "missing_required_plugins",
        enforcement="active",
        installed=False,
        trusted=True,
    )
    _refuses(
        conn,
        "missing_required_plugins",
        enforcement="active",
        installed=True,
        trusted=False,
    )
    _refuses(
        conn,
        "missing_required_plugins",
        enforcement="active",
        installed=False,
        trusted=False,
    )
    _refuses(
        conn,
        "missing_required_plugins",
        enforcement=_Text("active"),
        installed=False,
        trusted=False,
    )


def test_a_claim_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _rows(conn) == [OFF]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [OFF]
    columns = [
        row[1]
        for row in conn.execute(
            "PRAGMA table_info(live_runtime_required_plugin)"
        )
    ]
    assert columns == COLUMNS
    _stays_off(before)
    assert _tables(conn) == ["live_runtime_required_plugin"]


def test_off_and_active_are_two_rows() -> None:
    conn = _private()
    off = _store(conn, enforcement="off", installed=False, trusted=False)
    _claim(off, "off")
    active = _store(conn, enforcement="active", installed=True, trusted=True)
    _claim(active, "active")
    assert _rows(conn) == [ACTIVE, OFF]
    before = _dump(conn)
    changes = conn.total_changes
    again_off = _store(conn, enforcement="off", installed=True, trusted=False)
    again_active = _store(conn, enforcement="active")
    _claim(again_off, "off")
    _claim(again_active, "active")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ACTIVE, OFF]


def test_each_off_pair_is_the_same_row() -> None:
    conn = _private()
    pairs = (
        (True, True),
        (True, False),
        (False, True),
        (False, False),
    )
    first = True
    for installed, trusted in pairs:
        stored = _store(conn, installed=installed, trusted=trusted)
        _claim(stored, "off")
        assert _rows(conn) == [OFF]
        if not first:
            assert conn.total_changes == 1
        first = False
    assert _rows(conn) == [OFF]


def test_a_string_subclass_of_off_is_the_same_row() -> None:
    conn = _private()
    subclass = _Text("off")
    seen = required.check_runtime_required_plugin(
        enforcement=subclass,
        installed=False,
        trusted=True,
    )
    assert seen["enforcement"] == "off"
    assert type(seen["enforcement"]) is str
    assert seen["blocked"] is False
    stored = _store(conn, enforcement=subclass, installed=False, trusted=True)
    _claim(stored, "off")
    assert _rows(conn) == [OFF]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, enforcement="off", installed=True, trusted=True)
    _claim(again, "off")
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_string_subclass_of_active_is_the_same_row() -> None:
    conn = _private()
    subclass = _Text("active")
    seen = required.check_runtime_required_plugin(
        enforcement=subclass,
        installed=True,
        trusted=True,
    )
    assert seen["enforcement"] == "active"
    assert type(seen["enforcement"]) is str
    assert seen["blocked"] is False
    assert "stored" not in seen
    stored = _store(conn, enforcement=subclass, installed=True, trusted=True)
    _claim(stored, "active")
    assert _rows(conn) == [ACTIVE]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, enforcement="active")
    _claim(again, "active")
    assert _dump(conn) == before
    assert conn.total_changes == changes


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
    assert _rows(conn) == [OFF]


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_runtime_required_plugin
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_runtime_required_plugin = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_required_plugin = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_runtime_required_plugin_writes_nothing() -> None:
    original = live.check_runtime_required_plugin
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "runtime_login"
        return result

    live.check_runtime_required_plugin = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_required_plugin = original
    assert created["kind"] == "runtime_login"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(conn) == [OFF]


def test_a_plain_kind_on_the_result_is_the_same_row() -> None:
    original = live.check_runtime_required_plugin
    conn = _private()

    def named(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "runtime_required_plugin"
        return result

    live.check_runtime_required_plugin = named
    try:
        created = _store(conn)
        again = _store(conn)
    finally:
        live.check_runtime_required_plugin = original
    assert created["kind"] == "runtime_required_plugin"
    assert created["enforcement"] == "off"
    assert again["enforcement"] == "off"
    assert _rows(conn) == [OFF]


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_runtime_required_plugin

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_runtime_required_plugin = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_runtime_required_plugin = original
    assert _tables(conn) == []


def test_a_kind_subclass_of_runtime_required_plugin_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = _KindName("runtime_required_plugin")

    _swap(conn, named)


def test_a_kind_subclass_of_another_word_writes_nothing() -> None:
    original = live.check_runtime_required_plugin
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("runtime_login")
        return result

    live.check_runtime_required_plugin = other
    try:
        created = _store(conn)
    finally:
        live.check_runtime_required_plugin = original
    assert created["kind"] == "runtime_login"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_stored_bit_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    assert "stored" not in created
    assert _rows(conn) == [OFF]
    columns = [
        row[1]
        for row in conn.execute(
            "PRAGMA table_info(live_runtime_required_plugin)"
        )
    ]
    assert "stored" not in columns
    assert "blocked" not in columns


def test_a_stored_bit_that_is_false_still_records_the_row() -> None:
    original = live.check_runtime_required_plugin
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = False
        return result

    live.check_runtime_required_plugin = marked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_required_plugin = original
    assert created["stored"] is False
    assert created["enforcement"] == "off"
    assert _rows(conn) == [OFF]


def test_a_missing_blocked_bit_still_records_the_row() -> None:
    original = live.check_runtime_required_plugin
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("blocked", None)
        return result

    live.check_runtime_required_plugin = missing
    try:
        created = _store(conn)
        again = _store(conn)
    finally:
        live.check_runtime_required_plugin = original
    assert "blocked" not in created
    assert created["enforcement"] == "off"
    assert again["enforcement"] == "off"
    assert _rows(conn) == [OFF]


def test_a_blocked_bit_that_is_false_stays_off_the_row() -> None:
    conn = _private()
    created = _store(conn)
    assert created["blocked"] is False
    assert _rows(conn) == [OFF]
    dumped = _dump(conn)
    assert "blocked" not in dumped


def test_a_blocked_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_runtime_required_plugin
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["blocked"] = 0
        return result

    live.check_runtime_required_plugin = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_required_plugin = original
    assert created["blocked"] == 0
    assert _tables(conn) == []


def test_a_blocked_subclass_writes_nothing() -> None:
    original = live.check_runtime_required_plugin
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["blocked"] = _Text("plugin-subclass-print")
        return result

    live.check_runtime_required_plugin = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_required_plugin = original
    assert created["blocked"] == "plugin-subclass-print"
    assert _tables(conn) == []
    assert "plugin-subclass-print" not in _dump(conn)


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_runtime_required_plugin
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_runtime_required_plugin = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_required_plugin = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_runtime_required_plugin
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_runtime_required_plugin = noisy
    try:
        created = _store(conn)
    finally:
        live.check_runtime_required_plugin = original
    assert created["stored"] == 0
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


def test_a_blocked_result_is_history_rewrite() -> None:
    conn = _private()

    def blocked(result: dict[str, object]) -> None:
        result["blocked"] = True

    _swap(conn, blocked)


def test_a_missing_enforcement_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("enforcement", None)

    _swap(conn, missing)


def test_an_empty_enforcement_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["enforcement"] = ""

    _swap(conn, empty)


def test_an_enforcement_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["enforcement"] = 1

    _swap(conn, other)


def test_a_returned_enforcement_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["enforcement"] = _Text("off")

    _swap(conn, named)


def test_a_returned_enforcement_outside_the_two_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["enforcement"] = "paused"

    _swap(conn, other)


def test_a_missing_accepted_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        result.pop("accepted")

    _swap(conn, missing)


def test_an_accepted_bit_that_is_false_is_history_rewrite() -> None:
    conn = _private()

    def denied(result: dict[str, object]) -> None:
        result["accepted"] = False

    _swap(conn, denied)


def test_an_accepted_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["accepted"] = 1

    _swap(conn, noisy)


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["balance"] = "plugin-secret"

    _swap(conn, named)


def test_a_sol_hold_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["holds_sol"] = True

    _swap(conn, named)


def test_a_written_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["writes_balance"] = True

    _swap(conn, named)


def test_a_routed_balance_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["routes_sol"] = True

    _swap(conn, named)


def test_an_internal_economy_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["internal_economy"] = True

    _swap(conn, named)


def test_plugin_object_semantics_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["plugin_object_semantics"] = True

    _swap(conn, named)


def test_a_fee_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["fee"] = True

    _swap(conn, named)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["holds_sol"] = 0

    _swap(conn, noisy)


def test_a_closed_flag_subclass_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["balance"] = _Text("plugin-subclass-print")

    _swap(conn, named)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_runtime_required_plugin
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        for name in (
            "balance",
            "holds_sol",
            "writes_balance",
            "routes_sol",
            "internal_economy",
            "plugin_object_semantics",
            "fee",
        ):
            result[name] = False
        return result

    live.check_runtime_required_plugin = marked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_required_plugin = original
    assert created["holds_sol"] is False
    assert created["balance"] is False
    assert created["fee"] is False
    assert created["enforcement"] == "off"
    assert created["blocked"] is False
    assert _rows(conn) == [OFF]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "balance" not in dumped
    assert "fee" not in dumped
    assert "blocked" not in dumped


def test_installed_and_trusted_on_the_result_stay_off_the_row() -> None:
    original = live.check_runtime_required_plugin
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["installed"] = True
        result["trusted"] = False
        result["secret"] = "plugin-secret"
        result["note"] = "plugin-unstored"
        return result

    live.check_runtime_required_plugin = leaked
    try:
        created = _store(conn)
    finally:
        live.check_runtime_required_plugin = original
    assert created["enforcement"] == "off"
    assert created["installed"] is True
    assert created["blocked"] is False
    assert _rows(conn) == [OFF]
    dumped = _dump(conn)
    assert "plugin-secret" not in dumped
    assert "plugin-unstored" not in dumped
    assert "installed" not in dumped
    assert "trusted" not in dumped
    assert "off" in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_runtime_required_plugin (
            kind, enforcement, accepted, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_enforcement_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, OFF)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, installed=False, trusted=False)
    _claim(again, "off")
    assert _dump(conn) == before
    assert conn.total_changes == changes


def _planted_differs(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    _plant(conn, row)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [row]


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("runtime_required_plugin", "off", 0, 1))


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("runtime_required_plugin", "off", 1, 0))


def test_a_rewritten_result_after_a_row_leaves_the_row() -> None:
    original = live.check_runtime_required_plugin
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes

    def denied(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepted"] = False
        result["holds_sol"] = "plugin-secret"
        return result

    live.check_runtime_required_plugin = denied
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_runtime_required_plugin = original
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [OFF]
    _stays_off(before)


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute(
            "UPDATE live_runtime_required_plugin SET readable = 0"
        )
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_runtime_required_plugin")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [OFF]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_runtime_required_plugin(  # type: ignore[call-arg]
            conn,
            **_fields(body="plugin-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_runtime_required_plugin(  # type: ignore[call-arg]
            conn,
            **_fields(holds_sol=True),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("holds_sol")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_runtime_required_plugin(  # type: ignore[misc]
            conn,
            "off",
            True,
            True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_runtime_required_plugin(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
