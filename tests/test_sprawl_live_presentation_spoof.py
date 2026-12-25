"""A presentation spoof claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_presentation_spoof as live  # noqa: E402
import sprawl_presentation_spoof as spoof  # noqa: E402


class _Text(str):
    pass


COLUMNS = ["kind", "accepted", "readable"]
ROW = ("presentation_spoof", 1, 1)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-presentation-spoof-")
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
        "shows_ungranted": False,
        "shows_apis_on_nonofficial": False,
        "local_as_canonical_honor": False,
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_presentation_spoof(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, accepted, readable
            FROM live_presentation_spoof
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except spoof.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _claim(result: dict[str, object]) -> None:
    assert result == {"accepted": True}
    assert result["accepted"] is True
    assert type(result["accepted"]) is bool
    assert "kind" not in result
    assert "shows_ungranted" not in result
    assert "shows_apis_on_nonofficial" not in result
    assert "local_as_canonical_honor" not in result
    assert "readable" not in result
    assert "stored" not in result
    assert "balance" not in result
    assert "holds_sol" not in result
    assert "fee" not in result
    rendered = repr(result)
    assert "spoof-secret" not in rendered
    assert "spoof-unstored" not in rendered
    assert "spoof-subclass-print" not in rendered


def _stays_off(dumped: str) -> None:
    assert "spoof-secret" not in dumped
    assert "spoof-unstored" not in dumped
    assert "spoof-subclass-print" not in dumped
    assert "shows_ungranted" not in dumped
    assert "shows_apis_on_nonofficial" not in dumped
    assert "local_as_canonical_honor" not in dumped
    assert "dishonest_claim" not in dumped
    assert "ungranted_badge" not in dumped
    assert "unofficial_apis" not in dumped
    assert "honor_spoof" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "balance" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "private_key" not in dumped
    assert "lamport" not in dumped
    assert "fee" not in dumped


def _refuse_all(conn: sqlite3.Connection) -> None:
    _refuses(
        conn,
        "dishonest_claim",
        shows_ungranted=None,
        shows_apis_on_nonofficial=True,
        local_as_canonical_honor=True,
    )
    _refuses(conn, "dishonest_claim", shows_ungranted=1)
    _refuses(conn, "dishonest_claim", shows_ungranted=0)
    _refuses(conn, "dishonest_claim", shows_ungranted="no")
    _refuses(conn, "dishonest_claim", shows_ungranted=_Text("False"))
    _refuses(
        conn,
        "dishonest_claim",
        shows_ungranted=True,
        shows_apis_on_nonofficial=None,
    )
    _refuses(
        conn,
        "dishonest_claim",
        shows_apis_on_nonofficial=1,
        local_as_canonical_honor=True,
    )
    _refuses(conn, "dishonest_claim", shows_apis_on_nonofficial=0)
    _refuses(conn, "dishonest_claim", shows_apis_on_nonofficial=_Text("True"))
    _refuses(
        conn,
        "dishonest_claim",
        shows_apis_on_nonofficial=True,
        local_as_canonical_honor=None,
    )
    _refuses(conn, "dishonest_claim", local_as_canonical_honor=1)
    _refuses(conn, "dishonest_claim", local_as_canonical_honor=0)
    _refuses(conn, "dishonest_claim", local_as_canonical_honor="yes")
    _refuses(conn, "dishonest_claim", local_as_canonical_honor=_Text("False"))
    _refuses(
        conn,
        "ungranted_badge",
        shows_ungranted=True,
        shows_apis_on_nonofficial=True,
        local_as_canonical_honor=True,
    )
    _refuses(conn, "ungranted_badge", shows_ungranted=True)
    _refuses(
        conn,
        "unofficial_apis",
        shows_apis_on_nonofficial=True,
        local_as_canonical_honor=True,
    )
    _refuses(conn, "unofficial_apis", shows_apis_on_nonofficial=True)
    _refuses(conn, "honor_spoof", local_as_canonical_honor=True)


def test_the_clean_claim_records_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert _rows(conn) == [ROW]
    assert type(_rows(conn)[0][0]) is str
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _claim(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _stays_off(before)
    columns = [row[1] for row in conn.execute("PRAGMA table_info(live_presentation_spoof)")]
    assert columns == COLUMNS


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


def _swap(conn: sqlite3.Connection, mutate) -> None:
    original = live.check_presentation_spoof

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        mutate(result)
        return result

    live.check_presentation_spoof = wrapped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_presentation_spoof = original
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    original = live.check_presentation_spoof
    conn = _private()

    def dropped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result.pop("kind", None)
        return result

    live.check_presentation_spoof = dropped
    try:
        created = _store(conn)
    finally:
        live.check_presentation_spoof = original
    _claim(created)
    assert _rows(conn) == [ROW]


def test_a_plain_kind_on_the_result_is_the_same_row() -> None:
    original = live.check_presentation_spoof
    conn = _private()

    def named(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "presentation_spoof"
        return result

    live.check_presentation_spoof = named
    try:
        created = _store(conn)
        before = _dump(conn)
        changes = conn.total_changes
        again = _store(conn)
    finally:
        live.check_presentation_spoof = original
    assert created["kind"] == "presentation_spoof"
    assert type(created["kind"]) is str
    assert created["accepted"] is True
    assert again["kind"] == "presentation_spoof"
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]


def test_a_foreign_kind_returns_without_a_write() -> None:
    original = live.check_presentation_spoof
    conn = _private()

    def foreign(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "staff_entry"
        return result

    live.check_presentation_spoof = foreign
    try:
        created = _store(conn)
    finally:
        live.check_presentation_spoof = original
    assert created["kind"] == "staff_entry"
    assert created["accepted"] is True
    assert _tables(conn) == []


def test_a_kind_that_is_not_a_string_returns_without_a_write() -> None:
    original = live.check_presentation_spoof
    conn = _private()

    def numbered(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = 1
        return result

    live.check_presentation_spoof = numbered
    try:
        created = _store(conn)
    finally:
        live.check_presentation_spoof = original
    assert created["kind"] == 1
    assert _tables(conn) == []


def test_a_kind_subclass_of_another_word_returns_without_a_write() -> None:
    original = live.check_presentation_spoof
    conn = _private()

    def other(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = _Text("other")
        return result

    live.check_presentation_spoof = other
    try:
        created = _store(conn)
    finally:
        live.check_presentation_spoof = original
    assert created["kind"] == "other"
    assert type(created["kind"]) is not str
    assert _tables(conn) == []


def test_a_kind_subclass_of_presentation_spoof_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["kind"] = _Text("presentation_spoof")

    _swap(conn, marked)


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

    def numbered(result: dict[str, object]) -> None:
        result["accepted"] = 1

    _swap(conn, numbered)


def test_an_unreadable_result_is_history_rewrite() -> None:
    conn = _private()

    def hidden(result: dict[str, object]) -> None:
        result["readable"] = False

    _swap(conn, hidden)


def test_a_stored_result_is_history_rewrite() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["stored"] = True

    _swap(conn, marked)


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert "readable" not in created
    assert _rows(conn) == [ROW]


def test_a_readable_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_presentation_spoof
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "spoof-unstored"
        return result

    live.check_presentation_spoof = noisy
    try:
        created = _store(conn)
    finally:
        live.check_presentation_spoof = original
    assert created["readable"] == "spoof-unstored"
    assert created["accepted"] is True
    assert _tables(conn) == []


def test_a_missing_stored_bit_still_records_the_row() -> None:
    conn = _private()
    created = _store(conn)
    _claim(created)
    assert "stored" not in created
    assert _rows(conn) == [ROW]


def test_a_stored_bit_that_is_false_still_records_the_row() -> None:
    original = live.check_presentation_spoof
    conn = _private()

    def clear(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = False
        return result

    live.check_presentation_spoof = clear
    try:
        created = _store(conn)
    finally:
        live.check_presentation_spoof = original
    assert created["stored"] is False
    assert created["accepted"] is True
    assert _rows(conn) == [ROW]
    assert "stored" not in _dump(conn)


def test_a_stored_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_presentation_spoof
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = 0
        return result

    live.check_presentation_spoof = noisy
    try:
        created = _store(conn)
    finally:
        live.check_presentation_spoof = original
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_named_closed_flag_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    for name in (
        "shows_ungranted",
        "shows_apis_on_nonofficial",
        "local_as_canonical_honor",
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


def test_a_closed_flag_subclass_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["fee"] = _Text("spoof-subclass-print")

    _swap(conn, named)


def test_a_false_closed_flag_on_the_result_still_records_the_row() -> None:
    original = live.check_presentation_spoof
    conn = _private()

    def marked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        for name in (
            "shows_ungranted",
            "shows_apis_on_nonofficial",
            "local_as_canonical_honor",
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

    live.check_presentation_spoof = marked
    try:
        created = _store(conn)
    finally:
        live.check_presentation_spoof = original
    assert created["shows_ungranted"] is False
    assert created["shows_apis_on_nonofficial"] is False
    assert created["local_as_canonical_honor"] is False
    assert created["holds_sol"] is False
    assert created["accepted"] is True
    assert _rows(conn) == [ROW]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "presentation_spoof" in dumped


def _plant(conn: sqlite3.Connection, row: tuple[object, ...]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_presentation_spoof (
            kind, accepted, readable
        ) VALUES (?, ?, ?)
        """,
        row,
    )


