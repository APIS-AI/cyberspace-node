"""A staff entry claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_staff_entry as staff  # noqa: E402
import sprawl_live_staff_entry as live  # noqa: E402


class _Text(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "action",
    "listing",
    "accepted",
    "readable",
]

ACTIONS = (
    "admit",
    "kick",
    "ban",
    "refuse",
)

REMOVALS = (
    "kick",
    "ban",
    "refuse",
)


def _row(action: str) -> tuple[object, ...]:
    return (
        "staff_entry",
        action,
        "kept",
        1,
        1,
    )


ADMIT = _row("admit")
KICK = _row("kick")
BAN = _row("ban")
REFUSE = _row("refuse")
ROWS = (ADMIT, BAN, KICK, REFUSE)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-staff-entry-")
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
        "credential_only": False,
        "live_grant": True,
        "action": "admit",
        "foreign_network": False,
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_staff_entry(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, action, listing, accepted, readable
            FROM live_staff_entry
            ORDER BY action
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except staff.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(
    result: dict[str, object],
    action: str = "admit",
) -> None:
    assert result == {
        "accepted": True,
        "action": action,
        "listing": "kept",
    }
    assert type(result["action"]) is str
    assert type(result["listing"]) is str
    assert type(result["accepted"]) is bool
    assert result["accepted"] is True
    assert result["listing"] == "kept"
    assert "kind" not in result
    assert "credential_only" not in result
    assert "live_grant" not in result
    assert "foreign_network" not in result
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
    assert "staff-secret" not in rendered
    assert "staff-unstored" not in rendered
    assert "staff-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "staff-secret" not in dumped
    assert "staff-unstored" not in dumped
    assert "staff-subclass-print" not in dumped
    assert "action_missing" not in dumped
    assert "dishonest_claim" not in dumped
    assert "action_unknown" not in dumped
    assert "foreign_not_bound" not in dumped
    assert "claim_mismatch" not in dumped
    assert "credential_not_entry" not in dumped
    assert "staff_removal" not in dumped
    assert "credential_only" not in dumped
    assert "live_grant" not in dumped
    assert "foreign_network" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "fee" not in dumped


def _kept(action: str) -> dict[str, object]:
    if action == "admit":
        return {
            "action": "admit",
            "credential_only": False,
            "live_grant": True,
            "foreign_network": False,
        }
    return {
        "action": action,
        "credential_only": False,
        "live_grant": False,
        "foreign_network": False,
    }


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(conn, "action_missing", action="")
    _refuses(conn, "action_missing", action="", credential_only=None)
    _refuses(conn, "action_missing", action="", live_grant=False)
    _refuses(conn, "action_missing", action="", credential_only=1)
    _refuses(conn, "action_missing", action=None)
    _refuses(conn, "action_missing", action=None, credential_only=None)
    _refuses(conn, "action_missing", action=0)
    _refuses(conn, "action_missing", action=True)
    _refuses(conn, "action_missing", action=b"admit")
    _refuses(conn, "action_missing", action=_Text(""))
    _refuses(conn, "action_missing", action=_Text(""), credential_only=None)
    _refuses(conn, "action_missing", action=_Text("admit"))
    _refuses(conn, "action_missing", action=_Text("admit"), credential_only=None)
    _refuses(conn, "action_missing", action=_Text("kick"), live_grant=False)
    _refuses(conn, "dishonest_claim", credential_only=None, live_grant=1, foreign_network=None)
    _refuses(conn, "dishonest_claim", credential_only=1, live_grant=True)
    _refuses(conn, "dishonest_claim", credential_only=0)
    _refuses(conn, "dishonest_claim", credential_only="true")
    _refuses(conn, "dishonest_claim", credential_only=_Text("False"))
    _refuses(conn, "dishonest_claim", action="leave", credential_only=None)
    _refuses(conn, "dishonest_claim", action=" ", credential_only=None)
    _refuses(conn, "dishonest_claim", action="Admit", live_grant=1)
    _refuses(conn, "dishonest_claim", live_grant=1, foreign_network="yes")
    _refuses(conn, "dishonest_claim", live_grant=0)
    _refuses(conn, "dishonest_claim", live_grant=None)
    _refuses(conn, "dishonest_claim", live_grant="true")
    _refuses(conn, "dishonest_claim", foreign_network=0)
    _refuses(conn, "dishonest_claim", foreign_network=1)
    _refuses(conn, "dishonest_claim", foreign_network=None)
    _refuses(conn, "dishonest_claim", foreign_network="false")
    _refuses(conn, "dishonest_claim", foreign_network=_Text("False"))
    _refuses(conn, "action_unknown", action="Admit")
    _refuses(conn, "action_unknown", action=" ")
    _refuses(conn, "action_unknown", action="admit ")
    _refuses(conn, "action_unknown", action="leave")
    _refuses(conn, "action_unknown", action="KICK", live_grant=False)
    _refuses(conn, "action_unknown", action="leave", foreign_network=True)
    _refuses(conn, "action_missing", action=_Text(" "))
    _refuses(
        conn,
        "foreign_not_bound",
        credential_only=True,
        live_grant=True,
        foreign_network=True,
    )
    _refuses(conn, "foreign_not_bound", action="kick", live_grant=False, foreign_network=True)
    _refuses(conn, "foreign_not_bound", action="ban", live_grant=True, foreign_network=True)
    _refuses(conn, "foreign_not_bound", action="refuse", live_grant=False, foreign_network=True)
    _refuses(conn, "claim_mismatch", credential_only=True, live_grant=True)
    _refuses(conn, "claim_mismatch", action="kick", credential_only=True, live_grant=True)
    _refuses(conn, "claim_mismatch", action="ban", credential_only=True, live_grant=True)
    _refuses(conn, "claim_mismatch", action="refuse", credential_only=True, live_grant=True)
    _refuses(conn, "credential_not_entry", live_grant=False, credential_only=False)
    _refuses(conn, "credential_not_entry", live_grant=False, credential_only=True)
    for name in REMOVALS:
        _refuses(
            conn,
            "staff_removal",
            action=name,
            live_grant=True,
            credential_only=False,
        )


def test_an_admit_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _rows(conn) == [ADMIT]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ADMIT]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_staff_entry)")
    ]
    assert columns == COLUMNS
    _stays_off(before)
    assert _tables(conn) == ["live_staff_entry"]


def test_each_action_is_another_row() -> None:
    conn = _private()
    for action in ACTIONS:
        created = _store(conn, **_kept(action))
        _claim(created, action)
    assert _rows(conn) == list(ROWS)
    before = _dump(conn)
    changes = conn.total_changes
    for action in ACTIONS:
        _store(conn, **_kept(action))
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == list(ROWS)


def test_a_different_credential_bit_does_not_write_refuse_again() -> None:
    conn = _private()
    first = _store(
        conn,
        action="refuse",
        live_grant=False,
        credential_only=True,
    )
    _claim(first, "refuse")
    before = _dump(conn)
    changes = conn.total_changes
    second = _store(
        conn,
        action="refuse",
        live_grant=False,
        credential_only=False,
    )
    _claim(second, "refuse")
    assert "credential_only" not in second
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [REFUSE]
    _stays_off(before)


def test_a_string_subclass_action_is_action_missing() -> None:
    conn = _private()
    _refuses(conn, "action_missing", action=_Text("admit"))
    _refuses(conn, "action_missing", action=_Text("kick"), live_grant=False)
    _refuses(conn, "action_missing", action=_Text(""), credential_only=1)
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
    assert _rows(conn) == [ADMIT]


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_staff_entry
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_staff_entry = other
    try:
        created = _store(conn)
    finally:
        live.check_staff_entry = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_staff_entry_writes_nothing() -> None:
    original = live.check_staff_entry
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "staff_operator"
        return result

    live.check_staff_entry = other
    try:
        created = _store(conn)
    finally:
        live.check_staff_entry = original
    assert created["kind"] == "staff_operator"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(conn) == [ADMIT]


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_staff_entry
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_staff_entry = missing
    try:
        created = _store(conn)
    finally:
        live.check_staff_entry = original
    assert "stored" not in created
    _claim(created)
    assert _rows(conn) == [ADMIT]


def test_a_stored_bit_that_is_false_still_records_the_row() -> None:
    original = live.check_staff_entry
    conn = _private()

    def clear(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = False
        return result

    live.check_staff_entry = clear
    try:
        created = _store(conn)
    finally:
        live.check_staff_entry = original
    assert created["stored"] is False
    _claim_bits(created)
    assert _rows(conn) == [ADMIT]


def _claim_bits(result: dict[str, object]) -> None:
    assert result["accepted"] is True
    assert result["action"] == "admit"
    assert result["listing"] == "kept"
    assert type(result["action"]) is str
    assert type(result["listing"]) is str


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_staff_entry
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_staff_entry = noisy
    try:
        created = _store(conn)
    finally:
        live.check_staff_entry = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_still_records_the_row() -> None:
    original = live.check_staff_entry
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("readable", None)
        return result

    live.check_staff_entry = missing
    try:
        created = _store(conn)
    finally:
        live.check_staff_entry = original
    assert "readable" not in created
    _claim(created)
    assert _rows(conn) == [ADMIT]


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_staff_entry
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_staff_entry = noisy
    try:
        created = _store(conn)
    finally:
        live.check_staff_entry = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_staff_entry

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_staff_entry = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_staff_entry = original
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
        result["kind"] = _KindName("staff_entry")

    _swap(conn, named)


def test_a_kind_subclass_that_is_not_staff_entry_writes_nothing() -> None:
    original = live.check_staff_entry
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("staff_operator")
        return result

    live.check_staff_entry = other
    try:
        created = _store(conn)
    finally:
        live.check_staff_entry = original
    assert created["kind"] == "staff_operator"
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
        result["action"] = _Text("admit")

    _swap(conn, named)
    other = _private()

    def kicked(result: dict[str, object]) -> None:
        result["action"] = _Text("kick")

    original = live.check_staff_entry

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        kicked(result)
        return result

    live.check_staff_entry = wrapped
    try:
        _refuses(other, "history_rewrite", action="kick", live_grant=False)
    finally:
        live.check_staff_entry = original
    assert _tables(other) == []


def test_an_action_outside_the_set_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["action"] = "delist"

    _swap(conn, other)


def test_a_missing_listing_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("listing", None)

    _swap(conn, dropped)


def test_an_empty_listing_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["listing"] = ""

    _swap(conn, empty)


def test_a_listing_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def number(result: dict[str, object]) -> None:
        result["listing"] = 1

    _swap(conn, number)


def test_a_returned_listing_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["listing"] = _Text("kept")

    _swap(conn, named)


def test_a_listing_that_is_not_kept_is_history_rewrite() -> None:
    conn = _private()

    def withdrawn(result: dict[str, object]) -> None:
        result["listing"] = "withdrawn"

    _swap(conn, withdrawn)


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
        "credential_only",
        "live_grant",
        "foreign_network",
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


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["holds_sol"] = 0

    _swap(conn, noisy)


def test_a_closed_flag_subclass_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["fee"] = _Text("staff-subclass-print")

    _swap(conn, named)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_staff_entry
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        for name in (
            "credential_only",
            "live_grant",
            "foreign_network",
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

    live.check_staff_entry = marked
    try:
        created = _store(conn)
    finally:
        live.check_staff_entry = original
    assert created["credential_only"] is False
    assert created["live_grant"] is False
    assert created["foreign_network"] is False
    assert created["holds_sol"] is False
    assert created["action"] == "admit"
    assert created["listing"] == "kept"
    assert _rows(conn) == [ADMIT]
    dumped = _dump(conn)
    assert "credential_only" not in dumped
    assert "live_grant" not in dumped
    assert "foreign_network" not in dumped
    assert "holds_sol" not in dumped
    assert "fee" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_staff_entry (
            kind, action, listing, accepted, readable
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_action_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, ADMIT)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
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


def test_a_planted_listing_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("staff_entry", "admit", "withdrawn", 1, 1))


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("staff_entry", "admit", "kept", 0, 1))


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("staff_entry", "admit", "kept", 1, 0))


def test_a_leaked_flag_stays_off_the_row() -> None:
    original = live.check_staff_entry
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "staff-secret"
        result["note"] = "staff-unstored"
        result["credential_only"] = False
        result["live_grant"] = False
        result["foreign_network"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["fee"] = False
        return result

    live.check_staff_entry = leaked
    try:
        created = _store(conn)
    finally:
        live.check_staff_entry = original
    assert created["action"] == "admit"
    assert created["listing"] == "kept"
    assert _rows(conn) == [ADMIT]
    dumped = _dump(conn)
    assert "staff-secret" not in dumped
    assert "staff-unstored" not in dumped
    assert "credential_only" not in dumped
    assert "kept" in dumped
    assert "admit" in dumped


def test_a_rewritten_result_after_a_row_leaves_the_row() -> None:
    original = live.check_staff_entry
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes

    def denied(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepted"] = False
        result["fee"] = "staff-secret"
        return result

    live.check_staff_entry = denied
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_staff_entry = original
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ADMIT]
    _stays_off(before)


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_staff_entry SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_staff_entry")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ADMIT]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_staff_entry(  # type: ignore[call-arg]
            conn,
            **_fields(body="staff-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_staff_entry(  # type: ignore[call-arg]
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
        live.store_staff_entry(  # type: ignore[misc]
            conn,
            False,
            True,
            "admit",
            False,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []


def test_a_bare_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_staff_entry(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
