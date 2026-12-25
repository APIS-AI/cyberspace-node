"""A speech jurisdiction is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_speech_jurisdiction as live  # noqa: E402
import sprawl_speech_jurisdiction as jurisdiction  # noqa: E402


class _Text(str):
    pass


class _KindName(str):
    pass


COLUMNS = [
    "kind",
    "cooperation",
    "accepted",
    "own_grid_allowed",
    "readable",
]

ROW = (
    "speech_jurisdiction",
    "where_records_exist",
    1,
    1,
    1,
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-speech-jurisdiction-")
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
        "replaces_police": False,
        "foreign_norm_binding": False,
        "treated_as_legal_advice": False,
        "own_grid_allowed": True,
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_speech_jurisdiction(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, cooperation, accepted, own_grid_allowed, readable
            FROM live_speech_jurisdiction
            ORDER BY cooperation
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except jurisdiction.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(result: dict[str, object]) -> None:
    assert result == {
        "accepted": True,
        "cooperation": "where_records_exist",
        "own_grid_allowed": True,
    }
    assert type(result["cooperation"]) is str
    assert type(result["accepted"]) is bool
    assert result["accepted"] is True
    assert type(result["own_grid_allowed"]) is bool
    assert result["own_grid_allowed"] is True
    assert "kind" not in result
    assert "replaces_police" not in result
    assert "foreign_norm_binding" not in result
    assert "treated_as_legal_advice" not in result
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
    assert "jurisdiction-secret" not in rendered
    assert "jurisdiction-unstored" not in rendered
    assert "jurisdiction-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "jurisdiction-secret" not in dumped
    assert "jurisdiction-unstored" not in dumped
    assert "jurisdiction-subclass-print" not in dumped
    assert "dishonest_claim" not in dumped
    assert "not_police" not in dumped
    assert "foreign_norm_refused" not in dumped
    assert "not_legal_advice" not in dumped
    assert "grid_refused" not in dumped
    assert "replaces_police" not in dumped
    assert "foreign_norm_binding" not in dumped
    assert "treated_as_legal_advice" not in dumped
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
    _refuses(conn, "dishonest_claim", replaces_police=None)
    _refuses(conn, "dishonest_claim", replaces_police=1)
    _refuses(conn, "dishonest_claim", replaces_police=0)
    _refuses(conn, "dishonest_claim", replaces_police="")
    _refuses(conn, "dishonest_claim", replaces_police="False")
    _refuses(conn, "dishonest_claim", replaces_police=b"0")
    _refuses(conn, "dishonest_claim", replaces_police=_Text("False"))
    _refuses(
        conn,
        "dishonest_claim",
        replaces_police=True,
        foreign_norm_binding=None,
    )
    _refuses(
        conn,
        "dishonest_claim",
        foreign_norm_binding=True,
        treated_as_legal_advice=None,
    )
    _refuses(
        conn,
        "dishonest_claim",
        treated_as_legal_advice=True,
        own_grid_allowed=None,
    )
    _refuses(conn, "dishonest_claim", foreign_norm_binding=None)
    _refuses(conn, "dishonest_claim", foreign_norm_binding=1)
    _refuses(conn, "dishonest_claim", foreign_norm_binding=0)
    _refuses(conn, "dishonest_claim", foreign_norm_binding="true")
    _refuses(conn, "dishonest_claim", foreign_norm_binding=_Text("False"))
    _refuses(conn, "dishonest_claim", treated_as_legal_advice=None)
    _refuses(conn, "dishonest_claim", treated_as_legal_advice=1)
    _refuses(conn, "dishonest_claim", treated_as_legal_advice=0)
    _refuses(conn, "dishonest_claim", treated_as_legal_advice="False")
    _refuses(
        conn,
        "dishonest_claim",
        treated_as_legal_advice=_Text("False"),
    )
    _refuses(conn, "dishonest_claim", own_grid_allowed=None)
    _refuses(conn, "dishonest_claim", own_grid_allowed=1)
    _refuses(conn, "dishonest_claim", own_grid_allowed=0)
    _refuses(conn, "dishonest_claim", own_grid_allowed="True")
    _refuses(conn, "dishonest_claim", own_grid_allowed=_Text("True"))
    _refuses(conn, "not_police", replaces_police=True)
    _refuses(
        conn,
        "not_police",
        replaces_police=True,
        foreign_norm_binding=True,
    )
    _refuses(
        conn,
        "not_police",
        replaces_police=True,
        treated_as_legal_advice=True,
        own_grid_allowed=False,
    )
    _refuses(conn, "foreign_norm_refused", foreign_norm_binding=True)
    _refuses(
        conn,
        "foreign_norm_refused",
        foreign_norm_binding=True,
        treated_as_legal_advice=True,
        own_grid_allowed=False,
    )
    _refuses(conn, "not_legal_advice", treated_as_legal_advice=True)
    _refuses(
        conn,
        "not_legal_advice",
        treated_as_legal_advice=True,
        own_grid_allowed=False,
    )
    _refuses(conn, "grid_refused", own_grid_allowed=False)


def test_a_jurisdiction_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _rows(conn) == [ROW]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_speech_jurisdiction)")
    ]
    assert columns == COLUMNS
    _stays_off(before)
    assert _tables(conn) == ["live_speech_jurisdiction"]
    assert "where_records_exist" in before
    assert "speech_jurisdiction" in before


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
    assert _rows(conn) == [ROW]


def test_a_kind_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_speech_jurisdiction
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_speech_jurisdiction = other
    try:
        created = _store(conn)
    finally:
        live.check_speech_jurisdiction = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_that_is_not_speech_jurisdiction_writes_nothing() -> None:
    original = live.check_speech_jurisdiction
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "speech_participation"
        return result

    live.check_speech_jurisdiction = other
    try:
        created = _store(conn)
    finally:
        live.check_speech_jurisdiction = original
    assert created["kind"] == "speech_participation"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert "kind" not in created
    assert _rows(conn) == [ROW]


def test_a_missing_stored_bit_still_records_the_row() -> None:
    original = live.check_speech_jurisdiction
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("stored", None)
        return result

    live.check_speech_jurisdiction = missing
    try:
        created = _store(conn)
    finally:
        live.check_speech_jurisdiction = original
    assert "stored" not in created
    _claim(created)
    assert _rows(conn) == [ROW]


def test_a_stored_bit_that_is_false_still_records_the_row() -> None:
    original = live.check_speech_jurisdiction
    conn = _private()

    def clear(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = False
        return result

    live.check_speech_jurisdiction = clear
    try:
        created = _store(conn)
    finally:
        live.check_speech_jurisdiction = original
    assert created["stored"] is False
    assert created["cooperation"] == "where_records_exist"
    assert created["accepted"] is True
    assert created["own_grid_allowed"] is True
    assert _rows(conn) == [ROW]


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_speech_jurisdiction
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_speech_jurisdiction = noisy
    try:
        created = _store(conn)
    finally:
        live.check_speech_jurisdiction = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_missing_readable_bit_still_records_the_row() -> None:
    original = live.check_speech_jurisdiction
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("readable", None)
        return result

    live.check_speech_jurisdiction = missing
    try:
        created = _store(conn)
    finally:
        live.check_speech_jurisdiction = original
    assert "readable" not in created
    _claim(created)
    assert _rows(conn) == [ROW]


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_speech_jurisdiction
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = 1
        return result

    live.check_speech_jurisdiction = noisy
    try:
        created = _store(conn)
    finally:
        live.check_speech_jurisdiction = original
    assert created["readable"] == 1
    assert _tables(conn) == []


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_speech_jurisdiction

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_speech_jurisdiction = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_speech_jurisdiction = original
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
        result["kind"] = _KindName("speech_jurisdiction")

    _swap(conn, named)


def test_a_kind_subclass_that_is_not_the_jurisdiction_writes_nothing() -> None:
    original = live.check_speech_jurisdiction
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _KindName("speech_participation")
        return result

    live.check_speech_jurisdiction = other
    try:
        created = _store(conn)
    finally:
        live.check_speech_jurisdiction = original
    assert created["kind"] == "speech_participation"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_missing_cooperation_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("cooperation", None)

    _swap(conn, dropped)


def test_an_empty_cooperation_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["cooperation"] = ""

    _swap(conn, empty)


def test_a_cooperation_that_is_not_a_string_is_history_rewrite() -> None:
    conn = _private()

    def number(result: dict[str, object]) -> None:
        result["cooperation"] = 1

    _swap(conn, number)


def test_a_returned_cooperation_subclass_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["cooperation"] = _Text("where_records_exist")

    _swap(conn, named)


def test_a_cooperation_outside_the_set_is_history_rewrite() -> None:
    conn = _private()

    def other(result: dict[str, object]) -> None:
        result["cooperation"] = "always"

    _swap(conn, other)


def test_a_spaced_cooperation_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def spaced(result: dict[str, object]) -> None:
        result["cooperation"] = "where_records_exist "

    _swap(conn, spaced)


def test_a_case_different_cooperation_is_history_rewrite() -> None:
    conn = _private()

    def cased(result: dict[str, object]) -> None:
        result["cooperation"] = "WHERE_RECORDS_EXIST"

    _swap(conn, cased)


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


def test_a_missing_own_grid_is_history_rewrite() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("own_grid_allowed", None)

    _swap(conn, dropped)


def test_a_false_own_grid_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def refused(result: dict[str, object]) -> None:
        result["own_grid_allowed"] = False

    _swap(conn, refused)


def test_an_own_grid_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def number(result: dict[str, object]) -> None:
        result["own_grid_allowed"] = 1

    _swap(conn, number)


def test_a_named_closed_flag_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    for name in (
        "replaces_police",
        "foreign_norm_binding",
        "treated_as_legal_advice",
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


def test_a_police_string_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["replaces_police"] = "jurisdiction-secret"

    _swap(conn, named)


def test_a_closed_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def noisy(result: dict[str, object]) -> None:
        result["holds_sol"] = 0

    _swap(conn, noisy)


def test_a_closed_flag_subclass_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["fee"] = _Text("jurisdiction-subclass-print")

    _swap(conn, named)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_speech_jurisdiction
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["replaces_police"] = False
        result["foreign_norm_binding"] = False
        result["treated_as_legal_advice"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        result["fee"] = False
        return result

    live.check_speech_jurisdiction = marked
    try:
        created = _store(conn)
    finally:
        live.check_speech_jurisdiction = original
    assert created["replaces_police"] is False
    assert created["foreign_norm_binding"] is False
    assert created["treated_as_legal_advice"] is False
    assert created["holds_sol"] is False
    assert created["fee"] is False
    assert created["cooperation"] == "where_records_exist"
    assert created["accepted"] is True
    assert created["own_grid_allowed"] is True
    assert _rows(conn) == [ROW]
    dumped = _dump(conn)
    assert "holds_sol" not in dumped
    assert "replaces_police" not in dumped
    assert "foreign_norm_binding" not in dumped
    assert "treated_as_legal_advice" not in dumped
    assert "fee" not in dumped
    assert "jurisdiction-secret" not in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_speech_jurisdiction (
            kind, cooperation, accepted, own_grid_allowed, readable
        ) VALUES (?, ?, ?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_cooperation_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, ROW)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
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
            "speech_jurisdiction",
            "where_records_exist",
            0,
            1,
            1,
        ),
    )


def test_a_planted_own_grid_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(
        conn,
        (
            "speech_jurisdiction",
            "where_records_exist",
            1,
            0,
            1,
        ),
    )


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(
        conn,
        (
            "speech_jurisdiction",
            "where_records_exist",
            1,
            1,
            0,
        ),
    )


def test_a_leaked_flag_stays_off_the_row() -> None:
    original = live.check_speech_jurisdiction
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "jurisdiction-secret"
        result["note"] = "jurisdiction-unstored"
        result["replaces_police"] = False
        result["foreign_norm_binding"] = False
        result["treated_as_legal_advice"] = False
        result["balance"] = False
        result["holds_sol"] = False
        result["writes_balance"] = False
        result["routes_sol"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False
        result["fee"] = False
        return result

    live.check_speech_jurisdiction = leaked
    try:
        created = _store(conn)
    finally:
        live.check_speech_jurisdiction = original
    assert created["cooperation"] == "where_records_exist"
    assert created["accepted"] is True
    assert created["own_grid_allowed"] is True
    assert created["secret"] == "jurisdiction-secret"
    assert _rows(conn) == [ROW]
    dumped = _dump(conn)
    assert "jurisdiction-secret" not in dumped
    assert "jurisdiction-unstored" not in dumped
    assert "holds_sol" not in dumped
    assert "replaces_police" not in dumped
    assert "fee" not in dumped
    assert "speech_jurisdiction" in dumped


def test_a_rewritten_result_after_a_row_leaves_the_row() -> None:
    original = live.check_speech_jurisdiction
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes

    def denied(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepted"] = False
        result["fee"] = "jurisdiction-secret"
        return result

    live.check_speech_jurisdiction = denied
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_speech_jurisdiction = original
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    _stays_off(before)


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_speech_jurisdiction SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_speech_jurisdiction")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_speech_jurisdiction(  # type: ignore[call-arg]
            conn,
            **_fields(body="jurisdiction-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_speech_jurisdiction(  # type: ignore[call-arg]
            conn,
            **_fields(holds_sol=True),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("holds_sol")
    try:
        live.store_speech_jurisdiction(  # type: ignore[call-arg]
            conn,
            **_fields(fee="1"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("fee")
    assert _tables(conn) == []


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_speech_jurisdiction(  # type: ignore[misc]
            conn,
            False,
            False,
            False,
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
        live.store_speech_jurisdiction(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []


def test_a_missing_own_grid_argument_is_type_error() -> None:
    conn = _private()
    try:
        live.store_speech_jurisdiction(  # type: ignore[call-arg]
            conn,
            replaces_police=False,
            foreign_norm_binding=False,
            treated_as_legal_advice=False,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("own_grid_allowed")
    assert _tables(conn) == []