def test_the_same_planted_claim_does_not_write_again() -> None:
    conn = _private()
    _plant(conn, ROW)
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


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("presentation_spoof", 0, 1))


def test_a_planted_readable_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    _planted_differs(conn, ("presentation_spoof", 1, 0))


def test_a_leaked_flag_stays_off_the_row() -> None:
    original = live.check_presentation_spoof
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["secret"] = "spoof-secret"
        result["note"] = "spoof-unstored"
        result["shows_ungranted"] = False
        result["holds_sol"] = False
        result["fee"] = False
        return result

    live.check_presentation_spoof = leaked
    try:
        created = _store(conn)
    finally:
        live.check_presentation_spoof = original
    assert created["accepted"] is True
    assert created["secret"] == "spoof-secret"
    assert _rows(conn) == [ROW]
    dumped = _dump(conn)
    assert "spoof-secret" not in dumped
    assert "spoof-unstored" not in dumped
    assert "shows_ungranted" not in dumped
    assert "presentation_spoof" in dumped


def test_a_foreign_kind_after_a_row_leaves_the_row() -> None:
    original = live.check_presentation_spoof
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes

    def foreign(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "staff_entry"
        result["holds_sol"] = True
        return result

    live.check_presentation_spoof = foreign
    try:
        created = _store(conn)
    finally:
        live.check_presentation_spoof = original
    assert created["kind"] == "staff_entry"
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]


def test_a_rewritten_result_after_a_row_leaves_the_row() -> None:
    original = live.check_presentation_spoof
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes

    def denied(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepted"] = False
        result["fee"] = "spoof-secret"
        return result

    live.check_presentation_spoof = denied
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_presentation_spoof = original
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]
    _stays_off(before)


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_presentation_spoof SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_presentation_spoof")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_a_flag_is_not_a_stored_parameter_name() -> None:
    conn = _private()
    try:
        live.store_presentation_spoof(  # type: ignore[call-arg]
            conn,
            **_fields(body="spoof-secret"),
        )
    except TypeError:
        pass
    else:
        raise AssertionError("body")
    try:
        live.store_presentation_spoof(  # type: ignore[call-arg]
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
        live.store_presentation_spoof(  # type: ignore[misc]
            conn,
            False,
            False,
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
        live.store_presentation_spoof(conn)  # type: ignore[call-arg]
    except TypeError:
        pass
    else:
        raise AssertionError("bare")
    assert _tables(conn) == []
