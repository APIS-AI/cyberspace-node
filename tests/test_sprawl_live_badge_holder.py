"""A badge holder action is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_badge_holder as holder  # noqa: E402
import sprawl_live_badge_holder as live  # noqa: E402


class _Text(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "action",
    "accepted",
    "readable",
]

FORBIDDEN = (
    "self_award",
    "redefine_semantics",
    "edit_provenance",
)

ACTIONS = (
    "display",
    "hide",
)

DISPLAY = (
    "badge_holder",
    "display",
    1,
    1,
)

HIDE = (
    "badge_holder",
    "hide",
    1,
    1,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-badge-holder-")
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
        "action": "display",
        "holds_badge": True,
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_badge_holder(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, action, accepted, readable
            FROM live_badge_holder
            ORDER BY action
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except holder.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(
    result: dict[str, object],
    action: str = "display",
) -> None:
    assert result == {
        "accepted": True,
        "action": action,
    }
    assert type(result["action"]) is str
    assert type(result["accepted"]) is bool
    assert result["accepted"] is True
    assert "kind" not in result
    assert "holds_badge" not in result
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
    for name in FORBIDDEN:
        assert name not in result
    rendered = repr(result)
    assert "holder-secret" not in rendered
    assert "holder-unstored" not in rendered
    assert "holder-subclass-print" not in rendered


def _row(action: str) -> tuple[object, ...]:
    return (
        "badge_holder",
        action,
        1,
        1,
    )


def _stays_off(dumped: str) -> None:
    assert "holder-secret" not in dumped
    assert "holder-unstored" not in dumped
    assert "holder-subclass-print" not in dumped
    assert "action_missing" not in dumped
    assert "dishonest_claim" not in dumped
    assert "holder_forbidden" not in dumped
    assert "not_held" not in dumped
    assert "action_unknown" not in dumped
    assert "holds_badge" not in dumped
    for name in FORBIDDEN:
        assert name not in dumped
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
    assert "fee" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "action_missing", action="")
    _refuses(conn, "action_missing", action="", holds_badge=None)
    _refuses(conn, "action_missing", action="", holds_badge=False)
    _refuses(conn, "action_missing", action="", holds_badge=1)
    _refuses(conn, "action_missing", action=None)
    _refuses(conn, "action_missing", action=None, holds_badge=None)
    _refuses(conn, "action_missing", action=0)
    _refuses(conn, "action_missing", action=True)
    _refuses(conn, "action_missing", action=b"display")
    _refuses(conn, "action_missing", action=_Text(""))
    _refuses(conn, "action_missing", action=_Text(""), holds_badge=None)
    _refuses(conn, "dishonest_claim", holds_badge=None)
    _refuses(conn, "dishonest_claim", holds_badge=1)
    _refuses(conn, "dishonest_claim", holds_badge=0)
    _refuses(conn, "dishonest_claim", holds_badge="true")
    _refuses(conn, "dishonest_claim", holds_badge="True")
    _refuses(conn, "dishonest_claim", holds_badge=b"1")
    _refuses(conn, "dishonest_claim", holds_badge=_Text("True"))
    _refuses(conn, "dishonest_claim", action=" ", holds_badge=None)
    _refuses(conn, "dishonest_claim", action="self_award", holds_badge=None)
    _refuses(
        conn,
        "dishonest_claim",
        action=_Text("self_award"),
        holds_badge=None,
    )
    _refuses(conn, "dishonest_claim", action=_Text("display"), holds_badge=None)
    _refuses(conn, "dishonest_claim", action=_Text("display"), holds_badge=1)
    _refuses(conn, "not_held", holds_badge=False)
    _refuses(conn, "not_held", action=_Text("display"), holds_badge=False)
    for name in FORBIDDEN:
        _refuses(conn, "holder_forbidden", action=name, holds_badge=True)
        _refuses(conn, "holder_forbidden", action=name, holds_badge=False)
        _refuses(conn, "holder_forbidden", action=_Text(name), holds_badge=True)
        _refuses(conn, "dishonest_claim", action=name, holds_badge=1)
        _refuses(conn, "action_unknown", action=name.upper(), holds_badge=True)
    _refuses(conn, "action_unknown", action=" ")
    _refuses(conn, "action_unknown", action=_Text(" "))
    _refuses(conn, "action_unknown", action="DISPLAY")
    _refuses(conn, "action_unknown", action="display ")
    _refuses(conn, "action_unknown", action="Hide", holds_badge=False)
    _refuses(conn, "action_unknown", action="mint")
    _refuses(conn, "action_unknown", action=_Text("mint"))
    _refuses(conn, "action_unknown", action="holder-secret")


def test_an_action_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _rows(conn) == [DISPLAY]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    missing = None
    try:
        _store(conn, holds_badge=False)
    except holder.ObservationError as exc:
        missing = exc.code
    assert missing == "not_held"
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [DISPLAY]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_badge_holder)")
    ]
    assert columns == COLUMNS
    _stays_off(before)
    assert _tables(conn) == ["live_badge_holder"]


def test_each_action_is_another_row() -> None:
    conn = _private()
    display = _store(conn)
    _claim(display, "display")
    hidden = _store(conn, action="hide", holds_badge=True)
    _claim(hidden, "hide")
    assert _rows(conn) == [DISPLAY, HIDE]
    before = _dump(conn)
    changes = conn.total_changes
    _store(conn, action="hide", holds_badge=False)
    _store(conn, action="hide", holds_badge=True)
    _store(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [DISPLAY, HIDE]


def test_a_different_held_bit_does_not_write_hide_again() -> None:
    conn = _private()
    first = _store(conn, action="hide", holds_badge=False)
    _claim(first, "hide")
    before = _dump(conn)
    changes = conn.total_changes
    second = _store(conn, action="hide", holds_badge=True)
    _claim(second, "hide")
    assert "holds_badge" not in second
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [HIDE]
    _stays_off(before)


def test_a_nonempty_string_subclass_input_records_the_plain_action() -> None:
    conn = _private()
    created = _store(conn, action=_Text("display"), holds_badge=True)
    _claim(created, "display")
    assert type(created["action"]) is str
    hidden = _store(conn, action=_Text("hide"), holds_badge=False)
    _claim(hidden, "hide")
    assert type(hidden["action"]) is str
    before = _dump(conn)
    changes = conn.total_changes
    _store(conn, action=_Text("display"), holds_badge=True)
    _store(conn, action=_Text("hide"), holds_badge=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [DISPLAY, HIDE]
    _stays_off(before)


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
    assert _rows(conn) == [DISPLAY]


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_badge_holder
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_badge_holder = other
    try:
        created = _store(conn)
    finally:
        live.check_badge_holder = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_badge_holder_writes_nothing() -> None:
    original = live.check_badge_holder
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "badge_operator"
        return result

    live.check_badge_holder = other
    try:
        created = _store(conn)
    finally:
        live.check_badge_holder = original
    assert created["kind"] == "badge_operator"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(conn) == [DISPLAY]


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_badge_holder
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_badge_holder = missing
    try:
        created = _store(conn)
    finally:
        live.check_badge_holder = original
    assert "stored" not in created
    _claim(created)
    assert _rows(conn) == [DISPLAY]


def test_a_stored_bit_that_is_false_still_records_the_row() -> None:
    original = live.check_badge_holder
    conn = _private()

    def clear(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = False
        return result

    live.check_badge_holder = clear
    try:
        created = _store(conn)
    finally:
        live.check_badge_holder = original
    assert created["stored"] is False
    assert created["action"] == "display"
    assert created["accepted"] is True
    assert _rows(conn) == [DISPLAY]


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_badge_holder
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_badge_holder = noisy
    try:
        created = _store(conn)
    finally:
        live.check_badge_holder = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_still_records_the_row() -> None:
    original = live.check_badge_holder
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("readable", None)
        return result

    live.check_badge_holder = missing
    try:
        created = _store(conn)
    finally:
        live.check_badge_holder = original
    assert "readable" not in created
    _claim(created)
    assert _rows(conn) == [DISPLAY]


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_badge_holder
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_badge_holder = noisy
    try:
        created = _store(conn)
    finally:
        live.check_badge_holder = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_badge_holder

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_badge_holder = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_badge_holder = original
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
        result["kind"] = _KindName("badge_holder")

    _swap(conn, named)


def test_a_kind_subclass_that_is_not_badge_holder_writes_nothing() -> None:
    original = live.check_badge_holder
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("badge_operator")
        return result

    live.check_badge_holder = other
    try:
        created = _store(conn)
    finally:
        live.check_badge_holder = original
    assert created["kind"] == "badge_operator"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_action_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("action", None)

    _swap(conn, dropped)


def test_an_empty_action_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["action"] = ""

    _swap(conn, empty)


def test_an_action_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def number(result: dict[str, object]) -> None:
        result["action"] = 1

    _swap(conn, number)


def test_a_returned_action_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["action"] = _Text("display")

    _swap(conn, named)
    other = _private()

    def hidden(result: dict[str, object]) -> None:
        result["action"] = _Text("hide")

    original = live.check_badge_holder

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        hidden(result)
        return result

    live.check_badge_holder = wrapped
    try:
        _refuses(other, "history_rewrite", action="hide", holds_badge=False)
    finally:
        live.check_badge_holder = original
    assert _tables(other) == []


def test_an_action_outside_the_set_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["action"] = "self_award"

    _swap(conn, other)
    outside = _private()

    def granted(result: dict[str, object]) -> None:
        result["action"] = "display_granted"

    original = live.check_badge_holder

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        granted(result)
        return result

    live.check_badge_holder = wrapped
    try:
        _refuses(outside, "history_rewrite")
    finally:
        live.check_badge_holder = original
    assert _tables(outside) == []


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
        "holds_badge",
        "self_award",
        "redefine_semantics",
        "edit_provenance",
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


def test_a_held_string_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["holds_badge"] = "holder-secret"

    _swap(conn, named)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["holds_sol"] = 0

    _swap(conn, noisy)


def test_a_closed_flag_subclass_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["fee"] = _Text("holder-subclass-print")

    _swap(conn, named)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_badge_holder
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        for name in (
            "holds_badge",
            "self_award",
            "redefine_semantics",
            "edit_provenance",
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

    live.check_badge_holder = marked
    try:
        created = _store(conn)
    finally:
        live.check_badge_holder = original
    assert created["holds_badge"] is False
    assert created["self_award"] is False
    assert created["holds_sol"] is False
    assert created["fee"] is False
    assert created["action"] == "display"
    assert created["accepted"] is True
    assert _rows(conn) == [DISPLAY]
    dumped = _dump(conn)
    assert "holds_badge" not in dumped
    assert "self_award" not in dumped
    assert "holds_sol" not in dumped
    assert "fee" not in dumped
    assert "holder-secret" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_badge_holder (
            kind, action, accepted, readable
        ) VALUES (?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_action_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, DISPLAY)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [DISPLAY]
    _stays_off(before)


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
    _planted_differs(
        conn,
        (
            "badge_holder",
            "display",
            0,
            1,
        ),
    )


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(
        conn,
        (
            "badge_holder",
            "display",
            1,
            0,
        ),
    )


def test_a_planted_hide_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    row = (
        "badge_holder",
        "hide",
        1,
        0,
    )
    _plant(conn, row)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", action="hide", holds_badge=False)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [row]


def test_a_leaked_flag_stays_off_the_row() -> None:
    original = live.check_badge_holder
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "holder-secret"
        result["note"] = "holder-unstored"
        result["holds_badge"] = False
        result["self_award"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        result["fee"] = False
        return result

    live.check_badge_holder = leaked
    try:
        created = _store(conn, action="hide", holds_badge=True)
        other = _store(conn)
    finally:
        live.check_badge_holder = original
    assert created["action"] == "hide"
    assert created["accepted"] is True
    assert other["action"] == "display"
    assert _rows(conn) == [DISPLAY, HIDE]
    dumped = _dump(conn)
    assert "holder-secret" not in dumped
    assert "holder-unstored" not in dumped
    assert "holds_badge" not in dumped
    assert "self_award" not in dumped
    assert "holds_sol" not in dumped
    assert "fee" not in dumped
    assert "badge_holder" in dumped
    assert "display" in dumped
    assert "hide" in dumped


def test_a_rewritten_result_after_a_row_leaves_the_row() -> None:
    original = live.check_badge_holder
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes

    def denied(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepted"] = False
        result["fee"] = "holder-secret"
        return result

    live.check_badge_holder = denied
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_badge_holder = original
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [DISPLAY]
    _stays_off(before)


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_badge_holder SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_badge_holder")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [DISPLAY]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_badge_holder(  # type: ignore[call-arg]
            conn,
            **_fields(body="holder-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_badge_holder(  # type: ignore[call-arg]
            conn,
            **_fields(holds_sol=True),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("holds_sol")
    try:
        live.store_badge_holder(  # type: ignore[call-arg]
            conn,
            **_fields(fee="1"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("fee")
    try:
        live.store_badge_holder(  # type: ignore[call-arg]
            conn,
            **_fields(self_award=True),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("self_award")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_badge_holder(  # type: ignore[misc]
            conn,
            "display",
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
        live.store_badge_holder(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []


def test_a_missing_held_bit_is_type_error() -> None:
    conn = _private()
    try:
        live.store_badge_holder(  # type: ignore[call-arg]
            conn,
            action="display",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("holds_badge")
    assert _tables(conn) == []


def test_a_missing_action_argument_is_type_error() -> None:
    conn = _private()
    try:
        live.store_badge_holder(  # type: ignore[call-arg]
            conn,
            holds_badge=True,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("action")
    assert _tables(conn) == []
